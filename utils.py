"""工具函数模块"""
import chardet
from pathlib import Path


def detect_encoding(file_path: str, sample_size: int = 1024 * 256) -> str:
    """自动检测文件编码，优先识别 UTF-8、GBK、GB18030"""
    with open(file_path, 'rb') as f:
        raw = f.read(sample_size)
    result = chardet.detect(raw)
    encoding = result.get('encoding', 'utf-8')
    if encoding:
        enc_lower = encoding.lower().replace('-', '')
        if enc_lower in ('gb2312', 'gbk'):
            return 'gbk'
        if enc_lower == 'gb18030':
            return 'gb18030'
        if 'utf' in enc_lower:
            return 'utf-8'
    return 'utf-8'


def format_number(n: int) -> str:
    """格式化数字显示，如 1,234,567"""
    return f"{n:,}"


def format_size(size_bytes: int) -> str:
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.1f}{unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f}TB"


def safe_filename(name: str) -> str:
    """生成安全的文件名"""
    invalid_chars = '<>:"/\\|?*'
    for c in invalid_chars:
        name = name.replace(c, '_')
    return name
