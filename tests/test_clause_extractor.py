"""
单元测试 - clause_extractor.py
测试条款提取器对样本量、主要终点、入排标准的提取能力
"""

import unittest
import logging
import sys
import os

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from clause_extractor import ClauseExtractor

# 关闭 jieba 分词器的 INFO 日志
logging.getLogger('jieba').setLevel(logging.WARNING)


class TestExtractSampleSize(unittest.TestCase):
    """测试 extract_sample_size 各种模式"""

    def setUp(self):
        self.extractor = ClauseExtractor()

    def test_sample_size_simple(self):
        """匹配 '样本量 200 例' 格式"""
        text = "本研究计划样本量 200 例"
        result = self.extractor.extract_sample_size(text)
        self.assertEqual(result, 200)

    def test_sample_size_with_colon(self):
        """匹配 '样本量：200例' 格式"""
        text = "样本量：200例"
        result = self.extractor.extract_sample_size(text)
        self.assertEqual(result, 200)

    def test_sample_size_with_space(self):
        """匹配 '样本量  200  例' 多空格"""
        text = "样本量  200  例"
        result = self.extractor.extract_sample_size(text)
        self.assertEqual(result, 200)

    def test_sample_size_patients(self):
        """匹配 '200例患者' 格式"""
        text = "共入组200例患者"
        result = self.extractor.extract_sample_size(text)
        self.assertEqual(result, 200)

    def test_sample_size_subjects(self):
        """匹配 '200例受试者' 格式"""
        text = "计划入组200例受试者"
        result = self.extractor.extract_sample_size(text)
        self.assertEqual(result, 200)

    def test_sample_size_n_equals(self):
        """匹配 'n = 200' 格式"""
        text = "样本量 n = 200"
        result = self.extractor.extract_sample_size(text)
        self.assertEqual(result, 200)

    def test_sample_size_N_equals(self):
        """匹配 'N = 200' 格式"""
        text = "样本量N=200"
        result = self.extractor.extract_sample_size(text)
        self.assertEqual(result, 200)

    def test_sample_size_together(self):
        """匹配 '共计 200 例' 格式"""
        text = "本项目共计200例"
        result = self.extractor.extract_sample_size(text)
        self.assertEqual(result, 200)

    def test_sample_size_plan(self):
        """匹配 '共入组 200 例' 格式（第二优先模式）"""
        text = "共入组200例"
        result = self.extractor.extract_sample_size(text)
        self.assertEqual(result, 200)

    def test_sample_size_not_found(self):
        """未匹配到样本量时返回 None"""
        text = "本研究为探索性研究"
        result = self.extractor.extract_sample_size(text)
        self.assertIsNone(result)

    def test_sample_size_empty_text(self):
        """空文本返回 None"""
        result = self.extractor.extract_sample_size("")
        self.assertIsNone(result)

    def test_sample_size_too_short(self):
        """文本过短（<5字符）返回 None"""
        result = self.extractor.extract_sample_size("样本")
        self.assertIsNone(result)

    def test_sample_size_out_of_range_too_large(self):
        """样本量超过100000时返回 None（合理性检查）"""
        text = "样本量 200000 例"
        result = self.extractor.extract_sample_size(text)
        self.assertIsNone(result)


class TestExtractPrimaryEndpoint(unittest.TestCase):
    """测试 extract_primary_endpoint 各种格式"""

    def setUp(self):
        self.extractor = ClauseExtractor()

    def test_primary_endpoint_simple(self):
        """匹配 '主要终点：OS' 格式"""
        text = "主要终点：总生存期（OS）"
        result = self.extractor.extract_primary_endpoint(text)
        self.assertIn("总生存期", result)
        self.assertIn("OS", result)

    def test_primary_endpoint_with_colon_fullwidth(self):
        """匹配 '主要终点：' 全角冒号"""
        text = "主要终点：客观缓解率（ORR）"
        result = self.extractor.extract_primary_endpoint(text)
        self.assertIn("客观缓解率", result)

    def test_primary_endpoint_multiline(self):
        """匹配多行文本中的主要终点"""
        text = "主要终点：\n无进展生存期（PFS）\n次要终点："
        result = self.extractor.extract_primary_endpoint(text)
        self.assertIn("无进展生存期", result)
        self.assertIn("PFS", result)

    def test_primary_efficacy_indicator(self):
        """匹配 '主要疗效指标：' 格式"""
        text = "主要疗效指标：总生存期"
        result = self.extractor.extract_primary_endpoint(text)
        self.assertIn("总生存期", result)

    def test_primary_evaluation_indicator(self):
        """匹配 '主要评价指标：' 格式"""
        text = "主要评价指标：无病生存期（DFS）"
        result = self.extractor.extract_primary_endpoint(text)
        self.assertIn("无病生存期", result)

    def test_endpoint_indicator(self):
        """匹配 '终点指标：' 格式"""
        text = "终点指标：客观缓解率"
        result = self.extractor.extract_primary_endpoint(text)
        self.assertIn("客观缓解率", result)

    def test_primary_endpoint_not_found(self):
        """未匹配到主要终点时返回空字符串"""
        text = "这是一段普通的伦理材料文本，不包含主要终点信息"
        result = self.extractor.extract_primary_endpoint(text)
        self.assertEqual(result, "")

    def test_primary_endpoint_empty_text(self):
        """空文本返回空字符串"""
        result = self.extractor.extract_primary_endpoint("")
        self.assertEqual(result, "")

    def test_primary_endpoint_too_short(self):
        """文本过短（<10字符）返回空字符串"""
        result = self.extractor.extract_primary_endpoint("主要终点")
        self.assertEqual(result, "")


class TestExtractEligibility(unittest.TestCase):
    """测试 extract_eligibility 提取入排标准"""

    def setUp(self):
        self.extractor = ClauseExtractor()

    def test_inclusion_and_exclusion(self):
        """同时提取入选和排除标准"""
        text = "入选标准：\n1. 年龄18-65岁\n2. 组织学确诊\n排除标准：\n1. 妊娠期女性\n2. 严重肝肾功能不全"
        result = self.extractor.extract_eligibility(text)
        self.assertIn("年龄18-65岁", result["inclusion"])
        self.assertIn("妊娠期女性", result["exclusion"])

    def test_inclusion_standard_label(self):
        """匹配 '入选标准：' 标签"""
        text = "入选标准：年龄≥18岁"
        result = self.extractor.extract_eligibility(text)
        self.assertIn("年龄≥18岁", result["inclusion"])

    def test_enrollment_standard_label(self):
        """匹配 '入组标准：' 标签"""
        text = "入组标准：签署知情同意书"
        result = self.extractor.extract_eligibility(text)
        self.assertIn("签署知情同意书", result["inclusion"])

    def test_inclusion_criteria_label(self):
        """匹配 '纳入标准：' 标签"""
        text = "纳入标准：ECOG评分0-1分"
        result = self.extractor.extract_eligibility(text)
        self.assertIn("ECOG评分0-1分", result["inclusion"])

    def test_exclusion_standard_label(self):
        """匹配 '排除标准：' 标签"""
        text = "排除标准：妊娠期妇女"
        result = self.extractor.extract_eligibility(text)
        self.assertIn("妊娠期妇女", result["exclusion"])

    def test_elimination_standard_label(self):
        """匹配 '剔除标准：' 标签"""
        text = "剔除标准：违背方案者"
        result = self.extractor.extract_eligibility(text)
        self.assertIn("违背方案者", result["exclusion"])

    def test_eligibility_empty_text(self):
        """空文本返回空字符串"""
        result = self.extractor.extract_eligibility("")
        self.assertEqual(result["inclusion"], "")
        self.assertEqual(result["exclusion"], "")

    def test_eligibility_too_short(self):
        """文本过短返回空字符串"""
        result = self.extractor.extract_eligibility("入选标准")
        self.assertEqual(result["inclusion"], "")
        self.assertEqual(result["exclusion"], "")


class TestExtractAll(unittest.TestCase):
    """测试 extract_all 返回完整 dict"""

    def setUp(self):
        self.extractor = ClauseExtractor()

    def test_extract_all_complete(self):
        """提取完整的条款信息"""
        text = """
        样本量：200例
        主要终点：总生存期（OS）
        入选标准：
        1. 年龄18-65岁
        2. 组织学确诊
        排除标准：
        1. 妊娠期女性
        2. 严重肝肾功能不全
        随访观察期：12月
        """
        result = self.extractor.extract_all(text)
        self.assertEqual(result["sample_size"], 200)
        self.assertIn("总生存期", result["primary_endpoint"])
        self.assertIn("年龄18-65岁", result["inclusion_criteria"])
        self.assertIn("妊娠期女性", result["exclusion_criteria"])
        self.assertIn("12", result["followup"])

    def test_extract_all_empty_text(self):
        """空文本返回正确的空结果"""
        result = self.extractor.extract_all("")
        self.assertIsNone(result["sample_size"])
        self.assertEqual(result["primary_endpoint"], "")
        self.assertEqual(result["inclusion_criteria"], "")
        self.assertEqual(result["exclusion_criteria"], "")
        self.assertEqual(result["followup"], "")

    def test_extract_all_partial(self):
        """部分字段缺失时只返回匹配到的字段"""
        text = "主要终点：客观缓解率"
        result = self.extractor.extract_all(text)
        self.assertIsNone(result["sample_size"])
        self.assertIn("客观缓解率", result["primary_endpoint"])

    def test_extract_all_returns_dict(self):
        """返回类型为 dict"""
        result = self.extractor.extract_all("样本量：100例")
        self.assertIsInstance(result, dict)
        self.assertIn("sample_size", result)
        self.assertIn("primary_endpoint", result)
        self.assertIn("inclusion_criteria", result)
        self.assertIn("exclusion_criteria", result)
        self.assertIn("followup", result)


class TestExtractFollowup(unittest.TestCase):
    """测试 extract_followup 提取随访时间"""

    def setUp(self):
        self.extractor = ClauseExtractor()

    def test_followup_weeks(self):
        """匹配 '随访期：12周' 格式"""
        text = "本研究的随访期：12周"
        result = self.extractor.extract_followup(text)
        self.assertIn("12", result)
        self.assertIn("周", result)

    def test_followup_months(self):
        """匹配 '研究随访期：24月' 格式"""
        text = "计划的研究随访期：24月"
        result = self.extractor.extract_followup(text)
        self.assertIn("24", result)
        self.assertIn("月", result)

    def test_followup_years(self):
        """匹配 '研究观察期：2年' 格式"""
        text = "整个研究观察期：2年"
        result = self.extractor.extract_followup(text)
        self.assertIn("2", result)
        self.assertIn("年", result)

    def test_followup_not_found(self):
        """未匹配到随访时间返回空字符串"""
        text = "本研究无固定随访要求"
        result = self.extractor.extract_followup(text)
        self.assertEqual(result, "")

    def test_followup_empty_text(self):
        """空文本返回空字符串"""
        result = self.extractor.extract_followup("")
        self.assertEqual(result, "")


class TestExtractKeywords(unittest.TestCase):
    """测试 extract_keywords 关键词提取"""

    def setUp(self):
        self.extractor = ClauseExtractor()

    def test_keywords_basic(self):
        """基本关键词提取"""
        text = "本研究旨在评估药物对肿瘤患者的治疗效果"
        result = self.extractor.extract_keywords(text)
        self.assertIsInstance(result, dict)
        self.assertIn("肿瘤", result)
        self.assertIn("患者", result)

    def test_keywords_empty_text(self):
        """空文本返回空字典"""
        result = self.extractor.extract_keywords("")
        self.assertEqual(result, {})

    def test_keywords_top_20(self):
        """返回最多20个关键词"""
        text = "药物 患者 治疗 效果 研究 临床 评估 安全性 有效性 生存期 肿瘤 癌症 疗效 疾病 治疗 药物 患者 治疗 效果 研究"
        result = self.extractor.extract_keywords(text)
        self.assertLessEqual(len(result), 20)


if __name__ == "__main__":
    unittest.main()
