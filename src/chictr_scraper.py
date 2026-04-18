"""
ChiCTR (Chinese Clinical Trial Registry) Web Scraper

从 ChiCTR 网站（chictr.org.cn）按注册号抓取试验注册信息。
支持处理动态加载、基本反爬机制、请求限流和指数退避重试。
"""

import logging
import random
import time
from typing import Optional, Dict, Any

import requests
from bs4 import BeautifulSoup

from utils import RateLimiter, is_dry_run

logger = logging.getLogger(__name__)

# ChiCTR 搜索页面 URL（按注册号搜索）
SEARCH_URL = "http://www.chictr.org.cn/searchproj.aspx"

# ChiCTR 注册详情页面 URL 模式
DETAIL_URL_TEMPLATE = "http://www.chictr.org.cn/showproj.aspx?proj={proj_id}"

# 请求超时（秒）
DEFAULT_TIMEOUT = 30

# 请求间隔下限/上限（秒），用于反爬
MIN_REQUEST_INTERVAL = 3
MAX_REQUEST_INTERVAL = 8

# 最大重试次数
MAX_RETRIES = 3

# 限流配置：每分钟最多60次
RATE_LIMIT_REQUESTS = 60
RATE_LIMIT_WINDOW = 60.0


class ChictrScraper:
    """ChiCTR 网页爬虫客户端"""

    def __init__(
        self,
        timeout: int = DEFAULT_TIMEOUT,
        min_interval: float = MIN_REQUEST_INTERVAL,
        max_interval: float = MAX_REQUEST_INTERVAL,
        max_retries: int = MAX_RETRIES,
        rate_limit_requests: int = RATE_LIMIT_REQUESTS,
        rate_limit_window: float = RATE_LIMIT_WINDOW,
    ):
        """
        初始化爬虫

        Args:
            timeout: 请求超时时间（秒）
            min_interval: 请求间隔下限（秒）
            max_interval: 请求间隔上限（秒）
            max_retries: 最大重试次数
            rate_limit_requests: 限流 - 每分钟最大请求数
            rate_limit_window: 限流 - 时间窗口大小（秒）
        """
        self.timeout = timeout
        self.min_interval = min_interval
        self.max_interval = max_interval
        self.max_retries = max_retries
        self.session = requests.Session()

        # 构造模拟浏览器的请求头
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Referer": "http://www.chictr.org.cn/",
        })

        # 记录上次请求时间（用于请求间隔控制）
        self._last_request_time = 0.0

        # 创建限流器（直接实例化，不使用装饰器）
        self._rate_limiter = RateLimiter(
            max_requests=rate_limit_requests,
            window_seconds=rate_limit_window,
        )

    def _wait_for_rate_limit(self) -> None:
        """等待足够的时间以避免频繁请求（全局限流 + 随机间隔）"""
        # 全局限流
        self._rate_limiter.wait_and_acquire()

        # 随机间隔（反爬）
        elapsed = time.time() - self._last_request_time
        interval = random.uniform(self.min_interval, self.max_interval)
        if elapsed < interval:
            sleep_time = interval - elapsed
            logger.debug(f"[chictr_scraper] 等待 {sleep_time:.2f}s 以避免频繁请求")
            time.sleep(sleep_time)
        self._last_request_time = time.time()

    def _get_with_retry(self, url: str, **kwargs) -> Optional[requests.Response]:
        """
        带重试的 GET 请求（指数退避）

        Args:
            url: 请求 URL
            **kwargs: 传递给 requests.get 的其他参数

        Returns:
            成功返回 Response 对象，失败返回 None
        """
        last_exception = None

        for attempt in range(self.max_retries):
            try:
                response = self.session.get(url, timeout=self.timeout, **kwargs)
                return response
            except requests.exceptions.Timeout as e:
                last_exception = e
                if attempt < self.max_retries - 1:
                    delay = min(2.0 ** attempt * 1.0, 30.0)
                    logger.warning(
                        f"[chictr_scraper] URL {url} 第 {attempt + 1} 次尝试超时，"
                        f"等待 {delay:.1f}s 后重试"
                    )
                    time.sleep(delay)
            except requests.exceptions.RequestException as e:
                last_exception = e
                if attempt < self.max_retries - 1:
                    delay = min(2.0 ** attempt * 1.0, 30.0)
                    logger.warning(
                        f"[chictr_scraper] URL {url} 第 {attempt + 1} 次尝试异常: {e}，"
                        f"等待 {delay:.1f}s 后重试"
                    )
                    time.sleep(delay)

        logger.error(f"[chictr_scraper] URL {url} 经过 {self.max_retries} 次重试均失败")
        return None

    def _search_by_reg_id(self, reg_id: str) -> Optional[str]:
        """
        在 ChiCTR 搜索页面按注册号搜索，获取详情页 proj_id

        Args:
            reg_id: ChiCTR 注册号（如 "ChiCTR2000029487"）

        Returns:
            详情页 proj_id，若未找到返回 None
        """
        self._wait_for_rate_limit()

        # 构造搜索表单数据
        # ChiCTR 搜索页面使用 POST，参数名为 "txt_keyword"
        form_data = {
            "txt_keyword": reg_id.strip(),
            "btn_search": "搜索",
        }

        logger.debug(f"[chictr_scraper] 搜索注册号: {reg_id}")

        try:
            response = self.session.post(
                SEARCH_URL,
                data=form_data,
                timeout=self.timeout,
                allow_redirects=True,
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            logger.error(f"[chictr_scraper] 搜索请求失败: {e}")
            return None

        # 解析搜索结果页面，查找匹配项
        soup = BeautifulSoup(response.text, "html.parser")

        # 查找搜索结果表格中的链接
        # ChiCTR 搜索结果通常在 table#gridview 或类似的 GridView 控件中
        result_table = soup.find("table", {"id": "gridview"}) or soup.find("table", {"class": "table"})

        if result_table:
            rows = result_table.find_all("tr")
            for row in rows:
                link = row.find("a")
                if link and link.get("href"):
                    href = link.get("href", "")
                    # href 格式如: "showproj.aspx?proj=12345"
                    if "showproj" in href.lower() and reg_id.strip().lower() in link.get_text().lower():
                        # 提取 proj_id
                        import re
                        match = re.search(r"[?&]proj=([^&]+)", href)
                        if match:
                            proj_id = match.group(1)
                            logger.debug(f"[chictr_scraper] 找到注册号 {reg_id}，proj_id={proj_id}")
                            return proj_id

        # 备选：在页面文本中直接查找
        if reg_id.strip().lower() in response.text.lower():
            import re
            match = re.search(r"[?&]proj=([^&\"]+)", response.text)
            if match:
                proj_id = match.group(1)
                logger.debug(f"[chictr_scraper] 通过备选方式找到注册号 {reg_id}，proj_id={proj_id}")
                return proj_id

        logger.warning(f"[chictr_scraper] 未找到注册号 {reg_id} 的搜索结果")
        return None

    def _fetch_detail_page(self, proj_id: str) -> Optional[BeautifulSoup]:
        """
        获取 ChiCTR 详情页并解析

        Args:
            proj_id: 项目 ID

        Returns:
            BeautifulSoup 对象，解析失败返回 None
        """
        self._wait_for_rate_limit()

        detail_url = DETAIL_URL_TEMPLATE.format(proj_id=proj_id)

        logger.debug(f"[chictr_scraper] 获取详情页: {detail_url}")

        response = self._get_with_retry(detail_url)
        if response is None:
            return None

        if response.status_code == 404:
            logger.warning(f"[chictr_scraper] 详情页不存在 (404): proj_id={proj_id}")
            return None

        if response.status_code >= 500:
            logger.error(f"[chictr_scraper] 详情页服务器错误 ({response.status_code}): proj_id={proj_id}")
            return None

        try:
            soup = BeautifulSoup(response.text, "html.parser")
            return soup
        except Exception as e:
            logger.error(f"[chictr_scraper] BeautifulSoup 解析失败: {e}")
            return None

    def _extract_field(self, soup: BeautifulSoup, label: str) -> str:
        """
        从详情页提取指定标签的字段值

        Args:
            soup: BeautifulSoup 对象
            label: 字段标签（如 "注册号", "试验名称"）

        Returns:
            字段值，若未找到返回空字符串
        """
        # 常见模式：<td>标签包含label，后续<td>包含值
        # 或 <tr><th>label</th><td>value</td></tr>
        label = label.strip()

        # 尝试在 th/td 结构中查找
        rows = soup.find_all("tr")
        for row in rows:
            th = row.find("th")
            td = row.find("td")
            if th and td:
                if label in th.get_text():
                    return td.get_text(strip=True)

        # 尝试在 table 中查找
        tables = soup.find_all("table")
        for table in tables:
            cells = table.find_all(["td", "th"])
            for i, cell in enumerate(cells):
                if label in cell.get_text():
                    # 下一个单元格可能是值
                    if i + 1 < len(cells):
                        next_cell = cells[i + 1]
                        if next_cell.name in ("td", "th"):
                            return next_cell.get_text(strip=True)
                    # 或者同一个单元格的文本
                    text = cell.get_text(strip=True)
                    if text != label:
                        return text.replace(label, "").strip()

        # 尝试在 div/span/p 中按 class 或 id 查找
        elements = soup.find_all(["div", "span", "p"])
        for el in elements:
            el_text = el.get_text(strip=True)
            if label in el_text:
                # 返回标签后的内容
                value = el_text.split(label)
                if len(value) > 1:
                    return value[-1].strip()

        return ""

    def _parse_detail_page(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """
        解析 ChiCTR 详情页，提取所有关键字段

        Args:
            soup: BeautifulSoup 对象

        Returns:
            标准化的字段字典
        """
        result = {
            "reg_id": "",           # 注册号
            "trial_name": "",       # 试验名称
            "applicant": "",        # 申请人
            "ethics_committee": "", # 伦理委员会
            "ethics_date": "",      # 伦理审查日期
            "primary_outcome": "",  # 主要终点
            "inclusion_criteria": "",  # 入选标准
            "exclusion_criteria": "",  # 排除标准
            "sample_size": None,    # 样本量（数值）
            "study_design": "",     # 研究设计
            "source": "chictr",
        }

        # 提取各字段
        # 注册号
        result["reg_id"] = self._extract_field(soup, "注册号")
        if not result["reg_id"]:
            result["reg_id"] = self._extract_field(soup, "ChiCTR号")

        # 试验名称
        result["trial_name"] = self._extract_field(soup, "试验名称")
        if not result["trial_name"]:
            result["trial_name"] = self._extract_field(soup, "研究课题名")

        # 申请人
        result["applicant"] = self._extract_field(soup, "申请人")

        # 伦理委员会
        result["ethics_committee"] = self._extract_field(soup, "伦理委员会")
        if not result["ethics_committee"]:
            result["ethics_committee"] = self._extract_field(soup, "批准本研究的伦理委员会名称")

        # 伦理审查日期
        result["ethics_date"] = self._extract_field(soup, "伦理审查日期")
        if not result["ethics_date"]:
            result["ethics_date"] = self._extract_field(soup, "伦理批准日期")

        # 主要终点
        result["primary_outcome"] = self._extract_field(soup, "主要终点")
        if not result["primary_outcome"]:
            result["primary_outcome"] = self._extract_field(soup, "主要疗效指标")

        # 样本量 - 尝试提取数值
        sample_text = self._extract_field(soup, "样本量")
        if not sample_text:
            sample_text = self._extract_field(soup, "目标样本大小")
        import re
        if sample_text:
            match = re.search(r"\d+", sample_text)
            if match:
                result["sample_size"] = int(match.group())

        # 研究设计
        result["study_design"] = self._extract_field(soup, "研究设计")
        if not result["study_design"]:
            result["study_design"] = self._extract_field(soup, "试验类型")

        # 入选标准
        inclusion_text = self._extract_field(soup, "入选标准")
        if not inclusion_text:
            inclusion_text = self._extract_field(soup, "纳入标准")
        result["inclusion_criteria"] = inclusion_text

        # 排除标准
        exclusion_text = self._extract_field(soup, "排除标准")
        if not exclusion_text:
            exclusion_text = self._extract_field(soup, "排除标准")
        result["exclusion_criteria"] = exclusion_text

        logger.debug(
            f"[chictr_scraper] 字段提取完成: "
            f"reg_id={result['reg_id']}, "
            f"trial_name={result['trial_name'][:30] if result['trial_name'] else 'N/A'}, "
            f"sample_size={result['sample_size']}"
        )

        return result

    def get_study_by_reg_id(self, reg_id: str) -> Optional[Dict[str, Any]]:
        """
        按 ChiCTR 注册号查询试验注册信息（带限流和重试）

        Args:
            reg_id: ChiCTR 注册号（如 "ChiCTR2000029487"）

        Returns:
            标准化字段字典，若查询失败返回 None
        """
        # Dry-run 模式检查
        if is_dry_run():
            logger.info(f"[chictr_scraper] [dry_run] 跳过实际请求: reg_id={reg_id}")
            return None

        if not reg_id or not reg_id.strip():
            logger.error("[chictr_scraper] 注册号为空")
            return None

        reg_id = reg_id.strip()

        logger.debug(f"[chictr_scraper] 查询注册号: {reg_id}")

        # Step 1: 搜索页面查找 proj_id
        proj_id = self._search_by_reg_id(reg_id)
        if proj_id is None:
            logger.warning(f"[chictr_scraper] 未找到注册号 {reg_id} 对应的项目")
            return None

        # Step 2: 获取详情页
        soup = self._fetch_detail_page(proj_id)
        if soup is None:
            logger.error(f"[chictr_scraper] 获取详情页失败: proj_id={proj_id}")
            return None

        # Step 3: 解析详情页
        try:
            result = self._parse_detail_page(soup)
            result["proj_id"] = proj_id
            return result
        except Exception as e:
            logger.error(f"[chictr_scraper] 解析详情页异常: {e}")
            return None

    def close(self) -> None:
        """关闭会话"""
        self.session.close()


def get_scraper() -> ChictrScraper:
    """创建并返回爬虫实例（便捷函数）"""
    return ChictrScraper()