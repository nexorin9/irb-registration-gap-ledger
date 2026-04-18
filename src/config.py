"""
Configuration Management Module

从 config.json 和环境变量读取配置，支持以下配置项：
- ClinicalTrials.gov API 配置
- ChiCTR 爬虫配置
- 比对引擎配置
- 日志配置
- Web 服务配置
- 请求限流配置

环境变量优先级高于 config.json 中的值。
"""

import json
import logging
import os
from pathlib import Path
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

# 全局配置实例
_config: Optional[Dict[str, Any]] = None


def _get_config_path() -> Path:
    """获取配置文件路径（相对于当前文件所在目录）"""
    return Path(__file__).parent.parent / "config.json"


def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """
    加载配置文件（JSON + 环境变量覆盖）

    Args:
        config_path: 配置文件路径，若为 None 则使用默认路径

    Returns:
        配置字典
    """
    global _config

    if config_path:
        path = Path(config_path)
    else:
        path = _get_config_path()

    # 加载 JSON 配置
    config_data = {}
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                config_data = json.load(f)
            logger.debug(f"从 {path} 加载配置成功")
        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"加载配置文件失败: {e}")
            config_data = {}
    else:
        logger.warning(f"配置文件不存在: {path}")

    # 环境变量覆盖
    config_data = _apply_env_overrides(config_data)

    _config = config_data
    return config_data


def _apply_env_overrides(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    应用环境变量覆盖配置值

    环境变量优先级：
    - CTGOV_API_BASE_URL / CTGOV_API_KEY
    - HTTP_PROXY / HTTPS_PROXY
    - IRB_LEDGER_LOG_LEVEL
    - IRB_LEDGER_HOST / IRB_LEDGER_PORT / IRB_LEDGER_DEBUG
    - IRB_LEDGER_MODE
    """
    # ClinicalTrials.gov 配置
    if "clinicaltrials_gov" not in config:
        config["clinicaltrials_gov"] = {}

    ctgov = config["clinicaltrials_gov"]
    if os.getenv("CTGOV_API_BASE_URL"):
        ctgov["api_base_url"] = os.getenv("CTGOV_API_BASE_URL")
    if os.getenv("CTGOV_API_KEY"):
        ctgov["api_key"] = os.getenv("CTGOV_API_KEY")
    if os.getenv("CTGOV_TIMEOUT"):
        ctgov["timeout_seconds"] = int(os.getenv("CTGOV_TIMEOUT"))
    if os.getenv("CTGOV_MAX_RETRIES"):
        ctgov["max_retries"] = int(os.getenv("CTGOV_MAX_RETRIES"))

    # ChiCTR 配置
    if "chictr" not in config:
        config["chictr"] = {}

    chictr = config["chictr"]
    if os.getenv("CHICTR_BASE_URL"):
        chictr["base_url"] = os.getenv("CHICTR_BASE_URL")
    if os.getenv("CHICTR_TIMEOUT"):
        chictr["timeout_seconds"] = int(os.getenv("CHICTR_TIMEOUT"))
    if os.getenv("CHICTR_REQUEST_INTERVAL"):
        chictr["request_interval_seconds"] = float(os.getenv("CHICTR_REQUEST_INTERVAL"))
    if os.getenv("CHICTR_MAX_RETRIES"):
        chictr["max_retries"] = int(os.getenv("CHICTR_MAX_RETRIES"))

    # 代理配置（ChiCTR 爬虫用）
    if os.getenv("HTTP_PROXY"):
        chictr["http_proxy"] = os.getenv("HTTP_PROXY")
    if os.getenv("HTTPS_PROXY"):
        chictr["https_proxy"] = os.getenv("HTTPS_PROXY")
    if os.getenv("NO_PROXY"):
        chictr["no_proxy"] = os.getenv("NO_PROXY")

    # 比对引擎配置
    if "comparison" not in config:
        config["comparison"] = {}

    comp = config["comparison"]
    if os.getenv("SAMPLE_SIZE_TOLERANCE"):
        comp["sample_size_tolerance_percent"] = float(os.getenv("SAMPLE_SIZE_TOLERANCE"))
    if os.getenv("ENDPOINT_SIMILARITY_THRESHOLD"):
        comp["endpoint_similarity_threshold"] = float(os.getenv("ENDPOINT_SIMILARITY_THRESHOLD"))

    # 日志配置
    if "logging" not in config:
        config["logging"] = {}

    log_cfg = config["logging"]
    if os.getenv("IRB_LEDGER_LOG_LEVEL"):
        log_cfg["level"] = os.getenv("IRB_LEDGER_LOG_LEVEL")
    if os.getenv("IRB_LEDGER_LOG_DIR"):
        log_cfg["log_dir"] = os.getenv("IRB_LEDGER_LOG_DIR")

    # Web 服务配置
    if "web" not in config:
        config["web"] = {}

    web = config["web"]
    if os.getenv("IRB_LEDGER_HOST"):
        web["host"] = os.getenv("IRB_LEDGER_HOST")
    if os.getenv("IRB_LEDGER_PORT"):
        web["default_port"] = int(os.getenv("IRB_LEDGER_PORT"))
    if os.getenv("IRB_LEDGER_DEBUG"):
        web["debug"] = os.getenv("IRB_LEDGER_DEBUG").lower() in ("true", "1", "yes")

    # 运行模式
    if os.getenv("IRB_LEDGER_MODE"):
        config["mode"] = os.getenv("IRB_LEDGER_MODE")

    # 限流配置
    if "rate_limiting" not in config:
        config["rate_limiting"] = {}

    rl = config["rate_limiting"]
    if os.getenv("REQUESTS_PER_MINUTE"):
        rl["requests_per_minute"] = int(os.getenv("REQUESTS_PER_MINUTE"))

    return config


def get_config() -> Dict[str, Any]:
    """
    获取当前配置（若未加载则先加载）

    Returns:
        配置字典
    """
    global _config
    if _config is None:
        _config = load_config()
    return _config


def get_ctgov_config() -> Dict[str, Any]:
    """获取 ClinicalTrials.gov 相关配置"""
    cfg = get_config()
    return cfg.get("clinicaltrials_gov", {})


def get_chictr_config() -> Dict[str, Any]:
    """获取 ChiCTR 爬虫相关配置"""
    cfg = get_config()
    return cfg.get("chictr", {})


def get_comparison_config() -> Dict[str, Any]:
    """获取比对引擎相关配置"""
    cfg = get_config()
    return cfg.get("comparison", {})


def get_logging_config() -> Dict[str, Any]:
    """获取日志相关配置"""
    cfg = get_config()
    return cfg.get("logging", {})


def get_web_config() -> Dict[str, Any]:
    """获取 Web 服务相关配置"""
    cfg = get_config()
    return cfg.get("web", {})


def get_rate_limiting_config() -> Dict[str, Any]:
    """获取限流相关配置"""
    cfg = get_config()
    return cfg.get("rate_limiting", {})


def get_mode() -> str:
    """获取当前运行模式（web/cli）"""
    cfg = get_config()
    return cfg.get("mode", "web")


def reload_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """
    重新加载配置

    Args:
        config_path: 配置文件路径

    Returns:
        新的配置字典
    """
    global _config
    _config = None
    return load_config(config_path)


# 便捷访问函数
def get_ctgov_api_base_url() -> str:
    """获取 ClinicalTrials.gov API 基础 URL"""
    return get_ctgov_config().get("api_base_url", "https://clinicaltrials.gov/api/v2/studies")


def get_ctgov_timeout() -> int:
    """获取 ClinicalTrials.gov 请求超时（秒）"""
    return get_ctgov_config().get("timeout_seconds", 30)


def get_ctgov_api_key() -> Optional[str]:
    """获取 ClinicalTrials.gov API Key（若设置）"""
    return get_ctgov_config().get("api_key")


def get_chictr_base_url() -> str:
    """获取 ChiCTR 基础 URL"""
    return get_chictr_config().get("base_url", "http://www.chictr.org.cn/showproj")


def get_chictr_timeout() -> int:
    """获取 ChiCTR 请求超时（秒）"""
    return get_chictr_config().get("timeout_seconds", 30)


def get_chictr_request_interval() -> float:
    """获取 ChiCTR 请求间隔（秒）"""
    return get_chictr_config().get("request_interval_seconds", 2)


def get_chictr_max_retries() -> int:
    """获取 ChiCTR 最大重试次数"""
    return get_chictr_config().get("max_retries", 3)


def get_chictr_proxy() -> Optional[Dict[str, str]]:
    """获取 ChiCTR 爬虫代理配置"""
    chictr = get_chictr_config()
    proxies = {}
    if chictr.get("http_proxy"):
        proxies["http"] = chictr["http_proxy"]
    if chictr.get("https_proxy"):
        proxies["https"] = chictr["https_proxy"]
    return proxies if proxies else None


def get_sample_size_tolerance() -> float:
    """获取样本量容差百分比"""
    return get_comparison_config().get("sample_size_tolerance_percent", 10)


def get_endpoint_similarity_threshold() -> float:
    """获取终点相似度阈值"""
    return get_comparison_config().get("endpoint_similarity_threshold", 0.7)


def get_log_level() -> str:
    """获取日志级别"""
    return get_logging_config().get("level", "INFO")


def get_log_dir() -> str:
    """获取日志目录"""
    return get_logging_config().get("log_dir", "logs")


def get_web_host() -> str:
    """获取 Web 服务 Host"""
    return get_web_config().get("host", "0.0.0.0")


def get_web_port() -> int:
    """获取 Web 服务端口"""
    return get_web_config().get("default_port", 5001)


def get_web_debug() -> bool:
    """获取 Web 服务 Debug 模式"""
    return get_web_config().get("debug", False)


def get_requests_per_minute() -> int:
    """获取每分钟请求数限制"""
    return get_rate_limiting_config().get("requests_per_minute", 60)
