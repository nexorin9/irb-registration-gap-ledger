"""
NLP Clause Extractor - 伦理材料条款抽取引擎

用正则+关键词模式从伦理材料文本中抽取关键条款：
- 样本量
- 主要终点
- 入排标准

使用 jieba 分词增强提取精度。
纯规则引擎，无 LLM 幻觉风险。
"""

import logging
import re
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class ClauseExtractor:
    """伦理材料条款提取器"""

    # 样本量模式（按优先级排列）
    SAMPLE_SIZE_PATTERNS = [
        # 匹配 "样本量 XXX 例" / "样本量：XXX例"
        re.compile(r"样本量[：:\s]*(\d+)\s*例", re.IGNORECASE),
        # 匹配 "入选...(\d+)例" / "入组...(\d+)例" — 用非贪婪 .*? 避免 [^\\n] 吞掉数字
        re.compile(r"(?:入选|入组).*?(\d+)\s*例", re.IGNORECASE | re.DOTALL),
        # 匹配 "共 \d+ 例" / "共计 \d+ 例"
        re.compile(r"共\s*计?\s*(\d+)\s*例", re.IGNORECASE),
        # 匹配 "(\d+)\s*例患者" / "(\d+)\s*例受试者"
        re.compile(r"(\d+)\s*例\s*(?:患者|受试者|参与者)", re.IGNORECASE),
        # 匹配 "n\s*=\s*(\d+)" / "N\s*=\s*(\d+)"
        re.compile(r"(?<![男女])[nN]\s*=\s*(\d+)", re.IGNORECASE),
    ]

    # 主要终点模式
    PRIMARY_ENDPOINT_PATTERNS = [
        # 匹配 "主要终点[：:](.*?)"
        re.compile(r"主要终点[：:]\s*(.+?)(?=\n|次要终点|次要指标|研究终点|$)", re.IGNORECASE | re.DOTALL),
        # 匹配 "主要疗效指标[：:](.*?)"
        re.compile(r"主要疗效指标[：:]\s*(.+?)(?=\n|次要终点|次要指标|$)", re.IGNORECASE | re.DOTALL),
        # 匹配 "主要评价指标[：:](.*?)"
        re.compile(r"主要评价指标[：:]\s*(.+?)(?=\n|次要终点|次要指标|$)", re.IGNORECASE | re.DOTALL),
        # 匹配 "疗效评价指标[：:](.*?)"
        re.compile(r"疗效评价指标[：:]\s*(.+?)(?=\n|次要终点|次要指标|$)", re.IGNORECASE | re.DOTALL),
        # 匹配 "终点指标[：:](.*?)"
        re.compile(r"终点指标[：:]\s*(.+?)(?=\n|次要终点|次要指标|$)", re.IGNORECASE | re.DOTALL),
    ]

    # 入选标准模式
    INCLUSION_PATTERNS = [
        re.compile(r"入选标准[：:]\s*(.+?)(?=\n\s*排除标准|排除标准|$)", re.IGNORECASE | re.DOTALL),
        re.compile(r"纳入标准[：:]\s*(.+?)(?=\n\s*排除标准|排除标准|$)", re.IGNORECASE | re.DOTALL),
        re.compile(r"入组标准[：:]\s*(.+?)(?=\n\s*排除标准|排除标准|$)", re.IGNORECASE | re.DOTALL),
    ]

    # 排除标准模式
    EXCLUSION_PATTERNS = [
        re.compile(r"排除标准[：:]\s*(.+?)(?=\n\s*入选标准|入选标准|$)", re.IGNORECASE | re.DOTALL),
        re.compile(r"剔除标准[：:]\s*(.+?)(?=\n|$)", re.IGNORECASE | re.DOTALL),
    ]

    # 预期随访时间模式
    FOLLOWUP_PATTERNS = [
        re.compile(r"随访[期时长]?[：:]\s*(\d+)\s*(?:周|月|年)", re.IGNORECASE),
        re.compile(r"观察[期时长]?[：:]\s*(\d+)\s*(?:周|月|年)", re.IGNORECASE),
        re.compile(r"研究[期时长]?[：:]\s*(\d+)\s*(?:周|月|年)", re.IGNORECASE),
    ]

    def __init__(self):
        """初始化提取器，启动 jieba 分词器"""
        import jieba
        self.jieba = jieba
        # 初始化 jieba（首次调用会加载词典）
        try:
            self.jieba.setLogLevel(logging.WARNING)
        except AttributeError:
            pass  # 旧版本 jieba 可能没有此方法
        logger.debug("[clause_extractor] jieba 分词器已初始化")

    def extract_sample_size(self, text: str) -> Optional[int]:
        """
        从文本中提取样本量

        Args:
            text: 伦理材料文本

        Returns:
            样本量数值，若未匹配到返回 None
        """
        if not text or len(text.strip()) < 5:
            logger.debug("[clause_extractor] 文本过短，跳过样本量提取")
            return None

        for pattern in self.SAMPLE_SIZE_PATTERNS:
            match = pattern.search(text)
            if match:
                try:
                    sample_size = int(match.group(1))
                    # 合理性检查：样本量应在 1-100000 之间
                    if 1 <= sample_size <= 100000:
                        logger.debug(
                            f"[clause_extractor] 提取样本量: {sample_size} "
                            f"(匹配模式: {pattern.pattern[:30]}...)"
                        )
                        return sample_size
                except (ValueError, IndexError):
                    continue

        logger.debug("[clause_extractor] 未匹配到样本量")
        return None

    def extract_primary_endpoint(self, text: str) -> str:
        """
        从文本中提取主要终点

        Args:
            text: 伦理材料文本

        Returns:
            主要终点文本片段，若未匹配到返回空字符串
        """
        if not text or len(text.strip()) < 10:
            logger.debug("[clause_extractor] 文本过短，跳过主要终点提取")
            return ""

        for pattern in self.PRIMARY_ENDPOINT_PATTERNS:
            match = pattern.search(text)
            if match:
                endpoint = match.group(1).strip()
                # 清理多余空白字符
                endpoint = re.sub(r"\s+", " ", endpoint)
                endpoint = endpoint.replace("\n", " ").replace("\r", " ")
                if len(endpoint) >= 2:
                    logger.debug(
                        f"[clause_extractor] 提取主要终点: {endpoint[:50]}..."
                    )
                    return endpoint

        logger.debug("[clause_extractor] 未匹配到主要终点")
        return ""

    def extract_eligibility(self, text: str) -> Dict[str, str]:
        """
        从文本中提取入排标准

        Args:
            text: 伦理材料文本

        Returns:
            包含 'inclusion' 和 'exclusion' 键的字典
        """
        result = {
            "inclusion": "",
            "exclusion": ""
        }

        if not text or len(text.strip()) < 10:
            logger.debug("[clause_extractor] 文本过短，跳过入排标准提取")
            return result

        # 提取入选标准
        for pattern in self.INCLUSION_PATTERNS:
            match = pattern.search(text)
            if match:
                inclusion = match.group(1).strip()
                # 清理多余空白字符
                inclusion = re.sub(r"\s+", " ", inclusion)
                inclusion = inclusion.replace("\n", " ").replace("\r", " ")
                if len(inclusion) >= 2:
                    result["inclusion"] = inclusion
                    logger.debug(
                        f"[clause_extractor] 提取入选标准: {inclusion[:50]}..."
                    )
                    break

        # 提取排除标准
        for pattern in self.EXCLUSION_PATTERNS:
            match = pattern.search(text)
            if match:
                exclusion = match.group(1).strip()
                # 清理多余空白字符
                exclusion = re.sub(r"\s+", " ", exclusion)
                exclusion = exclusion.replace("\n", " ").replace("\r", " ")
                if len(exclusion) >= 2:
                    result["exclusion"] = exclusion
                    logger.debug(
                        f"[clause_extractor] 提取排除标准: {exclusion[:50]}..."
                    )
                    break

        return result

    def extract_followup(self, text: str) -> str:
        """
        从文本中提取预期随访时间

        Args:
            text: 伦理材料文本

        Returns:
            随访时间文本（如 "12 周"），若未匹配到返回空字符串
        """
        if not text or len(text) < 10:
            return ""

        for pattern in self.FOLLOWUP_PATTERNS:
            match = pattern.search(text)
            if match:
                followup = match.group(0).strip()
                logger.debug(f"[clause_extractor] 提取随访时间: {followup}")
                return followup

        return ""

    def extract_all(self, text: str) -> Dict[str, any]:
        """
        从文本中提取所有关键条款

        Args:
            text: 伦理材料文本

        Returns:
            包含以下键的字典:
            - sample_size: int 或 None
            - primary_endpoint: str
            - inclusion_criteria: str
            - exclusion_criteria: str
            - followup: str
        """
        if not text:
            logger.debug("[clause_extractor] 文本为空，返回空结果")
            return {
                "sample_size": None,
                "primary_endpoint": "",
                "inclusion_criteria": "",
                "exclusion_criteria": "",
                "followup": "",
            }

        logger.debug(f"[clause_extractor] 开始提取条款，文本长度: {len(text)}")

        # 提取样本量
        sample_size = self.extract_sample_size(text)

        # 提取主要终点
        primary_endpoint = self.extract_primary_endpoint(text)

        # 提取入排标准
        eligibility = self.extract_eligibility(text)

        # 提取随访时间
        followup = self.extract_followup(text)

        result = {
            "sample_size": sample_size,
            "primary_endpoint": primary_endpoint,
            "inclusion_criteria": eligibility["inclusion"],
            "exclusion_criteria": eligibility["exclusion"],
            "followup": followup,
        }

        logger.debug(
            f"[clause_extractor] 提取完成: "
            f"sample_size={sample_size}, "
            f"primary_endpoint={primary_endpoint[:30] if primary_endpoint else 'N/A'}..., "
            f"inclusion={bool(eligibility['inclusion'])}, "
            f"exclusion={bool(eligibility['exclusion'])}, "
            f"followup={followup}"
        )

        return result

    def extract_keywords(self, text: str) -> Dict[str, int]:
        """
        提取文本的高频关键词（使用 jieba）

        Args:
            text: 输入文本

        Returns:
            词频统计字典（top 20）
        """
        if not text:
            return {}

        # 停用词列表
        stopwords = {
            "的", "了", "是", "在", "和", "与", "或", "及", "等", "为",
            "以", "于", "对", "于", "被", "由", "将", "可", "能", "应",
            "本", "此", "该", "其", "他", "她", "我", "你", "他", "这",
            "那", "有", "无", "并", "且", "如", "但", "而", "则", "或",
            "：", ":", "，", ",", "。", ".", "、", ";", "；", "！", "!",
            "？", "?", "（", "(", "）", ")", "【", "[", "】", "]",
            "\n", "\r", "\t", " ", "  ", "   ",
        }

        # 分词
        words = self.jieba.cut(text)
        word_freq = {}

        for word in words:
            word = word.strip()
            # 过滤停用词、标点、数字、单字
            if (
                word
                and word not in stopwords
                and not re.match(r"^[\d\.\-\+\=\%]+$", word)
                and len(word) >= 2
            ):
                word_freq[word] = word_freq.get(word, 0) + 1

        # 排序并返回 top 20
        sorted_words = sorted(
            word_freq.items(), key=lambda x: x[1], reverse=True
        )
        return dict(sorted_words[:20])


def get_extractor() -> ClauseExtractor:
    """创建并返回提取器实例（便捷函数）"""
    return ClauseExtractor()
