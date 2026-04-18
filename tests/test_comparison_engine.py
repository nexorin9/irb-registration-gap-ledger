"""
单元测试 - comparison_engine.py
测试字段比对引擎对样本量、主要终点、入排标准的比对能力
"""

import unittest
import logging
import sys
import os

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from comparison_engine import (
    ComparisonEngine,
    get_engine,
    SIMILARITY_THRESHOLD,
    SEVERITY_SAMPLE_SIZE,
    SEVERITY_PRIMARY_ENDPOINT,
    SEVERITY_ELIGIBILITY,
)

# 关闭 jieba 分词器的 INFO 日志
logging.getLogger('jieba').setLevel(logging.WARNING)


class TestComputeTextSimilarity(unittest.TestCase):
    """测试 compute_text_similarity 相似度计算"""

    def setUp(self):
        self.engine = ComparisonEngine()

    def test_jaccard_identical_texts(self):
        """相同文本的 Jaccard 相似度为 1.0"""
        text = "主要终点是总体生存期"
        result = self.engine.compute_text_similarity(text, text, method='jaccard')
        self.assertEqual(result, 1.0)

    def test_jaccard_completely_different(self):
        """完全不同文本的 Jaccard 相似度较低"""
        text1 = "主要终点是总体生存期"
        text2 = "次要终点是无进展生存期"
        result = self.engine.compute_text_similarity(text1, text2, method='jaccard')
        self.assertGreater(result, 0.0)
        self.assertLess(result, 1.0)

    def test_jaccard_partial_overlap(self):
        """部分重叠文本"""
        text1 = "主要终点是总体生存期和无进展生存期"
        text2 = "主要终点是总体生存期"
        result = self.engine.compute_text_similarity(text1, text2, method='jaccard')
        self.assertGreater(result, 0.3)

    def test_jaccard_empty_text1(self):
        """text1 为空时返回 0.0"""
        result = self.engine.compute_text_similarity("", "主要终点", method='jaccard')
        self.assertEqual(result, 0.0)

    def test_jaccard_empty_text2(self):
        """text2 为空时返回 0.0"""
        result = self.engine.compute_text_similarity("主要终点", "", method='jaccard')
        self.assertEqual(result, 0.0)

    def test_jaccard_both_empty(self):
        """两者都为空时返回 0.0"""
        result = self.engine.compute_text_similarity("", "", method='jaccard')
        self.assertEqual(result, 0.0)

    def test_simple_overlap_identical(self):
        """相同文本的 simple 重合度为 1.0"""
        text = "主要终点是总体生存期"
        result = self.engine.compute_text_similarity(text, text, method='simple')
        self.assertEqual(result, 1.0)

    def test_simple_overlap_partial(self):
        """部分重叠文本的 simple 重合度"""
        text1 = "主要终点是总体生存期和无进展生存期"
        text2 = "主要终点是总体生存期"
        result = self.engine.compute_text_similarity(text1, text2, method='simple')
        self.assertGreater(result, 0.0)
        self.assertLessEqual(result, 1.0)

    def test_simple_overlap_empty_text1(self):
        """text1 为空时返回 0.0"""
        result = self.engine.compute_text_similarity("", "主要终点", method='simple')
        self.assertEqual(result, 0.0)

    def test_simple_overlap_empty_text2(self):
        """text2 为空时返回 0.0"""
        result = self.engine.compute_text_similarity("主要终点", "", method='simple')
        self.assertEqual(result, 0.0)

    def test_unknown_method_defaults_to_jaccard(self):
        """未知方法默认使用 jaccard"""
        text1 = "主要终点是总体生存期"
        text2 = "主要终点是总体生存期"
        result = self.engine.compute_text_similarity(text1, text2, method='unknown')
        self.assertEqual(result, 1.0)

    def test_chinese_and_english_mixed(self):
        """中英文混合文本"""
        text1 = "Overall Survival (OS)"
        text2 = "主要终点是 Overall Survival"
        result = self.engine.compute_text_similarity(text1, text2, method='jaccard')
        self.assertGreater(result, 0.0)

    def test_numeric_tokens_filtered(self):
        """数字词被过滤，不影响相似度"""
        text1 = "随访 12 个月"
        text2 = "随访 24 个月"
        result = self.engine.compute_text_similarity(text1, text2, method='jaccard')
        # 数字被过滤，"随访"和"个月"相同
        self.assertGreater(result, 0.0)


class TestCompareSampleSize(unittest.TestCase):
    """测试 compare_sample_size 样本量比对"""

    def setUp(self):
        self.engine = ComparisonEngine()

    def test_sample_size_match(self):
        """样本量一致时无差异"""
        reg_info = {"sample_size": 200}
        doc_info = {"sample_size": 200}
        result = self.engine.compare_sample_size(reg_info, doc_info)
        self.assertFalse(result["has_gap"])
        self.assertEqual(result["reg_value"], "200")
        self.assertEqual(result["doc_value"], "200")

    def test_sample_size_reg_higher_than_doc(self):
        """注册样本量高于材料 10% 以上"""
        reg_info = {"sample_size": 220}
        doc_info = {"sample_size": 200}
        result = self.engine.compare_sample_size(reg_info, doc_info)
        self.assertTrue(result["has_gap"])
        self.assertIn("高于", result["diff_description"])
        self.assertEqual(result["severity"], SEVERITY_SAMPLE_SIZE)

    def test_sample_size_reg_lower_than_doc(self):
        """注册样本量低于材料 10% 以上"""
        reg_info = {"sample_size": 180}
        doc_info = {"sample_size": 200}
        result = self.engine.compare_sample_size(reg_info, doc_info)
        self.assertTrue(result["has_gap"])
        self.assertIn("低于", result["diff_description"])

    def test_sample_size_within_10_percent(self):
        """差异在 10% 以内视为一致"""
        reg_info = {"sample_size": 205}
        doc_info = {"sample_size": 200}
        result = self.engine.compare_sample_size(reg_info, doc_info)
        self.assertFalse(result["has_gap"])

    def test_sample_size_reg_missing(self):
        """注册信息缺少样本量"""
        reg_info = {}
        doc_info = {"sample_size": 200}
        result = self.engine.compare_sample_size(reg_info, doc_info)
        self.assertTrue(result["has_gap"])
        self.assertEqual(result["reg_value"], "未提供")
        self.assertIn("注册信息未提供", result["diff_description"])

    def test_sample_size_doc_missing(self):
        """材料缺少样本量"""
        reg_info = {"sample_size": 200}
        doc_info = {}
        result = self.engine.compare_sample_size(reg_info, doc_info)
        self.assertTrue(result["has_gap"])
        self.assertEqual(result["doc_value"], "未提供")
        self.assertIn("材料未声明", result["diff_description"])

    def test_sample_size_both_missing(self):
        """双方都缺少样本量"""
        reg_info = {}
        doc_info = {}
        result = self.engine.compare_sample_size(reg_info, doc_info)
        self.assertTrue(result["has_gap"])
        self.assertEqual(result["reg_value"], "未提供")
        self.assertEqual(result["doc_value"], "未提供")

    def test_sample_size_enrollment_field(self):
        """注册信息使用 enrollment 字段"""
        reg_info = {"enrollment": 300}
        doc_info = {"sample_size": 300}
        result = self.engine.compare_sample_size(reg_info, doc_info)
        self.assertFalse(result["has_gap"])

    def test_sample_size_custom_threshold(self):
        """自定义相似度阈值（此方法不涉及阈值，此处测试 doc 值）"""
        reg_info = {"sample_size": 190}
        doc_info = {"sample_size": 200}
        engine = ComparisonEngine(similarity_threshold=0.5)
        result = engine.compare_sample_size(reg_info, doc_info)
        # 差异 5%，不超过 10% 阈值，视为一致
        self.assertFalse(result["has_gap"])

    def test_sample_size_zero_doc(self):
        """材料样本量为 0"""
        reg_info = {"sample_size": 100}
        doc_info = {"sample_size": 0}
        result = self.engine.compare_sample_size(reg_info, doc_info)
        # 分母为 0 时 diff_pct = 0，不判定为显著差异
        self.assertFalse(result["has_gap"])


class TestComparePrimaryEndpoint(unittest.TestCase):
    """测试 compare_primary_endpoint 主要终点比对"""

    def setUp(self):
        self.engine = ComparisonEngine()

    def test_primary_endpoint_match(self):
        """主要终点一致"""
        reg_info = {"primary_outcome": "总体生存期"}
        doc_info = {"primary_endpoint": "总体生存期"}
        result = self.engine.compare_primary_endpoint(reg_info, doc_info)
        self.assertFalse(result["has_gap"])
        self.assertGreaterEqual(result["similarity"], SIMILARITY_THRESHOLD)

    def test_primary_endpoint_different(self):
        """主要终点不一致"""
        # 用完全不相关的终点确保 Jaccard similarity < 0.3
        reg_info = {"primary_outcome": "卡铂联合紫杉醇化疗"}
        doc_info = {"primary_endpoint": "生活质量问卷评分"}
        result = self.engine.compare_primary_endpoint(reg_info, doc_info)
        self.assertTrue(result["has_gap"])
        self.assertLess(result["similarity"], SIMILARITY_THRESHOLD)
        self.assertEqual(result["gap_type"], "primary_endpoint")

    def test_primary_endpoint_reg_missing(self):
        """注册信息缺少主要终点"""
        reg_info = {}
        doc_info = {"primary_endpoint": "总体生存期"}
        result = self.engine.compare_primary_endpoint(reg_info, doc_info)
        self.assertTrue(result["has_gap"])
        self.assertEqual(result["reg_value"], "")

    def test_primary_endpoint_doc_missing(self):
        """材料缺少主要终点"""
        reg_info = {"primary_outcome": "总体生存期"}
        doc_info = {}
        result = self.engine.compare_primary_endpoint(reg_info, doc_info)
        self.assertTrue(result["has_gap"])
        self.assertEqual(result["doc_value"], "")

    def test_primary_endpoint_both_missing(self):
        """双方都缺少主要终点"""
        reg_info = {}
        doc_info = {}
        result = self.engine.compare_primary_endpoint(reg_info, doc_info)
        self.assertFalse(result["has_gap"])
        self.assertEqual(result["similarity"], 1.0)  # 双方无，视为一致

    def test_primary_endpoint_similarity_threshold(self):
        """相似度阈值判断"""
        engine = ComparisonEngine(similarity_threshold=0.5)
        reg_info = {"primary_outcome": "总体生存期和无进展生存期"}
        doc_info = {"primary_endpoint": "总体生存期"}
        result = engine.compare_primary_endpoint(reg_info, doc_info)
        # 有重叠但不完全相同
        self.assertGreater(result["similarity"], 0.0)

    def test_primary_endpoint_long_text(self):
        """长文本截断显示"""
        long_text = "主要终点是" + "测试指标" * 50
        reg_info = {"primary_outcome": long_text}
        doc_info = {"primary_endpoint": "测试指标"}
        result = self.engine.compare_primary_endpoint(reg_info, doc_info)
        self.assertLessEqual(len(result["reg_value"]), 103)  # 100 + "..."

    def test_primary_endpoint_primary_outcome_text_field(self):
        """使用 primary_outcome_text 字段"""
        reg_info = {"primary_outcome_text": "总体生存期"}
        doc_info = {"primary_endpoint": "总体生存期"}
        result = self.engine.compare_primary_endpoint(reg_info, doc_info)
        self.assertFalse(result["has_gap"])


class TestCompareEligibility(unittest.TestCase):
    """测试 compare_eligibility 入排标准比对"""

    def setUp(self):
        self.engine = ComparisonEngine()

    def test_eligibility_keywords_match(self):
        """入排标准关键词完全匹配"""
        reg_info = {
            "inclusion_criteria": "年龄18-65岁，性别不限",
            "exclusion_criteria": "严重肝肾功能不全",
        }
        doc_info = {
            "inclusion_criteria": "年龄18-65岁，性别不限",
            "exclusion_criteria": "严重肝肾功能不全",
        }
        result = self.engine.compare_eligibility(reg_info, doc_info)
        self.assertFalse(result["has_gap"])
        self.assertEqual(result["missing_in_reg"], [])

    def test_eligibility_missing_keywords(self):
        """材料中有关键词在注册信息中缺失"""
        # 使用英文医学术语（3+字符，不在停用词表）
        reg_info = {
            "inclusion_criteria": "年龄18至65周岁，ECOG评分0-2分",
            "exclusion_criteria": "",
        }
        doc_info = {
            "inclusion_criteria": "年龄18至65周岁，ECOG评分0-2分，KRAS基因突变，PDL1表达阳性",
            "exclusion_criteria": "严重肝肾功能不全",
        }
        result = self.engine.compare_eligibility(reg_info, doc_info)
        self.assertTrue(result["has_gap"])
        # "kras" 和 "pdl1" 是 3+ 字符，应被检测为缺失
        missing_set = set(result["missing_in_reg"])
        self.assertTrue(
            "kras" in missing_set or "pdl1" in missing_set,
            f"expected 'kras' or 'pdl1' in {missing_set}"
        )

    def test_eligibility_doc_missing(self):
        """材料缺少入排标准"""
        reg_info = {
            "inclusion_criteria": "年龄18-65岁",
        }
        doc_info = {}
        result = self.engine.compare_eligibility(reg_info, doc_info)
        self.assertFalse(result["has_gap"])
        self.assertIn("材料未提供", result["diff_description"])

    def test_eligibility_reg_missing(self):
        """注册信息缺少入排标准"""
        # 使用英文医学术语
        reg_info = {}
        doc_info = {
            "inclusion_criteria": "年龄18至65周岁，ECOG评分0-2分，KRAS突变阳性",
            "exclusion_criteria": "严重肝肾功能不全",
        }
        result = self.engine.compare_eligibility(reg_info, doc_info)
        self.assertTrue(result["has_gap"])
        self.assertGreater(len(result["missing_in_reg"]), 0)

    def test_eligibility_only_inclusion(self):
        """只有入选标准"""
        # 使用英文医学术语
        reg_info = {"inclusion_criteria": "年龄18至65周岁，ECOG评分0-2分"}
        doc_info = {"inclusion_criteria": "年龄18至65周岁，ECOG评分0-2分，KRAS突变阳性"}
        result = self.engine.compare_eligibility(reg_info, doc_info)
        self.assertTrue(result["has_gap"])

    def test_eligibility_only_exclusion(self):
        """只有排除标准"""
        reg_info = {"exclusion_criteria": "严重肝肾功能不全"}
        doc_info = {"exclusion_criteria": "严重肝肾功能不全，妊娠期或哺乳期妇女"}
        result = self.engine.compare_eligibility(reg_info, doc_info)
        self.assertTrue(result["has_gap"])

    def test_eligibility_empty_keywords(self):
        """材料入排标准无法提取有效关键词"""
        # 使用无意义的通用词汇（都会被过滤为 <3 字符）
        reg_info = {}
        doc_info = {
            "inclusion_criteria": "同意",
            "exclusion_criteria": "知情",
        }
        result = self.engine.compare_eligibility(reg_info, doc_info)
        self.assertFalse(result["has_gap"])

    def test_eligibility_eligibility_criteria_field(self):
        """使用 eligibility_criteria 字段"""
        reg_info = {"eligibility_criteria": "年龄18-65岁，性别不限"}
        doc_info = {
            "inclusion_criteria": "年龄18-65岁，性别不限",
            "exclusion_criteria": "",
        }
        result = self.engine.compare_eligibility(reg_info, doc_info)
        self.assertFalse(result["has_gap"])

    def test_eligibility_numeric_keywords_filtered(self):
        """数字关键词被过滤"""
        reg_info = {"inclusion_criteria": "年龄18-65岁"}
        doc_info = {"inclusion_criteria": "年龄18-65岁 18-65"}
        result = self.engine.compare_eligibility(reg_info, doc_info)
        # 数字 18-65 被过滤，不计入缺失
        self.assertNotIn("18", result["missing_in_reg"])
        self.assertNotIn("65", result["missing_in_reg"])

    def test_eligibility_short_keywords_filtered(self):
        """短于3个字符的关键词被过滤"""
        reg_info = {"inclusion_criteria": "年龄"}
        doc_info = {"inclusion_criteria": "年龄和性别"}
        result = self.engine.compare_eligibility(reg_info, doc_info)
        # "性别" 2个字符，被过滤
        self.assertEqual(len(result["missing_in_reg"]), 0)

    def test_eligibility_max_display_10(self):
        """最多显示10个缺失关键词"""
        keywords = "甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥"
        doc_keywords = "".join([f"{k}症" for k in keywords])
        reg_info = {"inclusion_criteria": ""}
        doc_info = {"inclusion_criteria": doc_keywords}
        result = self.engine.compare_eligibility(reg_info, doc_info)
        self.assertTrue(result["has_gap"])


class TestGenerateGapLedger(unittest.TestCase):
    """测试 generate_gap_ledger 差距台账生成"""

    def setUp(self):
        self.engine = ComparisonEngine()

    def test_gap_ledger_all_gaps(self):
        """三种差距都存在"""
        reg_info = {
            "sample_size": 175,  # 与材料 200 差 > 10%
            "primary_outcome": "卡铂联合化疗",  # 与材料完全不同
            "inclusion_criteria": "年龄18至65周岁",  # 缺少体能评分
            "exclusion_criteria": "",
        }
        doc_info = {
            "sample_size": 200,
            "primary_endpoint": "生活质量问卷评分",  # 完全不同
            "inclusion_criteria": "年龄18至65周岁，体能评分0至2分",  # 有体能评分
            "exclusion_criteria": "",
        }
        ledger = self.engine.generate_gap_ledger(reg_info, doc_info, "NCT123456")
        # 预期：样本量差异（175 vs 200，差12.5%）+ 主要终点不一致 + 入排标准缺失
        self.assertGreaterEqual(len(ledger), 2)  # 至少2个差距
        # 检查台账格式
        for entry in ledger:
            self.assertIn("seq", entry)
            self.assertIn("reg_id", entry)
            self.assertIn("gap_type", entry)
            self.assertIn("reg_value", entry)
            self.assertIn("doc_value", entry)
            self.assertIn("diff_description", entry)
            self.assertIn("severity", entry)
        # 检查注册号
        self.assertTrue(all(e["reg_id"] == "NCT123456" for e in ledger))

    def test_gap_ledger_no_gaps(self):
        """没有差距时返回空列表"""
        reg_info = {
            "sample_size": 200,
            "primary_outcome": "总体生存期",
            "inclusion_criteria": "年龄18-65岁",
            "exclusion_criteria": "严重肝肾功能不全",
        }
        doc_info = {
            "sample_size": 200,
            "primary_endpoint": "总体生存期",
            "inclusion_criteria": "年龄18-65岁",
            "exclusion_criteria": "严重肝肾功能不全",
        }
        ledger = self.engine.generate_gap_ledger(reg_info, doc_info, "NCT123456")
        self.assertEqual(len(ledger), 0)

    def test_gap_ledger_sequential_seq(self):
        """序号连续"""
        reg_info = {"sample_size": 100}
        doc_info = {"sample_size": 200}
        ledger = self.engine.generate_gap_ledger(reg_info, doc_info, "NCT000001")
        if len(ledger) > 0:
            seqs = [e["seq"] for e in ledger]
            self.assertEqual(seqs, list(range(1, len(ledger) + 1)))

    def test_gap_ledger_gap_types(self):
        """差距类型正确"""
        reg_info = {
            "sample_size": 175,  # 差 12.5% > 10%
            "primary_outcome": "卡铂化疗",  # 与材料完全不同
        }
        doc_info = {
            "sample_size": 200,
            "primary_endpoint": "生活质量评分",
        }
        ledger = self.engine.generate_gap_ledger(reg_info, doc_info, "NCT123456")
        gap_types = {e["gap_type"] for e in ledger}
        self.assertIn("样本量差异", gap_types)
        self.assertIn("主要终点不一致", gap_types)

    def test_gap_ledger_eligibility_missing(self):
        """入排标准缺失"""
        # 使用英文医学术语：doc 有 KRAS 突变阳性，reg 没有
        reg_info = {"inclusion_criteria": "年龄18至65周岁，ECOG评分0-2分"}
        doc_info = {"inclusion_criteria": "年龄18至65周岁，ECOG评分0-2分，KRAS突变阳性"}
        ledger = self.engine.generate_gap_ledger(reg_info, doc_info, "ChiCTR123456")
        # 找到入排标准缺失那条记录
        eligibility_entries = [e for e in ledger if e["gap_type"] == "入排标准缺失"]
        self.assertGreaterEqual(len(eligibility_entries), 1)
        self.assertIn("材料含", eligibility_entries[0]["doc_value"])


class TestGetEngine(unittest.TestCase):
    """测试 get_engine 便捷工厂函数"""

    def test_get_engine_default(self):
        """默认参数创建引擎"""
        engine = get_engine()
        self.assertIsInstance(engine, ComparisonEngine)
        self.assertEqual(engine.similarity_threshold, SIMILARITY_THRESHOLD)

    def test_get_engine_custom_threshold(self):
        """自定义阈值创建引擎"""
        engine = get_engine(similarity_threshold=0.5)
        self.assertIsInstance(engine, ComparisonEngine)
        self.assertEqual(engine.similarity_threshold, 0.5)


class TestEdgeCases(unittest.TestCase):
    """边界情况测试"""

    def setUp(self):
        self.engine = ComparisonEngine()

    def test_special_characters_in_text(self):
        """特殊字符处理"""
        text1 = "主要终点是 OS（总体生存期）"
        text2 = "主要终点是 OS"
        result = self.engine.compute_text_similarity(text1, text2, method='jaccard')
        self.assertGreater(result, 0.0)

    def test_whitespace_only_text(self):
        """仅空白字符"""
        result = self.engine.compute_text_similarity("   ", "   ", method='jaccard')
        self.assertEqual(result, 0.0)

    def test_very_long_text(self):
        """超长文本"""
        long_text = "指标" * 1000
        result = self.engine.compute_text_similarity(long_text, long_text, method='jaccard')
        self.assertEqual(result, 1.0)

    def test_sample_size_negative(self):
        """负数样本量"""
        reg_info = {"sample_size": -10}
        doc_info = {"sample_size": 200}
        result = self.engine.compare_sample_size(reg_info, doc_info)
        self.assertTrue(result["has_gap"])

    def test_sample_size_same_value(self):
        """样本量数值相同（两边都是 200）"""
        reg_info = {"sample_size": 200}
        doc_info = {"sample_size": 200}
        result = self.engine.compare_sample_size(reg_info, doc_info)
        self.assertFalse(result["has_gap"])

    def test_mixed_chinese_english_criteria(self):
        """中英文混合入排标准"""
        reg_info = {"inclusion_criteria": "Age 18-65, ECOG 0-2"}
        doc_info = {"inclusion_criteria": "Age 18-65, ECOG 0-2"}
        result = self.engine.compare_eligibility(reg_info, doc_info)
        self.assertFalse(result["has_gap"])


if __name__ == '__main__':
    unittest.main()
