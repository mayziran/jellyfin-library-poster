import json
import os
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from logger import get_module_logger

# 获取模块日志记录器
logger = get_module_logger("config")

# 获取当前脚本所在目录
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

# 加载 JSON 配置文件
CONFIG_JSON_PATH = os.path.join(CURRENT_DIR, "config", "config.json")

try:
    with open(CONFIG_JSON_PATH, "r", encoding="utf-8") as f:
        JSON_CONFIG = json.load(f)
    logger.info(f"loaded config file: {CONFIG_JSON_PATH}")
except (FileNotFoundError, json.JSONDecodeError) as exc:
    logger.error(f"failed to load config.json: {exc}")
    raise


def _build_server_config(json_config):
    """从 config.json 中提取单个服务器配置"""
    return {
        "SERVER_NAME": json_config.get("server_name", json_config["base_url"]),
        "SERVER_TYPE": json_config.get("server_type", ""),
        "BASE_URL": json_config["base_url"],
        "API_KEY": json_config["api_key"],
        "ACCESS_TOKEN": "",
        "USER_ID": json_config.get("user_id", ""),
        "IMAGE_TYPE": "Primary",
        "IMAGE_PATH": "poster.png",
        "UPDATE_POSTER": json_config.get("update_poster", False),
    }


# 文件路径配置
POSTER_FOLDER = os.path.join(CURRENT_DIR, "poster")
TEMPLATE_FOLDER = os.path.join(CURRENT_DIR, "template")
OUTPUT_FOLDER = os.path.join(CURRENT_DIR, "output")

if isinstance(JSON_CONFIG["jellyfin"], list):
    JELLYFIN_CONFIGS = [_build_server_config(item) for item in JSON_CONFIG["jellyfin"]]
else:
    JELLYFIN_CONFIGS = [_build_server_config(JSON_CONFIG["jellyfin"])]

JELLYFIN_CONFIG = {
    "SERVER_NAME": "",
    "SERVER_TYPE": "",
    "BASE_URL": "",
    "API_KEY": "",
    "ACCESS_TOKEN": "",
    "USER_ID": "",
    "IMAGE_TYPE": "Primary",
    "IMAGE_PATH": "poster.png",
    "UPDATE_POSTER": False,
}

CRON = JSON_CONFIG.get("cron", "0 1 * * *")
EXCLUDE_LIBRARY = JSON_CONFIG.get("exclude_update_library", [])
TEMPLATE_MAPPING = JSON_CONFIG.get("template_mapping", [])
STYLE_CONFIGS = JSON_CONFIG.get(
    "style_config",
    [{"style_name": "style1", "style_ch_font": "ch.ttf", "style_eng_font": "en.otf"}],
)

# 海报生成配置
POSTER_GEN_CONFIG = {
    "ROWS": 3,  # 每列图片数
    "COLS": 3,  # 总列数
    "MARGIN": 22,  # 图片垂直间距
    "CORNER_RADIUS": 46.1,  # 圆角半径
    "ROTATION_ANGLE": -15.8,  # 旋转角度
    "START_X": 835,  # 第一列的 x 坐标
    "START_Y": -362,  # 第一列的 y 坐标
    "COLUMN_SPACING": 100,  # 列间距
    "SAVE_COLUMNS": True,  # 是否保存每列图片
    "CELL_WIDTH": 410,  # 海报宽度
    "CELL_HEIGHT": 610,  # 海报高度
}

# 海报下载配置
POSTER_DOWNLOAD_CONFIG = {
    "POSTER_COUNT": 9,  # 要下载的海报数量
    "POSTER_DIR": POSTER_FOLDER,  # 海报保存目录
}


def init_auth():
    """初始化认证信息并更新 JELLYFIN_CONFIG"""
    from auth import authenticate_with_api_key

    logger.info(f"initializing auth for server {JELLYFIN_CONFIG['SERVER_NAME']}")
    auth_info = authenticate_with_api_key(
        JELLYFIN_CONFIG["BASE_URL"],
        JELLYFIN_CONFIG["API_KEY"],
        user_id=JELLYFIN_CONFIG.get("USER_ID", ""),
    )

    if auth_info:
        JELLYFIN_CONFIG["ACCESS_TOKEN"] = auth_info.get("access_token", "")
        if auth_info.get("user_id"):
            JELLYFIN_CONFIG["USER_ID"] = auth_info["user_id"]
        logger.info(f"auth state updated: user_id={JELLYFIN_CONFIG['USER_ID'][:8]}...")
        return True

    logger.error("failed to initialize auth state")
    return False


def get_auth_info():
    """获取认证信息，如果尚未认证则进行认证"""
    if not JELLYFIN_CONFIG["ACCESS_TOKEN"] or not JELLYFIN_CONFIG["USER_ID"]:
        logger.debug("no active auth state found; initializing auth")
        init_auth()

    return {
        "user_id": JELLYFIN_CONFIG["USER_ID"],
        "access_token": JELLYFIN_CONFIG["ACCESS_TOKEN"],
        "base_url": JELLYFIN_CONFIG["BASE_URL"],
    }


def refresh_auth():
    """强制刷新认证信息"""
    logger.info("refreshing auth state")
    return init_auth()


def get_auth_headers(extra_headers=None):
    """获取兼容 Jellyfin / Emby 的鉴权请求头"""
    token = JELLYFIN_CONFIG.get("ACCESS_TOKEN") or JELLYFIN_CONFIG.get("API_KEY", "")
    headers = {}
    if token:
        headers = {
            "Authorization": f'MediaBrowser Token="{token}"',
            "X-Emby-Token": token,
            "X-MediaBrowser-Token": token,
        }
    if extra_headers:
        headers.update(extra_headers)
    return headers


def build_api_url(url):
    """为请求 URL 补充 api_key 查询参数"""
    api_key = JELLYFIN_CONFIG.get("API_KEY", "")
    if not api_key:
        return url

    parsed = urlparse(url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query.setdefault("api_key", api_key)
    return urlunparse(parsed._replace(query=urlencode(query)))
