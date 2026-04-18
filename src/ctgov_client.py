"""
ClinicalTrials.gov API v2 Client

从 ClinicalTrials.gov REST API v2 按 NCT 号查询结构化字段，
返回标准化字段（study_title, enrollment, eligibility_criteria,
study_design, primary_outcome）。
支持请求限流和指数退避重试机制。
"""

import logging
import requests
from typing import Optional, Dict, Any, List

from utils import RateLimiter, is_dry_run

logger = logging.getLogger(__name__)

# API 配置
BASE_URL = "https://clinicaltrials.gov/api/v2/studies"

# 请求超时（秒）
DEFAULT_TIMEOUT = 30

# 限流配置：每分钟最多60次
RATE_LIMIT_REQUESTS = 60
RATE_LIMIT_WINDOW = 60.0

# 重试配置
DEFAULT_MAX_RETRIES = 3
DEFAULT_BASE_DELAY = 1.0
DEFAULT_MAX_DELAY = 30.0
DEFAULT_EXPONENTIAL_BASE = 2.0

# 标准字段映射：API 响应路径 → 标准化字段名
FIELD_MAPPING = {
    "identificationModule.nctId": "nct_id",
    "identificationModule.orgStudyId": "org_study_id",
    "identificationModule.title": "study_title",
    "designModule.enrollmentInfo.count": "enrollment",
    "designModule.enrollmentInfo.type": "enrollment_type",
    "designModule.studyDesign": "study_design",
    "eligibilityModule.criteria": "eligibility_criteria",
    "outcomeModule.primaryOutcomes": "primary_outcomes",
}


class ClinicalTrialsGovClient:
    """ClinicalTrials.gov API v2 客户端"""

    def __init__(
        self,
        base_url: str = BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        rate_limit_requests: int = RATE_LIMIT_REQUESTS,
        rate_limit_window: float = RATE_LIMIT_WINDOW,
    ):
        """
        初始化客户端

        Args:
            base_url: API 基础 URL
            timeout: 请求超时时间（秒）
            max_retries: 最大重试次数
            rate_limit_requests: 限流 - 每分钟最大请求数
            rate_limit_window: 限流 - 时间窗口大小（秒）
        """
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json",
            "User-Agent": "irb-registration-gap-ledger/1.0 (Python requests)",
        })

        # 创建限流器（直接实例化，不使用装饰器）
        self._rate_limiter = RateLimiter(
            max_requests=rate_limit_requests,
            window_seconds=rate_limit_window,
        )

    def _get_nested_value(self, data: Dict[str, Any], path: str) -> Any:
        """
        从嵌套字典中按路径获取值

        Args:
            data: 原始数据字典
            path: 点分隔的路径，如 "identificationModule.nctId"

        Returns:
            路径对应的值，若不存在返回 None
        """
        keys = path.split(".")
        value = data
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return None
            if value is None:
                return None
        return value

    def _map_fields(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        将 API 原始响应映射为标准化字段

        Args:
            raw_data: API 原始响应数据

        Returns:
            标准化字段字典
        """
        result = {}

        # 基础信息
        for api_path, field_name in FIELD_MAPPING.items():
            value = self._get_nested_value(raw_data, api_path)
            result[field_name] = value

        # 处理主要终点（列表）
        primary_outcomes = result.get("primary_outcomes")
        if primary_outcomes and isinstance(primary_outcomes, list):
            outcome_texts = []
            for outcome in primary_outcomes:
                if isinstance(outcome, dict):
                    measure = outcome.get("measure", "")
                    description = outcome.get("description", "")
                    timeframe = outcome.get("timeFrame", "")
                    outcome_texts.append(f"{measure} ({timeframe}): {description}")
            result["primary_outcome"] = " | ".join(outcome_texts)
        else:
            result["primary_outcome"] = ""

        # 处理入排标准（eligibilityModule.criteria 已是纯文本，无需额外处理）
        # 确保为空/无值时为空字符串
        if not result.get("eligibility_criteria"):
            result["eligibility_criteria"] = ""

        return result

    def get_study_by_nct(self, nct: str) -> Optional[Dict[str, Any]]:
        """
        按 NCT 号查询试验信息（带限流和重试）

        Args:
            nct: NCT 注册号（如 "NCT00000001"）

        Returns:
            标准化字段字典，若查询失败返回 None
        """
        # Dry-run 模式检查
        if is_dry_run():
            logger.info(f"[ctgov_client] [dry_run] 跳过实际 API 请求: NCT={nct}")
            return None

        # 限流
        self._rate_limiter.wait_and_acquire()

        # 清理 NCT 号格式
        nct = nct.strip().upper()
        if not nct.startswith("NCT"):
            nct = f"NCT{nct}"

        url = f"{self.base_url}/{nct}"

        logger.debug(f"[ctgov_client] 请求参数: nct={nct}, url={url}")

        last_exception = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.session.get(url, timeout=self.timeout)

                # 处理不同 HTTP 状态码
                if response.status_code == 404:
                    logger.warning(f"[ctgov_client] NCT {nct} 未找到 (404)")
                    return None

                if response.status_code == 429:
                    # 限流响应，等待后重试
                    if attempt < self.max_retries:
                        delay = min(2.0 ** attempt * 1.0, 30.0)
                        logger.warning(
                            f"[ctgov_client] NCT {nct} 请求被限流 (429)，"
                            f"等待 {delay:.1f}s 后重试 (第 {attempt + 1} 次)"
                        )
                        import time as time_module
                        time_module.sleep(delay)
                        continue
                    else:
                        logger.warning(f"[ctgov_client] NCT {nct} 请求被限流 (429)")
                        return None

                if response.status_code >= 500:
                    # 服务器错误，尝试重试
                    if attempt < self.max_retries:
                        delay = min(2.0 ** attempt * 1.0, 30.0)
                        logger.warning(
                            f"[ctgov_client] NCT {nct} 服务器错误 ({response.status_code})，"
                            f"等待 {delay:.1f}s 后重试 (第 {attempt + 1} 次)"
                        )
                        import time as time_module
                        time_module.sleep(delay)
                        continue
                    else:
                        logger.error(f"[ctgov_client] NCT {nct} 服务器错误 ({response.status_code})")
                        return None

                response.raise_for_status()
                break  # 请求成功，跳出重试循环

            except requests.exceptions.Timeout as e:
                last_exception = e
                if attempt < self.max_retries:
                    delay = min(2.0 ** attempt * 1.0, 30.0)
                    logger.warning(
                        f"[ctgov_client] NCT {nct} 请求超时，"
                        f"等待 {delay:.1f}s 后重试 (第 {attempt + 1} 次)"
                    )
                    import time as time_module
                    time_module.sleep(delay)
                else:
                    logger.error(f"[ctgov_client] NCT {nct} 请求超时，已达最大重试次数")
                    return None
            except requests.exceptions.RequestException as e:
                last_exception = e
                if attempt < self.max_retries:
                    delay = min(2.0 ** attempt * 1.0, 30.0)
                    logger.warning(
                        f"[ctgov_client] NCT {nct} 请求异常: {e}，"
                        f"等待 {delay:.1f}s 后重试 (第 {attempt + 1} 次)"
                    )
                    import time as time_module
                    time_module.sleep(delay)
                else:
                    logger.error(f"[ctgov_client] NCT {nct} 请求异常: {e}")
                    return None

        try:
            data = response.json()
        except ValueError as e:
            logger.error(f"[ctgov_client] NCT {nct} 响应 JSON 解析失败: {e}")
            return None

        # 映射字段
        mapped = self._map_fields(data)

        logger.debug(
            f"[ctgov_client] NCT {nct} 响应摘要: "
            f"title={mapped.get('study_title', 'N/A')[:50]}, "
            f"enrollment={mapped.get('enrollment', 'N/A')}, "
            f"design={mapped.get('study_design', 'N/A')[:30] if mapped.get('study_design') else 'N/A'}"
        )

        return mapped

    def close(self):
        """关闭会话"""
        self.session.close()


def get_client() -> ClinicalTrialsGovClient:
    """创建并返回客户端实例（便捷函数）"""
    return ClinicalTrialsGovClient()
