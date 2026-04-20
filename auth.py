import json
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import requests

from logger import get_module_logger

# 获取模块日志记录器
logger = get_module_logger("auth")


def build_token_headers(token, extra_headers=None):
    """构造兼容 Jellyfin / Emby 的鉴权请求头"""
    headers = {
        "Authorization": f'MediaBrowser Token="{token}"',
        "X-Emby-Token": token,
        "X-MediaBrowser-Token": token,
    }
    if extra_headers:
        headers.update(extra_headers)
    return headers


def _extract_user_list(data):
    """兼容不同接口返回格式，统一提取用户列表"""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if isinstance(data.get("Items"), list):
            return data["Items"]
        return [data]
    return []


def _request_json(method, url, headers, timeout=30):
    """发送请求并返回 JSON 数据"""
    response = requests.request(method, url, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response.json()


def _append_api_key_query(url, api_key):
    """为 URL 补充 api_key 查询参数"""
    if not api_key:
        return url

    parsed = urlparse(url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query.setdefault("api_key", api_key)
    return urlunparse(parsed._replace(query=urlencode(query)))


def discover_user_id(base_url, api_key):
    """
    尝试根据 api_key 自动发现 user_id

    优先尝试当前用户接口，其次尝试用户列表接口。
    """
    headers = build_token_headers(api_key)
    discovery_targets = [
        ("current user", _append_api_key_query(f"{base_url}/Users/Me", api_key)),
        ("all users", _append_api_key_query(f"{base_url}/Users", api_key)),
        ("public users", _append_api_key_query(f"{base_url}/Users/Public", api_key)),
    ]

    for label, url in discovery_targets:
        try:
            data = _request_json("GET", url, headers=headers)
        except requests.exceptions.RequestException as exc:
            logger.debug(f"failed to discover user via {label}: {exc}")
            continue
        except json.JSONDecodeError as exc:
            logger.debug(f"invalid JSON while discovering user via {label}: {exc}")
            continue

        users = _extract_user_list(data)
        if users and users[0].get("Id"):
            logger.info(f"resolved user id from {label}")
            return users[0]["Id"]

    logger.error("failed to discover user_id for api_key auth; please set user_id in config.json")
    return ""


def authenticate_with_api_key(base_url, api_key, user_id=""):
    """
    使用 api_key 初始化鉴权信息

    Returns:
        dict: 包含 user_id / access_token / base_url 的字典，失败返回 None
    """
    if not api_key:
        logger.error("api_key auth requires a non-empty api_key")
        return None

    resolved_user_id = user_id or discover_user_id(base_url, api_key)
    if not resolved_user_id:
        return None

    logger.info("api_key auth initialized")
    return {
        "user_id": resolved_user_id,
        "access_token": api_key,
        "base_url": base_url,
    }
