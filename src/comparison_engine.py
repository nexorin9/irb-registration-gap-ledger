"""
Comparison Engine - 字段比对引擎

对注册信息和伦理材料条款做字段级比对，输出差异台账。
比对规则：
- 样本量：数值对比
- 主要终点：文本相似度（Jaccard）
- 入排标准：关键词命中检测

纯规则引擎，无 LLM 幻觉风险。
"""

import logging
import re
from typing import Dict, Any, Optional, List, Tuple

logger = logging.getLogger(__name__)

# 差异严重程度枚举
SEVERITY_SAMPLE_SIZE = "high"      # 样本量差异
SEVERITY_PRIMARY_ENDPOINT = "high" # 主要终点不一致
SEVERITY_ELIGIBILITY = "medium"   # 入排标准缺失

# Jaccard 相似度阈值
SIMILARITY_THRESHOLD = 0.3  # 低于此值判定为不一致


class ComparisonEngine:
    """注册信息与伦理材料条款比对引擎"""

    def __init__(self, similarity_threshold: float = SIMILARITY_THRESHOLD):
        """
        初始化比对引擎

        Args:
            similarity_threshold: Jaccard 相似度阈值，低于此值判定为不一致
        """
        self.similarity_threshold = similarity_threshold
        logger.debug(
            f"[comparison_engine] 初始化完成，相似度阈值={similarity_threshold}"
        )

    def compute_text_similarity(
        self, text1: str, text2: str, method: str = "jaccard"
    ) -> float:
        """
        计算两个文本的相似度

        Args:
            text1: 文本1
            text2: 文本2
            method: 计算方法，支持 'jaccard'（默认）和 'simple'

        Returns:
            相似度分数（0.0 - 1.0）
        """
        if not text1 or not text2:
            return 0.0

        if method == "jaccard":
            return self._jaccard_similarity(text1, text2)
        elif method == "simple":
            return self._simple_overlap(text1, text2)
        else:
            logger.warning(f"[comparison_engine] 未知相似度方法: {method}，使用 jaccard")
            return self._jaccard_similarity(text1, text2)

    def _jaccard_similarity(self, text1: str, text2: str) -> float:
        """
        使用 Jaccard 相似度计算文本相似度

        Jaccard = |A ∩ B| / |A ∪ B|

        Args:
            text1: 文本1
            text2: 文本2

        Returns:
            Jaccard 相似度（0.0 - 1.0）
        """
        # 预处理：分词并转为小写
        import jieba

        words1 = set(
            w.lower()
            for w in jieba.cut(text1)
            if w.strip() and len(w) >= 2 and re.match(r"^[\u4e00-\u9fa5a-zA-Z0-9]+$", w)
        )
        words2 = set(
            w.lower()
            for w in jieba.cut(text2)
            if w.strip() and len(w) >= 2 and re.match(r"^[\u4e00-\u9fa5a-zA-Z0-9]+$", w)
        )

        if not words1 or not words2:
            return 0.0

        intersection = words1 & words2
        union = words1 | words2

        similarity = len(intersection) / len(union) if union else 0.0

        logger.debug(
            f"[comparison_engine] Jaccard 相似度: {similarity:.3f} "
            f"(交集={len(intersection)}, 并集={len(union)})"
        )
        return similarity

    def _simple_overlap(self, text1: str, text2: str) -> float:
        """
        使用简单词集合重合度计算相似度

        计算 text1 中的词有多少比例出现在 text2 中

        Args:
            text1: 文本1
            text2: 文本2

        Returns:
            重合度分数（0.0 - 1.0）
        """
        import jieba

        words1 = set(
            w.lower()
            for w in jieba.cut(text1)
            if w.strip() and len(w) >= 2 and re.match(r"^[\u4e00-\u9fa5a-zA-Z0-9]+$", w)
        )
        words2 = set(
            w.lower()
            for w in jieba.cut(text2)
            if w.strip() and len(w) >= 2 and re.match(r"^[\u4e00-\u9fa5a-zA-Z0-9]+$", w)
        )

        if not words1:
            return 0.0

        overlap = words1 & words2
        overlap_ratio = len(overlap) / len(words1)

        logger.debug(
            f"[comparison_engine] 简单重合度: {overlap_ratio:.3f} "
            f"(重叠词={len(overlap)}, text1词数={len(words1)})"
        )
        return overlap_ratio

    def compare_sample_size(
        self, reg_info: Dict[str, Any], doc_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        比较样本量

        Args:
            reg_info: 注册信息（来自 ctgov_client 或 chictr_scraper）
            doc_info: 伦理材料条款（来自 clause_extractor）

        Returns:
            包含差异信息的字典：
            - has_gap: bool，是否存在差异
            - reg_value: str，注册值
            - doc_value: str，材料值
            - diff_description: str，差异描述
            - severity: str，严重程度
        """
        # 从注册信息中提取样本量
        reg_sample = reg_info.get("sample_size") or reg_info.get("enrollment")

        # 从材料中提取样本量
        doc_sample = doc_info.get("sample_size")

        result = {
            "has_gap": False,
            "reg_value": str(reg_sample) if reg_sample is not None else "未提供",
            "doc_value": str(doc_sample) if doc_sample is not None else "未提供",
            "diff_description": "",
            "severity": SEVERITY_SAMPLE_SIZE,
            "gap_type": "sample_size",
        }

        # 处理缺失值情况
        if reg_sample is None and doc_sample is None:
            result["diff_description"] = "注册信息和材料均未提供样本量"
            result["has_gap"] = True
            logger.debug("[comparison_engine] 样本量：双方均未提供")
            return result

        if reg_sample is None:
            result["diff_description"] = f"注册信息未提供样本量，材料声明 {doc_sample} 例"
            result["has_gap"] = True
            logger.debug(f"[comparison_engine] 样本量：注册未提供，材料={doc_sample}")
            return result

        if doc_sample is None:
            result["diff_description"] = f"材料未声明样本量，注册登记 {reg_sample} 例"
            result["has_gap"] = True
            logger.debug(f"[comparison_engine] 样本量：材料未提供，注册={reg_sample}")
            return result

        # 计算差异
        diff = reg_sample - doc_sample
        diff_pct = (diff / doc_sample * 100) if doc_sample != 0 else 0

        # 差异阈值：10% 以上视为显著差异
        threshold_pct = 10
        is_significant = abs(diff_pct) >= threshold_pct

        if is_significant:
            result["has_gap"] = True
            direction = "高于" if diff > 0 else "低于"
            result["diff_description"] = (
                f"样本量差异：注册 {reg_sample} 例 {direction} 材料声明 {doc_sample} 例"
                f"（差值 {diff} 例，{diff_pct:+.1f}%）"
            )
            logger.debug(
                f"[comparison_engine] 样本量差异显著: "
                f"注册={reg_sample}, 材料={doc_sample}, 差异={diff_pct:+.1f}%"
            )
        else:
            result["diff_description"] = (
                f"样本量一致：注册 {reg_sample} 例，材料声明 {doc_sample} 例"
            )
            logger.debug(
                f"[comparison_engine] 样本量一致: "
                f"注册={reg_sample}, 材料={doc_sample}"
            )

        return result

    def compare_primary_endpoint(
        self, reg_info: Dict[str, Any], doc_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        比较主要终点

        Args:
            reg_info: 注册信息
            doc_info: 伦理材料条款

        Returns:
            包含差异信息的字典：
            - has_gap: bool，是否存在差异
            - reg_value: str，注册值
            - doc_value: str，材料值
            - similarity: float，相似度
            - diff_description: str，差异描述
            - severity: str，严重程度
        """
        # 从注册信息中提取主要终点
        reg_endpoint = (
            reg_info.get("primary_outcome")
            or reg_info.get("primary_outcome_text")
            or ""
        )

        # 从材料中提取主要终点
        doc_endpoint = doc_info.get("primary_endpoint") or ""

        result = {
            "has_gap": False,
            "reg_value": reg_endpoint[:100] + "..." if len(reg_endpoint) > 100 else reg_endpoint,
            "doc_value": doc_endpoint[:100] + "..." if len(doc_endpoint) > 100 else doc_endpoint,
            "similarity": 0.0,
            "diff_description": "",
            "severity": SEVERITY_PRIMARY_ENDPOINT,
            "gap_type": "primary_endpoint",
        }

        # 处理缺失值情况
        if not reg_endpoint and not doc_endpoint:
            result["diff_description"] = "注册信息和材料均未提供主要终点"
            result["similarity"] = 1.0  # 双方都无，视为一致
            logger.debug("[comparison_engine] 主要终点：双方均未提供")
            return result

        if not reg_endpoint:
            result["has_gap"] = True
            result["diff_description"] = "注册信息未提供主要终点"
            logger.debug("[comparison_engine] 主要终点：注册未提供")
            return result

        if not doc_endpoint:
            result["has_gap"] = True
            result["diff_description"] = "材料未声明主要终点"
            logger.debug("[comparison_engine] 主要终点：材料未提供")
            return result

        # 计算相似度
        similarity = self.compute_text_similarity(reg_endpoint, doc_endpoint)
        result["similarity"] = similarity

        # 判断一致性
        if similarity >= self.similarity_threshold:
            result["diff_description"] = (
                f"主要终点一致（相似度 {similarity:.2f}）"
            )
            logger.debug(
                f"[comparison_engine] 主要终点一致: 相似度={similarity:.3f}"
            )
        else:
            result["has_gap"] = True
            result["diff_description"] = (
                f"主要终点不一致（相似度 {similarity:.2f}，阈值 {self.similarity_threshold}）"
            )
            logger.debug(
                f"[comparison_engine] 主要终点不一致: "
                f"相似度={similarity:.3f}, 阈值={self.similarity_threshold}"
            )

        return result

    def _extract_keywords(self, text: str) -> set:
        """
        从文本中提取关键词（用于入排标准比较）

        Args:
            text: 输入文本

        Returns:
            关键词集合
        """
        if not text:
            return set()

        import jieba

        # 医学相关停用词
        medical_stopwords = {
            "患者", "受试者", "病人", "入选", "排除", "标准", "符合",
            "年龄", "性别", "同意", "签字", "知情", "纳入", "研究",
            "治疗", "药物", "手术", "检查", "指标", "病史", "情况",
            "个月", "周", "月", "年", "天内", "日内", "日前",
        }

        words = set(
            w.lower()
            for w in jieba.cut(text)
            if w.strip()
            and len(w) >= 2
            and re.match(r"^[\u4e00-\u9fa5a-zA-Z0-9]+$", w)
            and w not in medical_stopwords
        )
        return words

    def compare_eligibility(
        self, reg_info: Dict[str, Any], doc_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        比较入排标准

        检测材料中的入排关键词是否在注册信息中出现

        Args:
            reg_info: 注册信息
            doc_info: 伦理材料条款

        Returns:
            包含差异信息的字典：
            - has_gap: bool，是否存在差异
            - missing_in_reg: list，材料有但注册缺失的关键词
            - diff_description: str，差异描述
            - severity: str，严重程度
        """
        # 从注册信息中提取入排标准
        reg_inclusion = reg_info.get("inclusion_criteria") or ""
        reg_exclusion = reg_info.get("exclusion_criteria") or ""
        reg_eligibility = reg_info.get("eligibility_criteria") or ""

        # 从材料中提取入排标准
        doc_inclusion = doc_info.get("inclusion_criteria") or ""
        doc_exclusion = doc_info.get("exclusion_criteria") or ""

        result = {
            "has_gap": False,
            "missing_in_reg": [],
            "diff_description": "",
            "severity": SEVERITY_ELIGIBILITY,
            "gap_type": "eligibility",
        }

        # 如果材料没有入排标准，无需比较
        if not doc_inclusion and not doc_exclusion:
            result["diff_description"] = "材料未提供入排标准"
            logger.debug("[comparison_engine] 入排标准：材料未提供")
            return result

        # 从材料提取关键词
        doc_keywords = self._extract_keywords(doc_inclusion + " " + doc_exclusion)

        if not doc_keywords:
            result["diff_description"] = "材料入排标准无法提取有效关键词"
            logger.debug("[comparison_engine] 入排标准：材料关键词提取失败")
            return result

        # 从注册信息提取关键词
        reg_keywords = self._extract_keywords(
            reg_inclusion + " " + reg_exclusion + " " + reg_eligibility
        )

        # 查找材料中有但注册信息中缺失的关键词
        missing = doc_keywords - reg_keywords

        # 过滤掉一些无意义的关键词
        meaningful_missing = {
            k
            for k in missing
            if len(k) >= 3  # 至少3个字符
            and not re.match(r"^\d+$", k)  # 不是纯数字
        }

        result["missing_in_reg"] = list(meaningful_missing)

        if meaningful_missing:
            result["has_gap"] = True
            # 限制显示数量
            display_missing = list(meaningful_missing)[:10]
            missing_str = ", ".join(display_missing)
            if len(meaningful_missing) > 10:
                missing_str += f" 等（共 {len(meaningful_missing)} 项）"

            result["diff_description"] = (
                f"入排标准缺失：材料中的 {len(meaningful_missing)} 个关键词"
                f"未在注册信息中出现"
            )
            logger.debug(
                f"[comparison_engine] 入排标准缺失: "
                f"{len(meaningful_missing)} 项未在注册信息中找到"
            )
        else:
            result["diff_description"] = "入排标准关键词均可在注册信息中找到对应"
            logger.debug("[comparison_engine] 入排标准一致")

        return result

    def generate_gap_ledger(
        self,
        reg_info: Dict[str, Any],
        doc_info: Dict[str, Any],
        nct_or_reg_id: str,
    ) -> List[Dict[str, Any]]:
        """
        生成差距台账

        汇总所有差异，输出标准台账格式的字典列表

        Args:
            reg_info: 注册信息
            doc_info: 伦理材料条款
            nct_or_reg_id: 注册号（NCT号或ChiCTR注册号）

        Returns:
            包含所有差距条目的列表，每条记录包含：
            - seq: int，序号
            - reg_id: str，注册号
            - gap_type: str，差距类型
            - reg_value: str，注册值
            - doc_value: str，材料值
            - diff_description: str，差异描述
            - severity: str，严重程度
        """
        ledger = []

        # 1. 样本量比对
        sample_result = self.compare_sample_size(reg_info, doc_info)
        if sample_result["has_gap"]:
            ledger.append({
                "seq": len(ledger) + 1,
                "reg_id": nct_or_reg_id,
                "gap_type": "样本量差异",
                "reg_value": sample_result["reg_value"],
                "doc_value": sample_result["doc_value"],
                "diff_description": sample_result["diff_description"],
                "severity": sample_result["severity"],
            })

        # 2. 主要终点比对
        endpoint_result = self.compare_primary_endpoint(reg_info, doc_info)
        if endpoint_result["has_gap"]:
            ledger.append({
                "seq": len(ledger) + 1,
                "reg_id": nct_or_reg_id,
                "gap_type": "主要终点不一致",
                "reg_value": endpoint_result["reg_value"],
                "doc_value": endpoint_result["doc_value"],
                "diff_description": endpoint_result["diff_description"],
                "severity": endpoint_result["severity"],
            })

        # 3. 入排标准比对
        eligibility_result = self.compare_eligibility(reg_info, doc_info)
        if eligibility_result["has_gap"]:
            missing = eligibility_result["missing_in_reg"]
            ledger.append({
                "seq": len(ledger) + 1,
                "reg_id": nct_or_reg_id,
                "gap_type": "入排标准缺失",
                "reg_value": "见注册信息",
                "doc_value": f"材料含 {len(missing)} 个关键词",
                "diff_description": eligibility_result["diff_description"],
                "severity": eligibility_result["severity"],
            })

        logger.debug(
            f"[comparison_engine] 差距台账生成完成: "
            f"共 {len(ledger)} 条差距记录"
        )
        return ledger


def get_engine(
    similarity_threshold: float = SIMILARITY_THRESHOLD,
) -> ComparisonEngine:
    """创建并返回比对引擎实例（便捷函数）"""
    return ComparisonEngine(similarity_threshold=similarity_threshold)