"""
单元测试 - ctgov_client.py

测试 ClinicalTrials.gov API 客户端：
- NCT 查询正常返回
- 字段映射正确性
- 错误处理（404/429/500/超时）
"""

import unittest
from unittest.mock import patch, MagicMock
import sys
import os

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from ctgov_client import ClinicalTrialsGovClient, FIELD_MAPPING


class TestClinicalTrialsGovClient(unittest.TestCase):
    """ClinicalTrials.gov 客户端单元测试"""

    def setUp(self):
        """每个测试前创建客户端实例"""
        self.client = ClinicalTrialsGovClient()

    def tearDown(self):
        """每个测试后关闭客户端"""
        self.client.close()

    # ----- 正常返回测试 -----

    @patch('ctgov_client.requests.Session.get')
    def test_get_study_by_nct_normal(self, mock_get):
        """测试正常 NCT 查询返回完整字段"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "identificationModule": {
                "nctId": "NCT12345678",
                "orgStudyId": "ABC-001",
                "title": "Test Study for IRB Gap Analysis"
            },
            "designModule": {
                "enrollmentInfo": {"count": 200, "type": "Actual Enrollment"},
                "studyDesign": "Parallel Assignment"
            },
            "eligibilityModule": {
                "criteria": "Inclusion: Age 18-65. Exclusion: Pregnant women."
            },
            "outcomeModule": {
                "primaryOutcomes": [
                    {"measure": "Overall Survival", "timeFrame": "12 months", "description": "OS"}
                ]
            }
        }
        mock_get.return_value = mock_response

        result = self.client.get_study_by_nct("NCT12345678")

        self.assertIsNotNone(result)
        self.assertEqual(result["nct_id"], "NCT12345678")
        self.assertEqual(result["study_title"], "Test Study for IRB Gap Analysis")
        self.assertEqual(result["enrollment"], 200)
        self.assertEqual(result["study_design"], "Parallel Assignment")
        self.assertIn("Overall Survival", result["primary_outcome"])
        self.assertIn("Age 18-65", result["eligibility_criteria"])

    @patch('ctgov_client.requests.Session.get')
    def test_get_study_by_nct_without_prefix(self, mock_get):
        """测试 NCT 号不带 NCT 前缀自动补全"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "identificationModule": {
                "nctId": "NCT00000001",
                "title": "Simple Test"
            },
            "designModule": {
                "enrollmentInfo": {"count": 50}
            },
            "eligibilityModule": {},
            "outcomeModule": {"primaryOutcomes": []}
        }
        mock_get.return_value = mock_response

        result = self.client.get_study_by_nct("00000001")

        self.assertIsNotNone(result)
        self.assertEqual(result["nct_id"], "NCT00000001")
        # 验证请求 URL 包含完整 NCT 号
        call_args = mock_get.call_args
        self.assertIn("NCT00000001", call_args[0][0])

    @patch('ctgov_client.requests.Session.get')
    def test_get_study_by_nct_uppercase(self, mock_get):
        """测试 NCT 号自动转大写"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "identificationModule": {
                "nctId": "NCT00000001",
                "title": "Uppercase Test"
            },
            "designModule": {"enrollmentInfo": {"count": 10}},
            "eligibilityModule": {},
            "outcomeModule": {"primaryOutcomes": []}
        }
        mock_get.return_value = mock_response

        result = self.client.get_study_by_nct("nct00000001")

        self.assertIsNotNone(result)
        self.assertEqual(result["nct_id"], "NCT00000001")

    # ----- 字段映射测试 -----

    @patch('ctgov_client.requests.Session.get')
    def test_field_mapping_complete(self, mock_get):
        """测试所有字段正确映射"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "identificationModule": {
                "nctId": "NCT99999999",
                "orgStudyId": "ORG-999",
                "title": "Full Mapping Test"
            },
            "designModule": {
                "enrollmentInfo": {"count": 300, "type": "Estimated"},
                "studyDesign": "Single Group Assignment"
            },
            "eligibilityModule": {
                "criteria": "Healthy volunteers, age >= 18"
            },
            "outcomeModule": {
                "primaryOutcomes": [
                    {"measure": "PFS", "timeFrame": "6 months", "description": "Progression Free Survival"}
                ]
            }
        }
        mock_get.return_value = mock_response

        result = self.client.get_study_by_nct("NCT99999999")

        # 验证所有标准字段存在
        expected_fields = [
            "nct_id", "org_study_id", "study_title", "enrollment",
            "enrollment_type", "study_design", "eligibility_criteria", "primary_outcome"
        ]
        for field in expected_fields:
            self.assertIn(field, result, f"字段 {field} 应该存在")

        # 验证具体值
        self.assertEqual(result["nct_id"], "NCT99999999")
        self.assertEqual(result["org_study_id"], "ORG-999")
        self.assertEqual(result["study_title"], "Full Mapping Test")
        self.assertEqual(result["enrollment"], 300)
        self.assertEqual(result["enrollment_type"], "Estimated")
        self.assertEqual(result["study_design"], "Single Group Assignment")
        self.assertIn("Healthy volunteers", result["eligibility_criteria"])
        self.assertIn("PFS", result["primary_outcome"])

    @patch('ctgov_client.requests.Session.get')
    def test_field_mapping_missing_fields(self, mock_get):
        """测试响应缺少某些字段时不影响解析"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "identificationModule": {
                "nctId": "NCT11111111",
                "title": "Partial Response"
            }
            # 缺少 designModule, eligibilityModule, outcomeModule
        }
        mock_get.return_value = mock_response

        result = self.client.get_study_by_nct("NCT11111111")

        self.assertIsNotNone(result)
        self.assertEqual(result["nct_id"], "NCT11111111")
        self.assertEqual(result["study_title"], "Partial Response")
        self.assertIsNone(result.get("enrollment"))
        self.assertEqual(result.get("eligibility_criteria", ""), "")

    # ----- 错误处理测试 -----

    @patch('ctgov_client.requests.Session.get')
    def test_get_study_by_nct_404(self, mock_get):
        """测试 404 无记录返回 None"""
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_get.return_value = mock_response

        result = self.client.get_study_by_nct("NCT00000000")

        self.assertIsNone(result)

    @patch('ctgov_client.requests.Session.get')
    def test_get_study_by_nct_429_rate_limit(self, mock_get):
        """测试 429 限流返回 None"""
        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_response.headers = {"Retry-After": "60"}
        mock_get.return_value = mock_response

        result = self.client.get_study_by_nct("NCT12345678")

        self.assertIsNone(result)

    @patch('ctgov_client.requests.Session.get')
    def test_get_study_by_nct_500_server_error(self, mock_get):
        """测试 500 服务器错误返回 None"""
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_get.return_value = mock_response

        result = self.client.get_study_by_nct("NCT12345678")

        self.assertIsNone(result)

    @patch('ctgov_client.requests.Session.get')
    def test_get_study_by_nct_503(self, mock_get):
        """测试 503 服务不可用返回 None"""
        mock_response = MagicMock()
        mock_response.status_code = 503
        mock_get.return_value = mock_response

        result = self.client.get_study_by_nct("NCT12345678")

        self.assertIsNone(result)

    @patch('ctgov_client.requests.Session.get')
    def test_get_study_by_nct_timeout(self, mock_get):
        """测试请求超时返回 None"""
        import requests
        mock_get.side_effect = requests.exceptions.Timeout("Connection timeout")

        result = self.client.get_study_by_nct("NCT12345678")

        self.assertIsNone(result)

    @patch('ctgov_client.requests.Session.get')
    def test_get_study_by_nct_connection_error(self, mock_get):
        """测试连接错误返回 None"""
        import requests
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection refused")

        result = self.client.get_study_by_nct("NCT12345678")

        self.assertIsNone(result)

    @patch('ctgov_client.requests.Session.get')
    def test_get_study_by_nct_invalid_json(self, mock_get):
        """测试响应 JSON 解析失败返回 None"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("Invalid JSON")
        mock_response.text = "Not valid JSON"
        mock_get.return_value = mock_response

        result = self.client.get_study_by_nct("NCT12345678")

        self.assertIsNone(result)

    # ----- 辅助方法测试 -----

    def test_get_nested_value_existing_path(self):
        """测试 _get_nested_value 正确路径"""
        data = {"a": {"b": {"c": "value"}}}
        result = self.client._get_nested_value(data, "a.b.c")
        self.assertEqual(result, "value")

    def test_get_nested_value_missing_path(self):
        """测试 _get_nested_value 缺失路径返回 None"""
        data = {"a": {"b": {}}}
        result = self.client._get_nested_value(data, "a.b.c")
        self.assertIsNone(result)

    def test_get_nested_value_empty_data(self):
        """测试 _get_nested_value 空数据返回 None"""
        result = self.client._get_nested_value({}, "a.b.c")
        self.assertIsNone(result)

    def test_map_fields_primary_outcomes(self):
        """测试 _map_fields 处理主要终点列表"""
        raw_data = {
            "identificationModule": {
                "nctId": "NCT00000001",
                "title": "Test"
            },
            "designModule": {
                "enrollmentInfo": {"count": 100}
            },
            "eligibilityModule": {},
            "outcomeModule": {
                "primaryOutcomes": [
                    {"measure": "OS", "timeFrame": "12 months", "description": "Overall Survival"},
                    {"measure": "PFS", "timeFrame": "6 months", "description": "Progression Free Survival"}
                ]
            }
        }
        result = self.client._map_fields(raw_data)
        self.assertIn("OS", result["primary_outcome"])
        self.assertIn("PFS", result["primary_outcome"])
        self.assertIn("12 months", result["primary_outcome"])
        self.assertIn("6 months", result["primary_outcome"])

    def test_map_fields_empty_primary_outcomes(self):
        """测试 _map_fields 空主要终点列表"""
        raw_data = {
            "identificationModule": {"nctId": "NCT00000001", "title": "Test"},
            "designModule": {"enrollmentInfo": {"count": 50}},
            "eligibilityModule": {},
            "outcomeModule": {"primaryOutcomes": []}
        }
        result = self.client._map_fields(raw_data)
        self.assertEqual(result["primary_outcome"], "")

    # ----- 便捷函数测试 -----

    def test_get_client_function(self):
        """测试 get_client() 便捷函数"""
        from ctgov_client import get_client
        client = get_client()
        self.assertIsInstance(client, ClinicalTrialsGovClient)
        client.close()


if __name__ == "__main__":
    unittest.main()
