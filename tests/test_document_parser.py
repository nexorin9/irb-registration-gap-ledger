"""
单元测试 - document_parser.py

测试文档解析模块：docx/pdf 解析、文件类型自动判断、错误处理
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

# 确保 src 模块可导入
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from document_parser import (
    DocumentParser,
    DocumentParserError,
    FileNotFoundError,
    UnsupportedFormatError,
    ParseError,
)


class TestDocumentParserInit(unittest.TestCase):
    """测试 DocumentParser 初始化"""

    def test_init_creates_parser(self):
        """测试解析器可以正常初始化"""
        parser = DocumentParser()
        self.assertIsInstance(parser, DocumentParser)

    def test_supported_formats(self):
        """测试支持的文件格式"""
        parser = DocumentParser()
        formats = parser.get_supported_formats()
        self.assertIn(".docx", formats)
        self.assertIn(".pdf", formats)


class TestValidateFile(unittest.TestCase):
    """测试文件验证逻辑"""

    def setUp(self):
        self.parser = DocumentParser()

    def test_file_not_found_raises(self):
        """测试文件不存在时抛出 FileNotFoundError"""
        with self.assertRaises(FileNotFoundError) as ctx:
            self.parser._validate_file("/nonexistent/file.docx")
        self.assertIn("文件不存在", str(ctx.exception))

    def test_not_a_file_raises(self):
        """测试路径是目录而非文件时抛出 FileNotFoundError"""
        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaises(FileNotFoundError) as ctx:
                self.parser._validate_file(tmpdir)
            self.assertIn("不是文件", str(ctx.exception))

    def test_unsupported_format_raises(self):
        """测试不支持的格式抛出 UnsupportedFormatError"""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"test content")
            f.flush()
            temp_path = f.name

        try:
            with self.assertRaises(UnsupportedFormatError) as ctx:
                self.parser._validate_file(temp_path)
            self.assertIn("不支持的文件格式", str(ctx.exception))
        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass

    def test_valid_docx_returns_path(self):
        """测试有效的 docx 文件返回 Path 对象"""
        # 直接使用已存在的示例文件
        sample_file = Path(__file__).parent.parent / "data" / "sample_ethics_docs" / "SAMPLE_protocol.docx"
        if sample_file.exists():
            result = self.parser._validate_file(str(sample_file))
            self.assertIsInstance(result, Path)
        else:
            # 如果示例文件不存在，跳过此测试
            self.skipTest("Sample docx file not found")

    def test_valid_pdf_returns_path(self):
        """测试有效的 pdf 文件返回 Path 对象"""
        # 使用临时文件测试验证逻辑（_validate_file 不需要真的解析 PDF）
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.flush()
            temp_path = f.name

        try:
            # 验证文件存在且格式正确即可，不需要 mock
            result = self.parser._validate_file(temp_path)
            self.assertIsInstance(result, Path)
        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass


class TestParseDocx(unittest.TestCase):
    """测试 parse_docx 方法"""

    def setUp(self):
        self.parser = DocumentParser()

    def test_parse_docx_extracts_paragraphs(self):
        """测试 parse_docx 正确提取段落文本"""
        sample_file = Path(__file__).parent.parent / "data" / "sample_ethics_docs" / "SAMPLE_protocol.docx"
        if not sample_file.exists():
            self.skipTest("Sample docx file not found")

        result = self.parser.parse_docx(str(sample_file))

        # 验证提取了文本
        self.assertIsInstance(result, str)
        self.assertGreater(len(result), 0)

    def test_parse_docx_extracts_tables(self):
        """测试 parse_docx 提取表格内容（如果有表格）"""
        sample_file = Path(__file__).parent.parent / "data" / "sample_ethics_docs" / "SAMPLE_protocol.docx"
        if not sample_file.exists():
            self.skipTest("Sample docx file not found")

        result = self.parser.parse_docx(str(sample_file))

        # 表格内容应该用 | 分隔
        self.assertIsInstance(result, str)

    def test_parse_docx_skips_empty_paragraphs(self):
        """测试 parse_docx 跳过空段落"""
        sample_file = Path(__file__).parent.parent / "data" / "sample_ethics_docs" / "SAMPLE_protocol.docx"
        if not sample_file.exists():
            self.skipTest("Sample docx file not found")

        result = self.parser.parse_docx(str(sample_file))

        # 不应该有连续的空行
        self.assertNotIn("\n\n\n", result)

    def test_parse_docx_wrong_extension_raises(self):
        """测试对 pdf 文件调用 parse_docx 抛出 UnsupportedFormatError"""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(b"fake pdf content")
            f.flush()
            temp_path = f.name

        try:
            with self.assertRaises(UnsupportedFormatError) as ctx:
                self.parser.parse_docx(temp_path)
            self.assertIn("不是 .docx 文件", str(ctx.exception))
        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass

    def test_parse_docx_file_not_found(self):
        """测试文件不存在时抛出 FileNotFoundError"""
        with self.assertRaises(FileNotFoundError):
            self.parser.parse_docx("/nonexistent/doc.docx")

    def test_parse_docx_parse_error(self):
        """测试解析失败时抛出 ParseError"""
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
            f.flush()
            temp_path = f.name

        try:
            # mock python-docx 的 Document 类让它抛出异常
            with patch("docx.Document", side_effect=Exception("损坏的文件")):
                with self.assertRaises(ParseError) as ctx:
                    self.parser.parse_docx(temp_path)
                self.assertIn("docx 解析失败", str(ctx.exception))
        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass


class TestParsePdf(unittest.TestCase):
    """测试 parse_pdf 方法"""

    def setUp(self):
        self.parser = DocumentParser()

    def test_parse_pdf_extracts_text(self):
        """测试 parse_pdf 正确提取文本"""
        # 创建一个最小的有效 PDF 文件
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False, mode='wb') as f:
            # 写入最小 PDF 文件头
            f.write(b"%PDF-1.4\n")
            f.flush()
            temp_path = f.name

        try:
            # mock PyPDF2 的 PdfReader
            with patch("PyPDF2.PdfReader") as mock_reader_class:
                mock_reader = MagicMock()
                mock_reader_class.return_value = mock_reader
                mock_reader.is_encrypted = False

                mock_page1 = MagicMock()
                mock_page1.extract_text.return_value = "第一页内容\n第二行"
                mock_page2 = MagicMock()
                mock_page2.extract_text.return_value = "第二页内容"

                mock_reader.pages = [mock_page1, mock_page2]

                result = self.parser.parse_pdf(temp_path)

                self.assertIn("第一页内容", result)
                self.assertIn("第二页内容", result)
                self.assertIn("第二行", result)

        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass

    def test_parse_pdf_handles_empty_pages(self):
        """测试 parse_pdf 处理空页面"""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False, mode='wb') as f:
            f.write(b"%PDF-1.4\n")
            f.flush()
            temp_path = f.name

        try:
            with patch("PyPDF2.PdfReader") as mock_reader_class:
                mock_reader = MagicMock()
                mock_reader_class.return_value = mock_reader
                mock_reader.is_encrypted = False

                mock_page1 = MagicMock()
                mock_page1.extract_text.return_value = ""
                mock_page2 = MagicMock()
                mock_page2.extract_text.return_value = None

                mock_reader.pages = [mock_page1, mock_page2]

                result = self.parser.parse_pdf(temp_path)

                # 空页面应被过滤，不产生空行
                self.assertEqual(result, "")

        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass

    def test_parse_pdf_encrypted_raises(self):
        """测试加密 PDF 抛出 ParseError"""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False, mode='wb') as f:
            f.write(b"%PDF-1.4\n")
            f.flush()
            temp_path = f.name

        try:
            with patch("PyPDF2.PdfReader") as mock_reader_class:
                mock_reader = MagicMock()
                mock_reader_class.return_value = mock_reader
                mock_reader.is_encrypted = True
                mock_reader.decrypt.side_effect = Exception("密码错误")

                with self.assertRaises(ParseError) as ctx:
                    self.parser.parse_pdf(temp_path)
                self.assertIn("PDF 文件加密", str(ctx.exception))
        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass

    def test_parse_pdf_wrong_extension_raises(self):
        """测试对 docx 文件调用 parse_pdf 抛出 UnsupportedFormatError"""
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
            f.write(b"fake docx content")
            f.flush()
            temp_path = f.name

        try:
            with self.assertRaises(UnsupportedFormatError) as ctx:
                self.parser.parse_pdf(temp_path)
            self.assertIn("不是 .pdf 文件", str(ctx.exception))
        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass

    def test_parse_pdf_file_not_found(self):
        """测试文件不存在时抛出 FileNotFoundError"""
        with self.assertRaises(FileNotFoundError):
            self.parser.parse_pdf("/nonexistent/doc.pdf")

    def test_parse_pdf_parse_error(self):
        """测试解析失败时抛出 ParseError"""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False, mode='wb') as f:
            f.write(b"%PDF-1.4\n")
            f.flush()
            temp_path = f.name

        try:
            with patch("PyPDF2.PdfReader", side_effect=Exception("损坏的文件")):
                with self.assertRaises(ParseError) as ctx:
                    self.parser.parse_pdf(temp_path)
                self.assertIn("pdf 解析失败", str(ctx.exception))
        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass


class TestParseAutoDetect(unittest.TestCase):
    """测试 parse 方法自动判断文件类型"""

    def setUp(self):
        self.parser = DocumentParser()

    def test_parse_auto_detects_docx(self):
        """测试 parse 自动识别 docx 并调用 parse_docx"""
        sample_file = Path(__file__).parent.parent / "data" / "sample_ethics_docs" / "SAMPLE_protocol.docx"
        if not sample_file.exists():
            self.skipTest("Sample docx file not found")

        with patch.object(self.parser, "parse_docx", return_value="docx result") as mock_parse:
            result = self.parser.parse(str(sample_file))
            mock_parse.assert_called_once_with(str(sample_file))
            self.assertEqual(result, "docx result")

    def test_parse_auto_detects_pdf(self):
        """测试 parse 自动识别 pdf 并调用 parse_pdf"""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False, mode='wb') as f:
            f.write(b"%PDF-1.4\n")
            f.flush()
            temp_path = f.name

        try:
            with patch.object(self.parser, "parse_pdf", return_value="pdf result") as mock_parse:
                result = self.parser.parse(temp_path)
                mock_parse.assert_called_once_with(temp_path)
                self.assertEqual(result, "pdf result")
        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass

    def test_parse_unsupported_format_raises(self):
        """测试 parse 对不支持的格式抛出 UnsupportedFormatError"""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"text content")
            f.flush()
            temp_path = f.name

        try:
            with self.assertRaises(UnsupportedFormatError) as ctx:
                self.parser.parse(temp_path)
            self.assertIn("不支持的文件格式", str(ctx.exception))
        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass

    def test_parse_case_insensitive(self):
        """测试 parse 文件扩展名大小写不敏感"""
        with tempfile.NamedTemporaryFile(suffix=".DOCX", delete=False) as f:
            f.flush()
            temp_path = f.name

        try:
            with patch.object(self.parser, "parse_docx", return_value="result") as mock_parse:
                result = self.parser.parse(temp_path)
                mock_parse.assert_called_once()
        finally:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except PermissionError:
                pass


class TestExceptions(unittest.TestCase):
    """测试异常类继承关系"""

    def test_file_not_found_error_inherits(self):
        """测试 FileNotFoundError 继承自 DocumentParserError"""
        self.assertTrue(issubclass(FileNotFoundError, DocumentParserError))

    def test_unsupported_format_error_inherits(self):
        """测试 UnsupportedFormatError 继承自 DocumentParserError"""
        self.assertTrue(issubclass(UnsupportedFormatError, DocumentParserError))

    def test_parse_error_inherits(self):
        """测试 ParseError 继承自 DocumentParserError"""
        self.assertTrue(issubclass(ParseError, DocumentParserError))

    def test_document_parser_error_can_be_caught(self):
        """测试 DocumentParserError 可捕获所有子类异常"""
        parser = DocumentParser()

        # FileNotFoundError
        try:
            parser._validate_file("/nonexistent/file.docx")
        except DocumentParserError:
            pass
        else:
            self.fail("FileNotFoundError should be caught by DocumentParserError")


if __name__ == "__main__":
    unittest.main()
