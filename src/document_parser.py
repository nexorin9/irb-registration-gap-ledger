"""
Document Parser - 伦理审查材料解析模块

支持解析 Word (.docx) 和 PDF 文件，从知情同意书和研究方案中提取纯文本。
使用 python-docx 解析 .docx，使用 PyPDF2 解析 .pdf。
"""

import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class DocumentParserError(Exception):
    """文档解析错误基类"""
    pass


class FileNotFoundError(DocumentParserError):
    """文件不存在错误"""
    pass


class UnsupportedFormatError(DocumentParserError):
    """不支持的文件格式错误"""
    pass


class ParseError(DocumentParserError):
    """解析失败错误"""
    pass


class DocumentParser:
    """伦理审查材料文档解析器"""

    # 支持的文件扩展名
    SUPPORTED_DOCX_EXTENSIONS = {".docx"}
    SUPPORTED_PDF_EXTENSIONS = {".pdf"}
    ALL_SUPPORTED_EXTENSIONS = SUPPORTED_DOCX_EXTENSIONS | SUPPORTED_PDF_EXTENSIONS

    def __init__(self):
        """初始化解析器"""
        pass

    def _validate_file(self, file_path: str) -> Path:
        """
        验证文件是否存在且为支持的格式

        Args:
            file_path: 文件路径

        Returns:
            Path 对象

        Raises:
            FileNotFoundError: 文件不存在
            UnsupportedFormatError: 不支持的文件格式
        """
        path = Path(file_path)

        if not path.exists():
            logger.error(f"[document_parser] 文件不存在: {file_path}")
            raise FileNotFoundError(f"文件不存在: {file_path}")

        if not path.is_file():
            logger.error(f"[document_parser] 路径不是文件: {file_path}")
            raise FileNotFoundError(f"路径不是文件: {file_path}")

        suffix = path.suffix.lower()
        if suffix not in self.ALL_SUPPORTED_EXTENSIONS:
            logger.error(f"[document_parser] 不支持的文件格式: {suffix}")
            raise UnsupportedFormatError(f"不支持的文件格式: {suffix}")

        return path

    def parse_docx(self, file_path: str) -> str:
        """
        解析 Word (.docx) 文件，提取纯文本

        Args:
            file_path: .docx 文件路径

        Returns:
            提取的纯文本内容

        Raises:
            FileNotFoundError: 文件不存在
            UnsupportedFormatError: 不是 .docx 文件
            ParseError: 解析失败
        """
        path = self._validate_file(file_path)

        if path.suffix.lower() not in self.SUPPORTED_DOCX_EXTENSIONS:
            raise UnsupportedFormatError(f"不是 .docx 文件: {file_path}")

        logger.debug(f"[document_parser] 开始解析 docx: {file_path}")

        try:
            from docx import Document

            doc = Document(str(path))
            paragraphs = []

            for para in doc.paragraphs:
                text = para.text.strip()
                if text:
                    paragraphs.append(text)

            # 提取表格内容
            for table in doc.tables:
                for row in table.rows:
                    row_texts = []
                    for cell in row.cells:
                        cell_text = cell.text.strip()
                        if cell_text:
                            row_texts.append(cell_text)
                    if row_texts:
                        paragraphs.append(" | ".join(row_texts))

            result = "\n".join(paragraphs)

            logger.debug(
                f"[document_parser] docx 解析完成: "
                f"段落数={len(paragraphs)}, 字符数={len(result)}"
            )

            return result

        except FileNotFoundError:
            raise
        except UnsupportedFormatError:
            raise
        except Exception as e:
            logger.error(f"[document_parser] docx 解析失败: {e}")
            raise ParseError(f"docx 解析失败: {e}")

    def parse_pdf(self, file_path: str) -> str:
        """
        解析 PDF 文件，提取纯文本

        Args:
            file_path: .pdf 文件路径

        Returns:
            提取的纯文本内容

        Raises:
            FileNotFoundError: 文件不存在
            UnsupportedFormatError: 不是 .pdf 文件
            ParseError: 解析失败
        """
        path = self._validate_file(file_path)

        if path.suffix.lower() not in self.SUPPORTED_PDF_EXTENSIONS:
            raise UnsupportedFormatError(f"不是 .pdf 文件: {file_path}")

        logger.debug(f"[document_parser] 开始解析 pdf: {file_path}")

        try:
            from PyPDF2 import PdfReader

            reader = PdfReader(str(path))

            if reader.is_encrypted:
                try:
                    reader.decrypt("")
                except Exception:
                    logger.warning(f"[document_parser] PDF 加密且解密失败: {file_path}")
                    raise ParseError(f"PDF 文件加密，无法解析: {file_path}")

            paragraphs = []

            for page_num, page in enumerate(reader.pages):
                try:
                    text = page.extract_text()
                    if text:
                        # 按行分割并过滤空行
                        lines = [line.strip() for line in text.split("\n") if line.strip()]
                        if lines:
                            paragraphs.extend(lines)
                except Exception as e:
                    logger.warning(
                        f"[document_parser] 第 {page_num + 1} 页提取文本失败: {e}"
                    )
                    continue

            result = "\n".join(paragraphs)

            logger.debug(
                f"[document_parser] pdf 解析完成: "
                f"页数={len(reader.pages)}, 字符数={len(result)}"
            )

            return result

        except FileNotFoundError:
            raise
        except UnsupportedFormatError:
            raise
        except ParseError:
            raise
        except Exception as e:
            logger.error(f"[document_parser] pdf 解析失败: {e}")
            raise ParseError(f"pdf 解析失败: {e}")

    def parse(self, file_path: str) -> str:
        """
        自动判断文件类型并解析

        Args:
            file_path: 文件路径（.docx 或 .pdf）

        Returns:
            提取的纯文本内容

        Raises:
            FileNotFoundError: 文件不存在
            UnsupportedFormatError: 不支持的文件格式
            ParseError: 解析失败
        """
        path = Path(file_path)
        suffix = path.suffix.lower()

        logger.debug(f"[document_parser] 自动解析文件: {file_path}, 格式: {suffix}")

        if suffix in self.SUPPORTED_DOCX_EXTENSIONS:
            return self.parse_docx(file_path)
        elif suffix in self.SUPPORTED_PDF_EXTENSIONS:
            return self.parse_pdf(file_path)
        else:
            raise UnsupportedFormatError(f"不支持的文件格式: {suffix}")

    def get_supported_formats(self) -> list:
        """
        获取支持的文件格式列表

        Returns:
            支持的扩展名列表
        """
        return sorted(self.ALL_SUPPORTED_EXTENSIONS)


def get_parser() -> DocumentParser:
    """创建并返回解析器实例（便捷函数）"""
    return DocumentParser()
