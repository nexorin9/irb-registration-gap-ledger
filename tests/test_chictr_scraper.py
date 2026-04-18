"""
单元测试 - chictr_scraper.py

测试 ChiCTR 网页爬虫：
- 正常 HTML 解析返回正确字段
- 注册号不存在返回 None
- 页面格式变化异常处理
- 请求间隔（time.sleep 检查）
"""

import unittest
from unittest.mock import patch, MagicMock, call
import sys
import os
import time

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from chictr_scraper import ChictrScraper, get_scraper


class TestChictrScraper(unittest.TestCase):
    """ChiCTR 爬虫客户端单元测试"""

    def setUp(self):
        """每个测试前创建爬虫实例"""
        self.scraper = ChictrScraper(timeout=10, min_interval=1, max_interval=2)

    def tearDown(self):
        """每个测试后关闭爬虫"""
        self.scraper.close()

    # ----- 正常解析测试 -----

    @patch('chictr_scraper.ChictrScraper._wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.post')
    def test_get_study_by_reg_id_normal(self, mock_post, mock_wait):
        """测试正常注册号查询返回完整字段"""
        # 模拟搜索页面响应（找到注册号）
        mock_search_response = MagicMock()
        mock_search_response.status_code = 200
        mock_search_response.text = '''
        <html>
        <body>
        <table id="gridview">
            <tr>
                <td><a href="showproj.aspx?proj=12345">ChiCTR2000029487</a></td>
            </tr>
        </table>
        </body>
        </html>
        '''
        mock_search_response.raise_for_status = MagicMock()

        # 模拟详情页面响应
        mock_detail_response = MagicMock()
        mock_detail_response.status_code = 200
        mock_detail_response.text = '''
        <html>
        <body>
        <table>
            <tr><th>注册号</th><td>ChiCTR2000029487</td></tr>
            <tr><th>试验名称</th><td>某创新药物临床试验</td></tr>
            <tr><th>申请人</th><td>张三</td></tr>
            <tr><th>伦理委员会</th><td>某医院伦理委员会</td></tr>
            <tr><th>伦理审查日期</th><td>2020-01-15</td></tr>
            <tr><th>主要终点</th><td>总生存期(OS)</td></tr>
            <tr><th>样本量</th><td>200</td></tr>
            <tr><th>研究设计</th><td>随机对照试验</td></tr>
            <tr><th>入选标准</th><td>年龄18-65岁</td></tr>
            <tr><th>排除标准</th><td>妊娠或哺乳期妇女</td></tr>
        </table>
        </body>
        </html>
        '''
        mock_detail_response.raise_for_status = MagicMock()

        mock_post.return_value = mock_search_response

        # Mock the session.get call for detail page
        with patch.object(self.scraper.session, 'get') as mock_get:
            mock_get.return_value = mock_detail_response

            result = self.scraper.get_study_by_reg_id("ChiCTR2000029487")

        self.assertIsNotNone(result)
        self.assertEqual(result["reg_id"], "ChiCTR2000029487")
        self.assertEqual(result["trial_name"], "某创新药物临床试验")
        self.assertEqual(result["applicant"], "张三")
        self.assertEqual(result["ethics_committee"], "某医院伦理委员会")
        self.assertEqual(result["ethics_date"], "2020-01-15")
        self.assertEqual(result["primary_outcome"], "总生存期(OS)")
        self.assertEqual(result["sample_size"], 200)
        self.assertEqual(result["study_design"], "随机对照试验")
        self.assertEqual(result["inclusion_criteria"], "年龄18-65岁")
        self.assertEqual(result["exclusion_criteria"], "妊娠或哺乳期妇女")
        self.assertEqual(result["source"], "chictr")

    @patch('chictr_scraper.ChictrScraper._wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.post')
    def test_get_study_by_reg_id_alternative_labels(self, mock_post, mock_wait):
        """测试使用备选标签名提取字段"""
        mock_search_response = MagicMock()
        mock_search_response.status_code = 200
        mock_search_response.text = '''
        <html>
        <table id="gridview">
            <tr><td><a href="showproj.aspx?proj=99999">ChiCTR2021000123</a></td></tr>
        </table>
        </html>
        '''
        mock_search_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_search_response

        mock_detail_response = MagicMock()
        mock_detail_response.status_code = 200
        mock_detail_response.text = '''
        <html>
        <body>
        <table>
            <tr><th>ChiCTR号</th><td>ChiCTR2021000123</td></tr>
            <tr><th>研究课题名</th><td>替代标签测试研究</td></tr>
            <tr><th>批准本研究的伦理委员会名称</th><td>某大学伦理委员会</td></tr>
            <tr><th>伦理批准日期</th><td>2021-03-20</td></tr>
            <tr><th>主要疗效指标</th><td>PFS无进展生存期</td></tr>
            <tr><th>目标样本大小</th><td>150</td></tr>
            <tr><th>试验类型</th><td>单臂试验</td></tr>
            <tr><th>纳入标准</th><td>组织学确诊</td></tr>
            <tr><th>排除标准</th><td>既往使用过本研究药物</td></tr>
        </table>
        </body>
        </html>
        '''
        mock_detail_response.raise_for_status = MagicMock()

        with patch.object(self.scraper.session, 'get') as mock_get:
            mock_get.return_value = mock_detail_response
            result = self.scraper.get_study_by_reg_id("ChiCTR2021000123")

        self.assertIsNotNone(result)
        self.assertEqual(result["reg_id"], "ChiCTR2021000123")
        self.assertEqual(result["trial_name"], "替代标签测试研究")
        self.assertEqual(result["ethics_committee"], "某大学伦理委员会")
        self.assertEqual(result["ethics_date"], "2021-03-20")
        self.assertEqual(result["primary_outcome"], "PFS无进展生存期")
        self.assertEqual(result["sample_size"], 150)
        self.assertEqual(result["study_design"], "单臂试验")
        self.assertEqual(result["inclusion_criteria"], "组织学确诊")

    # ----- 注册号不存在测试 -----

    @patch('chictr_scraper.ChictrScraper._wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.post')
    def test_get_study_by_reg_id_not_found(self, mock_post, mock_wait):
        """测试注册号不存在返回 None"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '''
        <html>
        <body>
        <table id="gridview">
            <tr><td>未找到匹配结果</td></tr>
        </table>
        </body>
        </html>
        '''
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        result = self.scraper.get_study_by_reg_id("ChiCTR9999999999")

        self.assertIsNone(result)

    @patch('chictr_scraper.ChictrScraper._wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.post')
    def test_get_study_by_reg_id_empty_response(self, mock_post, mock_wait):
        """测试搜索返回空页面返回 None"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '<html><body></body></html>'
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        result = self.scraper.get_study_by_reg_id("ChiCTR0000000000")

        self.assertIsNone(result)

    # ----- 异常处理测试 -----

    @patch('chictr_scraper.ChictrScraper._wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.post')
    def test_get_study_by_reg_id_request_exception(self, mock_post, mock_wait):
        """测试搜索请求异常返回 None"""
        import requests
        mock_post.side_effect = requests.exceptions.RequestException("Network error")

        result = self.scraper.get_study_by_reg_id("ChiCTR2000029487")

        self.assertIsNone(result)

    @patch('chictr_scraper.ChictrScraper._wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.post')
    def test_get_study_by_reg_id_timeout(self, mock_post, mock_wait):
        """测试搜索请求超时返回 None"""
        import requests
        mock_post.side_effect = requests.exceptions.Timeout("Connection timeout")

        result = self.scraper.get_study_by_reg_id("ChiCTR2000029487")

        self.assertIsNone(result)

    @patch('chictr_scraper.ChictrScraper._wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.post')
    def test_get_study_by_reg_id_detail_page_404(self, mock_post, mock_wait):
        """测试详情页 404 返回 None"""
        # 搜索成功
        mock_search_response = MagicMock()
        mock_search_response.status_code = 200
        mock_search_response.text = '''
        <html>
        <table id="gridview">
            <tr><td><a href="showproj.aspx?proj=12345">ChiCTR2000029487</a></td></tr>
        </table>
        </html>
        '''
        mock_search_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_search_response

        # 详情页 404
        mock_detail_response = MagicMock()
        mock_detail_response.status_code = 404
        mock_detail_response.raise_for_status = MagicMock()

        with patch.object(self.scraper.session, 'get') as mock_get:
            mock_get.return_value = mock_detail_response
            result = self.scraper.get_study_by_reg_id("ChiCTR2000029487")

        self.assertIsNone(result)

    @patch('chictr_scraper.ChictrScraper._wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.post')
    def test_get_study_by_reg_id_server_error(self, mock_post, mock_wait):
        """测试详情页服务器错误返回 None"""
        mock_search_response = MagicMock()
        mock_search_response.status_code = 200
        mock_search_response.text = '''
        <html>
        <table id="gridview">
            <tr><td><a href="showproj.aspx?proj=12345">ChiCTR2000029487</a></td></tr>
        </table>
        </html>
        '''
        mock_search_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_search_response

        mock_detail_response = MagicMock()
        mock_detail_response.status_code = 500
        mock_detail_response.raise_for_status = MagicMock()

        with patch.object(self.scraper.session, 'get') as mock_get:
            mock_get.return_value = mock_detail_response
            result = self.scraper.get_study_by_reg_id("ChiCTR2000029487")

        self.assertIsNone(result)

    # ----- 空值和边界测试 -----

    def test_get_study_by_reg_id_empty_string(self):
        """测试空注册号返回 None"""
        result = self.scraper.get_study_by_reg_id("")
        self.assertIsNone(result)

    def test_get_study_by_reg_id_whitespace_only(self):
        """测试仅空白字符的注册号返回 None"""
        result = self.scraper.get_study_by_reg_id("   ")
        self.assertIsNone(result)

    @patch('chictr_scraper.ChictrScraper._wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.post')
    def test_get_study_by_reg_id_reg_id_stripped(self, mock_post, mock_wait):
        """测试注册号自动去除前后空白"""
        mock_search_response = MagicMock()
        mock_search_response.status_code = 200
        mock_search_response.text = '''
        <html>
        <table id="gridview">
            <tr><td><a href="showproj.aspx?proj=12345">ChiCTR2000029487</a></td></tr>
        </table>
        </html>
        '''
        mock_search_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_search_response

        mock_detail_response = MagicMock()
        mock_detail_response.status_code = 200
        mock_detail_response.text = '''
        <html><body><table>
            <tr><th>注册号</th><td>ChiCTR2000029487</td></tr>
            <tr><th>试验名称</th><td>测试研究</td></tr>
        </table></body></html>
        '''
        mock_detail_response.raise_for_status = MagicMock()

        with patch.object(self.scraper.session, 'get') as mock_get:
            mock_get.return_value = mock_detail_response
            result = self.scraper.get_study_by_reg_id("  ChiCTR2000029487  ")

        self.assertIsNotNone(result)
        self.assertEqual(result["reg_id"], "ChiCTR2000029487")

    # ----- 请求间隔测试 -----

    @patch('chictr_scraper.time.sleep')
    @patch('chictr_scraper.time.time')
    @patch('chictr_scraper.random.uniform')
    def test_rate_limit_wait_called(self, mock_uniform, mock_time, mock_sleep):
        """测试请求间隔不足时需要等待"""
        # 模拟时间流逝：上次请求是2秒前，interval=5秒，需要等待3秒
        mock_time.return_value = 1007.0
        self.scraper._last_request_time = 1005.0  # 2秒前
        mock_uniform.return_value = 5.0  # 随机间隔5秒

        self.scraper._wait_for_rate_limit()

        # 验证 sleep 被调用，等待时间 = 5.0 - 2.0 = 3.0
        mock_sleep.assert_called_once_with(3.0)

    @patch('chictr_scraper.time.sleep')
    @patch('chictr_scraper.time.time')
    @patch('chictr_scraper.random.uniform')
    def test_rate_limit_no_wait_when_recent(self, mock_uniform, mock_time, mock_sleep):
        """测试最近请求过则不等待"""
        # 上次请求是10秒前，interval=5秒，elapsed > interval，不需要等待
        mock_time.return_value = 1015.0
        self.scraper._last_request_time = 1005.0  # 10秒前
        mock_uniform.return_value = 5.0

        self.scraper._wait_for_rate_limit()

        # 不应该 sleep，因为 elapsed (10) > interval (5)
        mock_sleep.assert_not_called()

    # ----- _get_with_retry 测试 -----

    @patch.object(ChictrScraper, '_wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.get')
    def test_get_with_retry_success(self, mock_get, mock_wait):
        """测试重试成功后返回响应"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response

        result = self.scraper._get_with_retry("http://example.com/detail")

        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 200)

    @patch.object(ChictrScraper, '_wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.get')
    def test_get_with_retry_timeout_then_success(self, mock_get, mock_wait):
        """测试超时后重试最终成功"""
        import requests

        # 第一次超时，第二次成功
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_get.side_effect = [
            requests.exceptions.Timeout("timeout"),
            mock_response
        ]

        result = self.scraper._get_with_retry("http://example.com/detail")

        self.assertIsNotNone(result)
        self.assertEqual(mock_get.call_count, 2)

    @patch.object(ChictrScraper, '_wait_for_rate_limit')
    @patch('chictr_scraper.requests.Session.get')
    def test_get_with_retry_all_failures(self, mock_get, mock_wait):
        """测试所有重试都失败返回 None"""
        import requests
        mock_get.side_effect = requests.exceptions.RequestException("All failed")

        result = self.scraper._get_with_retry("http://example.com/detail")

        self.assertIsNone(result)
        self.assertEqual(mock_get.call_count, self.scraper.max_retries)

    # ----- 便捷函数测试 -----

    def test_get_scraper_function(self):
        """测试 get_scraper() 便捷函数"""
        scraper = get_scraper()
        self.assertIsInstance(scraper, ChictrScraper)
        scraper.close()


if __name__ == "__main__":
    unittest.main()
