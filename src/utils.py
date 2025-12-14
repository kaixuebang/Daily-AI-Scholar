"""工具函数模块"""
import hashlib
import re
from pathlib import Path
from datetime import datetime
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def sanitize_filename(filename: str) -> str:
    """清洗文件名，防止路径穿越"""
    # 移除路径分隔符和危险字符
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # 限制长度
    if len(filename) > 200:
        name, ext = Path(filename).stem[:190], Path(filename).suffix
        filename = name + ext
    return filename


def compute_sha256(file_path: Path) -> str:
    """计算文件的 SHA256 哈希值"""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def get_beijing_date() -> str:
    """获取北京时间日期字符串 (YYYY-MM-DD)"""
    import pytz
    beijing_tz = pytz.timezone('Asia/Shanghai')
    return datetime.now(beijing_tz).strftime('%Y-%m-%d')


def get_beijing_datetime() -> datetime:
    """获取北京时间的 datetime 对象"""
    import pytz
    beijing_tz = pytz.timezone('Asia/Shanghai')
    return datetime.now(beijing_tz)

