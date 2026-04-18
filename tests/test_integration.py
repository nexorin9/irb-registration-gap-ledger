"""
集成测试 - 完整比对流程

测试从文档解析 → 条款提取 → 注册信息获取 → 比对 → Ledger 输出的完整流程。
使用 data/sample_ethics_docs/ 中的示例文件和 mock 的注册信息（不真实请求 API）。
"""

import unittest
import logging
import sys
import os
import json
import tempfile

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from document_parser import DocumentParser
from clause_extractor import ClauseExtractor
from comparison_engine import ComparisonEngine
from ledger_generator import LedgerGenerator

# 关闭 jieba 分词器的 INFO 日志
logging.getLogger('jieba').setLevel(logging.WARNING)


# Mock 注册信息（来自 data/sample_reg_info.json）
MOCK_REG_INFO = {
    "nct_id": "NCT20200001",
    "study_title": "A Randomized, Open-Label, Multi-center Phase III Study of Novel Targeted Drug versus Standard Therapy in Advanced Non-Small Cell Lung Cancer Patients with EGFR Mutation",
    "enrollment": 180,  # 注意：与材料中的 200 例不同，会产生样本量差异
    "study_type": "Interventional",
    "study_design": "Randomized, Open Label, Multi-center, Phase III",
    "primary_outcome": "Overall Survival (OS)",  # 注册的主要终点
    "eligibility_criteria": {
        "inclusion": [
            "Age 18-75 years, both sexes",
            "Histologically or cytologically confirmed advanced NSCLC (Stage IIIB/IV)",
            "EGFR mutation positive",
            "Failed or intolerant to first-line platinum-based chemotherapy",
            "At least one measurable lesion per RECIST 1.1",
            "Life expectancy >= 3 months",
            "ECOG performance status 0-2",
            "Adequate organ function"
        ],
        "exclusion": [
            "Prior EGFR-TKI therapy",
            "Other malignancies",
            "Active brain metastases",
            "Severe cardiovascular disease",
            "Pregnancy or lactation",
            "Known hypersensitivity to study drug components",
            "Active infection requiring IV antibiotics",
            "Psychiatric illness or drug abuse"
        ]
    },
    "gender": "ALL",
    "minimum_age": "18 Years",
    "maximum_age": "75 Years",
    "healthy_volunteers": "No",
    "sampling_method": "Probability Sample",
    "assignment": "Parallel",
    "masking": "None (Open Label)",
    "primary_outcome_notes": "OS defined as time from randomization to death due to any cause",
    "start_date": "2020-04-01",
    "completion_date": "2023-03-31",
    "verification_date": "2020-03-15",
    "last_updated": "2020-03-15",
    "source": "clinicaltrials.gov"
}


class TestCompleteFlow(unittest.TestCase):
    """测试完整比对流程"""

    @classmethod
    def setUpClass(cls):
        """设置测试 fixtures"""
        cls.data_dir = os.path.join(
            os.path.dirname(__file__), '..', 'data', 'sample_ethics_docs'
        )
        cls.protocol_path = os.path.join(cls.data_dir, 'SAMPLE_protocol.docx')
        cls.consent_path = os.path.join(cls.data_dir, 'SAMPLE_informed_consent.docx')

        # 初始化各模块
        cls.parser = DocumentParser()
        cls.extractor = ClauseExtractor()
        cls.engine = ComparisonEngine()
        cls.generator = LedgerGenerator()

    def test_01_protocol_docx_exists(self):
        """测试：示例研究方案文件存在"""
        self.assertTrue(
            os.path.exists(self.protocol_path),
            f"示例研究方案文件不存在: {self.protocol_path}"
        )

    def test_02_consent_docx_exists(self):
        """测试：示例知情同意书文件存在"""
        self.assertTrue(
            os.path.exists(self.consent_path),
            f"示例知情同意书文件不存在: {self.consent_path}"
        )

    def test_03_parse_protocol_docx(self):
        """测试：解析研究方案文档"""
        text = self.parser.parse(self.protocol_path)
        self.assertIsInstance(text, str)
        self.assertGreater(len(text), 100, "研究方案文本过短")

        # 验证包含预期内容
        self.assertIn("样本量", text)

    def test_04_parse_consent_docx(self):
        """测试：解析知情同意书文档"""
        text = self.parser.parse(self.consent_path)
        self.assertIsInstance(text, str)
        self.assertGreater(len(text), 100, "知情同意书文本过短")

    def test_05_extract_clauses_from_protocol(self):
        """测试：从研究方案中提取条款"""
        text = self.parser.parse(self.protocol_path)
        clauses = self.extractor.extract_all(text)

        self.assertIn("sample_size", clauses)
        self.assertIn("primary_endpoint", clauses)
        self.assertIn("inclusion_criteria", clauses)
        self.assertIn("exclusion_criteria", clauses)

        # 样本量应该被提取（材料中声明 200 例）
        self.assertIsNotNone(
            clauses["sample_size"],
            "未能从研究方案中提取样本量"
        )

    def test_06_compare_sample_size_gap(self):
        """测试：样本量差异比对（注册 180 vs 材料 200）"""
        text = self.parser.parse(self.protocol_path)
        doc_clauses = self.extractor.extract_all(text)

        # 构建 doc_info 格式
        doc_info = {
            "sample_size": doc_clauses.get("sample_size"),
            "primary_endpoint": doc_clauses.get("primary_endpoint"),
            "inclusion_criteria": doc_clauses.get("inclusion_criteria"),
            "exclusion_criteria": doc_clauses.get("exclusion_criteria"),
        }

        # 比对样本量
        result = self.engine.compare_sample_size(MOCK_REG_INFO, doc_info)

        # 注册 180，材料 200，差异 10% 以上，应该有差距
        self.assertTrue(result["has_gap"], "样本量差异应该被检测到")
        self.assertIn("180", result["reg_value"])
        self.assertIn("200", result["doc_value"])

    def test_07_compare_primary_endpoint_gap(self):
        """测试：主要终点比对（相似度低于阈值时检测到差距）"""
        # 使用已知会产生差距的测试数据
        gap_reg_info = {
            "nct_id": "NCT20200001",
            "primary_outcome": "Overall Survival (OS)",  # 注册是 OS
        }
        gap_doc_info = {
            "primary_endpoint": "Progression Free Survival (PFS)",  # 材料是 PFS
        }

        result = self.engine.compare_primary_endpoint(gap_reg_info, gap_doc_info)

        # OS vs PFS 应该相似度很低，低于阈值 0.3，检测到差距
        self.assertTrue(
            result["has_gap"],
            "不同主要终点（OS vs PFS）应该被检测到不一致"
        )
        self.assertLess(
            result["similarity"], 0.3,
            "OS 和 PFS 的相似度应该低于阈值"
        )

    def test_08_generate_gap_ledger_format(self):
        """测试：生成差距台账的格式正确性"""
        text = self.parser.parse(self.protocol_path)
        doc_clauses = self.extractor.extract_all(text)

        doc_info = {
            "sample_size": doc_clauses.get("sample_size"),
            "primary_endpoint": doc_clauses.get("primary_endpoint"),
            "inclusion_criteria": doc_clauses.get("inclusion_criteria"),
            "exclusion_criteria": doc_clauses.get("exclusion_criteria"),
        }

        # 生成台账
        ledger = self.engine.generate_gap_ledger(
            MOCK_REG_INFO, doc_info, "NCT20200001"
        )

        self.assertIsInstance(ledger, list)

        # 验证台账格式
        if ledger:
            first_item = ledger[0]
            required_keys = ["seq", "reg_id", "gap_type", "reg_value",
                             "doc_value", "diff_description", "severity"]
            for key in required_keys:
                self.assertIn(
                    key, first_item,
                    f"台账条目缺少必需字段: {key}"
                )

            # 序号应该连续
            for i, item in enumerate(ledger):
                self.assertEqual(
                    item["seq"], i + 1,
                    f"序号不连续: 期望 {i+1}, 实际 {item['seq']}"
                )

    def test_09_ledger_markdown_output(self):
        """测试：Ledger Markdown 格式输出"""
        text = self.parser.parse(self.protocol_path)
        doc_clauses = self.extractor.extract_all(text)

        doc_info = {
            "sample_size": doc_clauses.get("sample_size"),
            "primary_endpoint": doc_clauses.get("primary_endpoint"),
            "inclusion_criteria": doc_clauses.get("inclusion_criteria"),
            "exclusion_criteria": doc_clauses.get("exclusion_criteria"),
        }

        ledger = self.engine.generate_gap_ledger(
            MOCK_REG_INFO, doc_info, "NCT20200001"
        )

        # 生成 Markdown
        markdown = self.generator.to_markdown(ledger)

        self.assertIsInstance(markdown, str)
        self.assertIn("|", markdown)  # Markdown 表格格式
        self.assertIn("注册号", markdown)
        self.assertIn("差距类型", markdown)

    def test_10_ledger_console_output(self):
        """测试：Ledger 控制台格式输出"""
        text = self.parser.parse(self.protocol_path)
        doc_clauses = self.extractor.extract_all(text)

        doc_info = {
            "sample_size": doc_clauses.get("sample_size"),
            "primary_endpoint": doc_clauses.get("primary_endpoint"),
            "inclusion_criteria": doc_clauses.get("inclusion_criteria"),
            "exclusion_criteria": doc_clauses.get("exclusion_criteria"),
        }

        ledger = self.engine.generate_gap_ledger(
            MOCK_REG_INFO, doc_info, "NCT20200001"
        )

        # 生成控制台输出
        console = self.generator.to_console(ledger)

        self.assertIsInstance(console, str)
        self.assertIn("注册号", console)
        self.assertIn("差距类型", console)

    def test_11_ledger_csv_output(self):
        """测试：Ledger CSV 格式输出"""
        text = self.parser.parse(self.protocol_path)
        doc_clauses = self.extractor.extract_all(text)

        doc_info = {
            "sample_size": doc_clauses.get("sample_size"),
            "primary_endpoint": doc_clauses.get("primary_endpoint"),
            "inclusion_criteria": doc_clauses.get("inclusion_criteria"),
            "exclusion_criteria": doc_clauses.get("exclusion_criteria"),
        }

        ledger = self.engine.generate_gap_ledger(
            MOCK_REG_INFO, doc_info, "NCT20200001"
        )

        # 写入临时 CSV 文件
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.csv', delete=False, encoding='utf-8-sig'
        ) as f:
            temp_path = f.name

        try:
            self.generator.to_csv(ledger, temp_path)

            # 验证文件存在
            self.assertTrue(os.path.exists(temp_path))

            # 验证 CSV 内容
            with open(temp_path, 'r', encoding='utf-8-sig') as f:
                content = f.read()
                self.assertIn("seq", content)
                self.assertIn("reg_id", content)
                self.assertIn("gap_type", content)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_12_sort_by_severity(self):
        """测试：按严重程度排序"""
        text = self.parser.parse(self.protocol_path)
        doc_clauses = self.extractor.extract_all(text)

        doc_info = {
            "sample_size": doc_clauses.get("sample_size"),
            "primary_endpoint": doc_clauses.get("primary_endpoint"),
            "inclusion_criteria": doc_clauses.get("inclusion_criteria"),
            "exclusion_criteria": doc_clauses.get("exclusion_criteria"),
        }

        ledger = self.engine.generate_gap_ledger(
            MOCK_REG_INFO, doc_info, "NCT20200001"
        )

        sorted_ledger = self.generator.sort_by_severity(ledger)

        self.assertIsInstance(sorted_ledger, list)

        # 验证排序后顺序：样本量差异 > 主要终点不一致 > 入排标准缺失
        if len(sorted_ledger) >= 2:
            gap_types = [item["gap_type"] for item in sorted_ledger]
            # 样本量差异应该在最前面
            if "样本量差异" in gap_types:
                self.assertEqual(
                    gap_types.index("样本量差异"), 0,
                    "样本量差异应该排在最前面"
                )

    def test_13_summary_stats(self):
        """测试：Ledger 统计摘要"""
        text = self.parser.parse(self.protocol_path)
        doc_clauses = self.extractor.extract_all(text)

        doc_info = {
            "sample_size": doc_clauses.get("sample_size"),
            "primary_endpoint": doc_clauses.get("primary_endpoint"),
            "inclusion_criteria": doc_clauses.get("inclusion_criteria"),
            "exclusion_criteria": doc_clauses.get("exclusion_criteria"),
        }

        ledger = self.engine.generate_gap_ledger(
            MOCK_REG_INFO, doc_info, "NCT20200001"
        )

        stats = self.generator.summary_stats(ledger)

        self.assertIn("total_gaps", stats)
        self.assertIn("by_type", stats)
        self.assertIn("by_severity", stats)
        self.assertIn("has_high_severity", stats)
        self.assertIn("summary_text", stats)

        # 应该有差距记录
        self.assertGreater(
            stats["total_gaps"], 0,
            "统计摘要应该显示有差距记录"
        )

        # 应该有高严重程度差距
        self.assertTrue(
            stats["has_high_severity"],
            "应该存在高严重程度的差距（如样本量差异）"
        )

    def test_14_complete_workflow_integration(self):
        """测试：完整工作流集成（从文件到台账）"""
        # 1. 解析文档
        text = self.parser.parse(self.protocol_path)

        # 2. 提取条款
        doc_clauses = self.extractor.extract_all(text)

        # 3. 构建 doc_info
        doc_info = {
            "sample_size": doc_clauses.get("sample_size"),
            "primary_endpoint": doc_clauses.get("primary_endpoint"),
            "inclusion_criteria": doc_clauses.get("inclusion_criteria"),
            "exclusion_criteria": doc_clauses.get("exclusion_criteria"),
        }

        # 4. 生成台账
        ledger = self.engine.generate_gap_ledger(
            MOCK_REG_INFO, doc_info, "NCT20200001"
        )

        # 5. 排序
        sorted_ledger = self.generator.sort_by_severity(ledger)

        # 6. 生成统计
        stats = self.generator.summary_stats(sorted_ledger)

        # 7. 生成输出
        markdown = self.generator.to_markdown(sorted_ledger)
        console = self.generator.to_console(sorted_ledger)

        # 验证完整流程输出
        self.assertIsNotNone(markdown)
        self.assertIsNotNone(console)
        self.assertGreater(stats["total_gaps"], 0)

    def test_15_empty_document_handling(self):
        """测试：空文档处理"""
        # 测试空文本
        empty_clauses = self.extractor.extract_all("")

        self.assertIsNone(empty_clauses.get("sample_size"))
        self.assertEqual(empty_clauses.get("primary_endpoint"), "")

    def test_16_consent_document_comparison(self):
        """测试：知情同意书文档比对"""
        text = self.parser.parse(self.consent_path)

        # 知情同意书通常不包含完整的试验设计信息
        clauses = self.extractor.extract_all(text)

        # 知情同意书可能有样本量信息（也可能没有）
        # 至少应该能解析而不报错
        self.assertIsInstance(clauses, dict)


class TestEndToEndScenarios(unittest.TestCase):
    """端到端场景测试"""

    def setUp(self):
        self.parser = DocumentParser()
        self.extractor = ClauseExtractor()
        self.engine = ComparisonEngine()
        self.generator = LedgerGenerator()

        self.data_dir = os.path.join(
            os.path.dirname(__file__), '..', 'data', 'sample_ethics_docs'
        )
        self.protocol_path = os.path.join(self.data_dir, 'SAMPLE_protocol.docx')

    def test_scenario_matching_registration(self):
        """场景测试：注册信息和材料信息高度匹配"""
        # 构造一个与材料完全匹配的注册信息
        text = self.parser.parse(self.protocol_path)
        doc_clauses = self.extractor.extract_all(text)

        # 使用材料中的值作为注册值（去除差异）
        matching_reg_info = {
            "nct_id": "NCT00000001",
            "enrollment": doc_clauses.get("sample_size") or 200,
            "primary_outcome": doc_clauses.get("primary_endpoint") or "无进展生存期(PFS)",
            "inclusion_criteria": doc_clauses.get("inclusion_criteria") or "EGFR突变非小细胞肺癌",
            "exclusion_criteria": doc_clauses.get("exclusion_criteria") or "脑转移",
        }

        doc_info = {
            "sample_size": doc_clauses.get("sample_size"),
            "primary_endpoint": doc_clauses.get("primary_endpoint"),
            "inclusion_criteria": doc_clauses.get("inclusion_criteria"),
            "exclusion_criteria": doc_clauses.get("exclusion_criteria"),
        }

        ledger = self.engine.generate_gap_ledger(
            matching_reg_info, doc_info, "NCT00000001"
        )

        # 高度匹配时，差距应该很少或没有
        # （样本量可能仍有微小差异）
        self.assertIsInstance(ledger, list)

    def test_scenario_complete_mismatch(self):
        """场景测试：注册信息和材料信息完全不匹配"""
        # 构造一个完全不匹配的注册信息
        mismatched_reg_info = {
            "nct_id": "NCT99999999",
            "enrollment": 9999,
            "primary_outcome": "完全不同的主要终点 XYZ",
            "inclusion_criteria": "完全不相关的入选标准 ABC",
            "exclusion_criteria": "完全不相关的排除标准 DEF",
        }

        doc_info = {
            "sample_size": 100,
            "primary_endpoint": "原始终点 ABC",
            "inclusion_criteria": "入选标准 123",
            "exclusion_criteria": "排除标准 456",
        }

        ledger = self.engine.generate_gap_ledger(
            mismatched_reg_info, doc_info, "NCT99999999"
        )

        # 应该有多个差距
        self.assertGreater(len(ledger), 0)


if __name__ == '__main__':
    unittest.main()