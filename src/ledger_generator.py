"""
Ledger Generator - 差距台账生成模块

将比对结果输出为标准 Ledger 格式（台账式列表）。
支持输出为 CSV、Markdown 和格式化文本。
"""

import csv
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

# 严重程度排序权重
SEVERITY_ORDER = {
    "high": 1,
    "medium": 2,
    "low": 3,
}

# 差距类型排序优先级
GAP_TYPE_ORDER = {
    "样本量差异": 1,
    "主要终点不一致": 2,
    "入排标准缺失": 3,
}


class LedgerGenerator:
    """差距台账生成器"""

    def __init__(self):
        """初始化台账生成器"""
        logger.debug("[ledger_generator] 初始化 LedgerGenerator")

    def to_csv(self, gap_list: List[Dict[str, Any]], output_path: str) -> None:
        """
        将差距清单写入 CSV 文件

        Args:
            gap_list: 差距台账列表（来自 comparison_engine.generate_gap_ledger）
            output_path: 输出 CSV 文件路径

        Raises:
            IOError: 写入文件失败时
        """
        if not gap_list:
            logger.warning("[ledger_generator] 差距清单为空，不生成 CSV")
            return

        fieldnames = ["seq", "reg_id", "gap_type", "reg_value", "doc_value", "diff_description", "severity"]

        try:
            with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(gap_list)
            logger.debug(f"[ledger_generator] CSV 已写入: {output_path}")
        except IOError as e:
            logger.error(f"[ledger_generator] CSV 写入失败: {output_path}, 错误: {e}")
            raise

    def to_markdown(self, gap_list: List[Dict[str, Any]]) -> str:
        """
        输出 Markdown 格式 Ledger 表格

        Args:
            gap_list: 差距台账列表

        Returns:
            Markdown 格式的表格字符串
        """
        if not gap_list:
            return "| # | 注册号 | 差距类型 | 注册值 | 材料值 | 差异描述 | 严重程度 |\n|---|--------|----------|--------|--------|----------|----------|\n| *无差距记录* | | | | | | |"

        header = "| # | 注册号 | 差距类型 | 注册值 | 材料值 | 差异描述 | 严重程度 |\n"
        separator = "|---|--------|----------|--------|--------|----------|----------|\n"
        rows = []

        for item in gap_list:
            seq = item.get("seq", "")
            reg_id = item.get("reg_id", "")
            gap_type = item.get("gap_type", "")
            reg_value = self._escape_markdown(item.get("reg_value", ""))
            doc_value = self._escape_markdown(item.get("doc_value", ""))
            diff_desc = self._escape_markdown(item.get("diff_description", ""))
            severity = item.get("severity", "")

            # 严重程度中文标注
            severity_cn = {
                "high": "高",
                "medium": "中",
                "low": "低",
            }.get(severity, severity)

            row = f"| {seq} | {reg_id} | {gap_type} | {reg_value} | {doc_value} | {diff_desc} | {severity_cn} |"
            rows.append(row)

        return header + separator + "\n".join(rows)

    def to_markdown_by_reg_id(
        self,
        results_by_reg_id: Dict[str, List[Dict[str, Any]]],
        generator: "LedgerGenerator" = None,
    ) -> str:
        """
        输出按注册号分组的 Markdown 格式 Ledger 表格

        Args:
            results_by_reg_id: 按注册号分组的差距台账字典
            generator: 排序生成器（传入 self 以避免循环依赖）

        Returns:
            Markdown 格式的分组表格字符串
        """
        if not results_by_reg_id:
            return "# 差距台账\n\n*无差距记录*\n"

        if generator is None:
            generator = self

        lines = ["# 差距台账（按注册号分组）\n"]

        for reg_id, gaps in sorted(results_by_reg_id.items()):
            sorted_gaps = generator.sort_by_severity(gaps)
            lines.append(f"## {reg_id}（{len(gaps)} 条差距）\n")
            lines.append(self.to_markdown(sorted_gaps))
            lines.append("")  # 空行分隔

        return "\n".join(lines)

    def _escape_markdown(self, text: str) -> str:
        """
        转义 Markdown 特殊字符

        Args:
            text: 原始文本

        Returns:
            转义后的文本
        """
        if not text:
            return ""
        # 转义管道符和换行符
        text = text.replace("|", "\\|")
        text = text.replace("\n", " ")
        return text

    def to_console(self, gap_list: List[Dict[str, Any]]) -> str:
        """
        以格式化文本输出到终端（对齐列宽）

        Args:
            gap_list: 差距台账列表

        Returns:
            格式化文本字符串
        """
        if not gap_list:
            return "═══ 差距台账 ═══\n无差距记录\n"

        # 定义列宽
        COL_WIDTHS = {
            "seq": 4,
            "reg_id": 18,
            "gap_type": 14,
            "reg_value": 20,
            "doc_value": 20,
            "severity": 6,
        }

        # 计算 diff_description 列宽度（剩余空间）
        terminal_width = 120
        other_cols = sum(COL_WIDTHS.values()) + len(COL_WIDTHS) + 2  # + separators
        diff_width = max(terminal_width - other_cols, 30)

        # 表头
        header = (
            f"{'#':<{COL_WIDTHS['seq']}} "
            f"{'注册号':<{COL_WIDTHS['reg_id']}} "
            f"{'差距类型':<{COL_WIDTHS['gap_type']}} "
            f"{'注册值':<{COL_WIDTHS['reg_value']}} "
            f"{'材料值':<{COL_WIDTHS['doc_value']}} "
            f"{'差异描述':<{diff_width}} "
            f"{'程度':<{COL_WIDTHS['severity']}}"
        )
        separator = "─" * terminal_width

        rows = []
        for item in gap_list:
            seq = str(item.get("seq", ""))
            reg_id = str(item.get("reg_id", ""))[:COL_WIDTHS["reg_id"]]
            gap_type = str(item.get("gap_type", ""))[:COL_WIDTHS["gap_type"]]
            reg_value = str(item.get("reg_value", ""))[:COL_WIDTHS["reg_value"]]
            doc_value = str(item.get("doc_value", ""))[:COL_WIDTHS["doc_value"]]
            diff_desc = str(item.get("diff_description", ""))
            severity = item.get("severity", "")

            # 严重程度中文标注
            severity_cn = {
                "high": "高",
                "medium": "中",
                "low": "低",
            }.get(severity, severity)

            # 截断差异描述
            if len(diff_desc) > diff_width - 2:
                diff_desc = diff_desc[:diff_width - 5] + "..."

            row = (
                f"{seq:<{COL_WIDTHS['seq']}} "
                f"{reg_id:<{COL_WIDTHS['reg_id']}} "
                f"{gap_type:<{COL_WIDTHS['gap_type']}} "
                f"{reg_value:<{COL_WIDTHS['reg_value']}} "
                f"{doc_value:<{COL_WIDTHS['doc_value']}} "
                f"{diff_desc:<{diff_width}} "
                f"{severity_cn:<{COL_WIDTHS['severity']}}"
            )
            rows.append(row)

        # 组装完整输出
        title = "  差距台账  "
        title_line = f"╔{'═' * (terminal_width - 2)}╗\n║{title:^{terminal_width - 2}}║\n╚{'═' * (terminal_width - 2)}╝"

        output = title_line + "\n"
        output += header + "\n"
        output += separator + "\n"
        output += "\n".join(rows) + "\n"
        output += separator + "\n"

        return output

    def sort_by_severity(
        self, gap_list: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        按严重程度排序差距清单

        排序规则：
        1. 样本量差异 > 主要终点不一致 > 入排标准缺失
        2. 同一类型内，高严重程度优先

        Args:
            gap_list: 差距台账列表

        Returns:
            排序后的差距台账列表
        """
        if not gap_list:
            return []

        def sort_key(item: Dict[str, Any]) -> tuple:
            gap_type = item.get("gap_type", "")
            severity = item.get("severity", "low")

            # 第一排序键：差距类型
            type_order = GAP_TYPE_ORDER.get(gap_type, 999)
            # 第二排序键：严重程度
            sev_order = SEVERITY_ORDER.get(severity, 999)

            return (type_order, sev_order)

        sorted_list = sorted(gap_list, key=sort_key)

        logger.debug(
            f"[ledger_generator] 排序完成: {len(sorted_list)} 条记录"
        )
        return sorted_list

    def summary_stats(self, gap_list: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        输出统计摘要

        Args:
            gap_list: 差距台账列表

        Returns:
            包含统计信息的字典：
            - total_gaps: int，总差距数
            - by_type: dict，各类型差距数量
            - by_severity: dict，各严重程度数量
            - has_high_severity: bool，是否存在高严重程度差距
        """
        stats = {
            "total_gaps": len(gap_list),
            "by_type": {},
            "by_severity": {},
            "has_high_severity": False,
        }

        for item in gap_list:
            gap_type = item.get("gap_type", "未知")
            severity = item.get("severity", "unknown")

            # 按类型统计
            stats["by_type"][gap_type] = stats["by_type"].get(gap_type, 0) + 1

            # 按严重程度统计
            stats["by_severity"][severity] = (
                stats["by_severity"].get(severity, 0) + 1
            )

            # 检查是否有高严重程度
            if severity == "high":
                stats["has_high_severity"] = True

        # 严重程度中文标签
        severity_labels = {
            "high": "高",
            "medium": "中",
            "low": "低",
        }

        # 构建可读摘要
        summary_lines = [
            f"总差距数: {stats['total_gaps']}",
            "按类型分布:",
        ]

        for gap_type, count in sorted(
            stats["by_type"].items(), key=lambda x: GAP_TYPE_ORDER.get(x[0], 999)
        ):
            summary_lines.append(f"  - {gap_type}: {count} 项")

        summary_lines.append("按严重程度:")
        for sev, label in severity_labels.items():
            count = stats["by_severity"].get(sev, 0)
            summary_lines.append(f"  - {label}: {count} 项")

        stats["summary_text"] = "\n".join(summary_lines)

        logger.debug(
            f"[ledger_generator] 统计摘要: 总差距 {stats['total_gaps']}, "
            f"高严重程度: {stats['has_high_severity']}"
        )

        return stats


def get_generator() -> LedgerGenerator:
    """创建并返回台账生成器实例（便捷函数）"""
    return LedgerGenerator()
