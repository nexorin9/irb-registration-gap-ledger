"""
CLI Entry Point - 伦理审查材料与注册信息差距台账 CLI

支持两种模式：
1. 单条比对：--nct 或 --chictr-reg-id + --docx/--pdf
2. 批量比对：--batch-csv 目录输入 + --output 输出 CSV

使用 Click 构建命令行接口。
"""

import csv
import json
import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List

import click
from tqdm import tqdm

# 导入核心模块
from ctgov_client import ClinicalTrialsGovClient
from chictr_scraper import ChictrScraper
from document_parser import DocumentParser
from clause_extractor import ClauseExtractor
from comparison_engine import ComparisonEngine
from ledger_generator import LedgerGenerator
from utils import set_dry_run

# 版本信息
__version__ = "1.0.0"

# 默认日志级别
DEFAULT_LOG_LEVEL = logging.INFO

# 日志目录
DEFAULT_LOG_DIR = "logs"


def setup_logging(
    verbose: bool = False,
    debug: bool = False,
    log_level: Optional[str] = None,
    log_dir: str = DEFAULT_LOG_DIR,
) -> str:
    """
    配置日志系统（控制台 + 文件）

    Args:
        verbose: 是否启用 verbose 模式
        debug: 是否启用 debug 模式
        log_level: 日志级别（DEBUG/INFO/WARNING/ERROR/CRITICAL），优先级最高
        log_dir: 日志目录

    Returns:
        日志文件路径
    """
    # 确定日志级别
    if log_level:
        level = getattr(logging, log_level.upper(), logging.INFO)
    elif debug:
        level = logging.DEBUG
    elif verbose:
        level = logging.INFO
    else:
        level = DEFAULT_LOG_LEVEL

    # 创建日志目录
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    # 生成日志文件名（按日期）
    date_str = datetime.now().strftime("%Y%m%d")
    log_file = log_path / f"irb_ledger_{date_str}.log"

    # 配置根日志器
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # 清除已有的 handlers（避免重复）
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # 控制台 handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)

    # 文件 handler（详细格式，包含文件名和行号）
    file_handler = logging.FileHandler(log_file, encoding="utf-8", mode="a")
    file_handler.setLevel(logging.DEBUG)  # 文件记录所有级别
    file_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(file_formatter)
    root_logger.addHandler(file_handler)

    root_logger.info(f"日志系统初始化完成，日志文件: {log_file}")

    return str(log_file)


def get_registry_info(
    nct: Optional[str] = None,
    chictr_reg_id: Optional[str] = None,
    verbose: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    从注册源获取试验注册信息

    Args:
        nct: ClinicalTrials.gov NCT 号
        chictr_reg_id: ChiCTR 注册号
        verbose: 是否输出详细信息

    Returns:
        注册信息字典，获取失败返回 None
    """
    if nct:
        if verbose:
            click.echo(f"正在查询 ClinicalTrials.gov: {nct}")
        client = ClinicalTrialsGovClient()
        try:
            reg_info = client.get_study_by_nct(nct)
            if reg_info:
                reg_info["source"] = "clinicaltrials.gov"
                reg_info["nct_id"] = nct.upper()
            return reg_info
        finally:
            client.close()

    if chictr_reg_id:
        if verbose:
            click.echo(f"正在查询 ChiCTR: {chictr_reg_id}")
        scraper = ChictrScraper()
        try:
            reg_info = scraper.get_study_by_reg_id(chictr_reg_id)
            if reg_info:
                reg_info["source"] = "chictr"
            return reg_info
        finally:
            scraper.close()

    return None


def run_comparison(
    reg_info: Dict[str, Any],
    doc_path: str,
    reg_id: str,
) -> List[Dict[str, Any]]:
    """
    执行单次比对流程

    Args:
        reg_info: 注册信息
        doc_path: 伦理材料文件路径
        reg_id: 注册号

    Returns:
        差距台账列表
    """
    # 1. 解析文档
    parser = DocumentParser()
    doc_text = parser.parse(doc_path)

    # 2. 提取条款
    extractor = ClauseExtractor()
    doc_info = extractor.extract_all(doc_text)

    # 3. 比对
    engine = ComparisonEngine()
    gap_ledger = engine.generate_gap_ledger(reg_info, doc_info, reg_id)

    return gap_ledger


def process_single_row(
    row: Dict[str, str],
    row_num: int,
    verbose: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    处理单行批量任务（用于并发执行）

    Args:
        row: CSV 行数据
        row_num: 行号
        verbose: 是否输出详细信息

    Returns:
        包含 reg_id, gaps, error 的字典，失败时返回 None
    """
    nct = row.get("nct", "").strip()
    chictr_reg_id = row.get("chictr_reg_id", "").strip()
    doc_path = row.get("doc_path", "").strip()

    # 确定注册号
    reg_id = nct or chictr_reg_id
    if not reg_id:
        return {"reg_id": None, "gaps": [], "error": f"[行 {row_num}] 缺少注册号"}

    if not doc_path:
        return {"reg_id": reg_id, "gaps": [], "error": f"[行 {row_num}] 缺少文档路径"}

    if not Path(doc_path).exists():
        return {"reg_id": reg_id, "gaps": [], "error": f"[行 {row_num}] 文档不存在 {doc_path}"}

    if verbose:
        click.echo(f"[行 {row_num}] 处理: {reg_id}")

    # 获取注册信息
    reg_info = get_registry_info(nct=nct, chictr_reg_id=chictr_reg_id, verbose=verbose)

    if reg_info is None:
        return {"reg_id": reg_id, "gaps": [], "error": f"[行 {row_num}] 无法获取注册信息 {reg_id}"}

    # 执行比对
    try:
        gaps = run_comparison(reg_info, doc_path, reg_id)
        return {"reg_id": reg_id, "gaps": gaps, "error": None}
    except Exception as e:
        return {"reg_id": reg_id, "gaps": [], "error": f"[行 {row_num}] 比对失败 {e}"}


def process_batch(
    batch_csv: str,
    output_dir: str,
    verbose: bool = False,
    max_workers: int = 4,
) -> None:
    """
    批量处理比对任务（支持并发）

    Args:
        batch_csv: 批量比对 CSV 文件路径
        output_dir: 输出目录
        verbose: 是否输出详细信息
        max_workers: 最大并发线程数
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 读取 CSV
    try:
        with open(batch_csv, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
    except FileNotFoundError:
        click.echo(f"错误: 批量文件不存在 {batch_csv}")
        sys.exit(1)
    except Exception as e:
        click.echo(f"错误: 读取批量文件失败 {e}")
        sys.exit(1)

    if not rows:
        click.echo("错误: 批量文件为空")
        sys.exit(1)

    total_rows = len(rows)
    click.echo(f"开始批量处理: 共 {total_rows} 条记录，最大并发数: {max_workers}")

    all_gaps = []
    errors = []
    results_by_reg_id: Dict[str, List[Dict[str, Any]]] = {}

    # 使用 ThreadPoolExecutor 并发处理
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # 提交所有任务
        future_to_row = {
            executor.submit(process_single_row, row, i + 1, verbose): (i, row)
            for i, row in enumerate(rows)
        }

        # 使用 tqdm 显示进度
        with tqdm(total=total_rows, desc="批量比对", unit="条") as pbar:
            for future in as_completed(future_to_row):
                result = future.result()
                if result["error"]:
                    errors.append(result["error"])
                    if verbose:
                        click.echo(result["error"])
                else:
                    gaps = result["gaps"]
                    reg_id = result["reg_id"]
                    all_gaps.extend(gaps)

                    # 按注册号分组
                    if reg_id not in results_by_reg_id:
                        results_by_reg_id[reg_id] = []
                    results_by_reg_id[reg_id].extend(gaps)

                    if verbose:
                        click.echo(f"完成: {reg_id}，发现 {len(gaps)} 条差距")

                pbar.update(1)

    # 显示错误摘要
    if errors:
        click.echo(f"\n警告: {len(errors)} 条记录处理失败")
        for err in errors[:5]:  # 只显示前5条
            click.echo(f"  - {err}")
        if len(errors) > 5:
            click.echo(f"  ... 还有 {len(errors) - 5} 条错误")

    # 输出汇总结果
    if all_gaps:
        generator = LedgerGenerator()
        all_gaps = generator.sort_by_severity(all_gaps)

        # CSV 输出
        csv_output = output_path / "batch_gaps.csv"
        generator.to_csv(all_gaps, str(csv_output))
        click.echo(f"\n汇总 CSV 已写入: {csv_output}")

        # Markdown 输出（按注册号分组）
        md_output = output_path / "batch_gaps.md"
        md_content = generator.to_markdown_by_reg_id(results_by_reg_id, generator)
        with open(md_output, "w", encoding="utf-8") as f:
            f.write(md_content)
        click.echo(f"汇总 Markdown 已写入: {md_output}")

        # 控制台摘要
        click.echo("\n" + generator.to_console(all_gaps))

        # 统计摘要
        stats = generator.summary_stats(all_gaps)
        click.echo(f"\n{stats['summary_text']}")

        # 按注册号统计
        click.echo("\n按注册号统计:")
        for reg_id, gaps in sorted(results_by_reg_id.items()):
            click.echo(f"  - {reg_id}: {len(gaps)} 条差距")

    else:
        click.echo("\n未发现任何差距记录")


# ===== Click Commands =====

@click.group()
@click.version_option(version=__version__)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    help="输出详细日志"
)
@click.option(
    "--debug", "-d",
    is_flag=True,
    help="输出调试日志（包含请求详情）"
)
@click.option(
    "--log-level",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], case_sensitive=False),
    default=None,
    help="设置日志级别（优先级高于 -v 和 -d）"
)
@click.option(
    "--log-dir",
    type=str,
    default="logs",
    help="日志文件目录（默认: logs）"
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="跳过真实 API 请求，仅测试流程（不实际请求 ClinicalTrials.gov / ChiCTR）"
)
@click.pass_context
def cli(ctx, verbose: bool, debug: bool, log_level: Optional[str], log_dir: str, dry_run: bool):
    """
    伦理审查材料与临床试验注册信息差距台账

    用于比对伦理审查材料（知情同意书、研究方案）与临床试验注册信息
    （ClinicalTrials.gov / ChiCTR）的字段差异，输出差距台账供伦理办加速初审。
    """
    ctx.ensure_object(dict)
    log_file = setup_logging(verbose=verbose, debug=debug, log_level=log_level, log_dir=log_dir)
    ctx.obj["verbose"] = verbose
    ctx.obj["debug"] = debug
    ctx.obj["log_level"] = log_level
    ctx.obj["log_dir"] = log_dir
    ctx.obj["log_file"] = log_file
    ctx.obj["dry_run"] = dry_run

    # 设置 dry-run 模式
    if dry_run:
        set_dry_run(True)


@cli.command("compare")
@click.option(
    "--nct",
    type=str,
    help="ClinicalTrials.gov 注册号（如 NCT00000001）"
)
@click.option(
    "--reg-id",
    type=str,
    help="ChiCTR 注册号（如 ChiCTR2000029487）"
)
@click.option(
    "--docx",
    type=click.Path(exists=True),
    help="伦理材料 Word 文档路径（.docx）"
)
@click.option(
    "--pdf",
    type=click.Path(exists=True),
    help="伦理材料 PDF 文档路径（.pdf）"
)
@click.option(
    "--output-json",
    type=click.Path(),
    help="输出 JSON 结果到指定文件"
)
@click.pass_context
def compare(
    ctx,
    nct: Optional[str],
    reg_id: Optional[str],
    docx: Optional[str],
    pdf: Optional[str],
    output_json: Optional[str],
):
    """
    单条比对：比对单个伦理材料与注册信息的差距

    必须指定注册号（--nct 或 --reg-id）和文档路径（--docx 或 --pdf）
    """
    verbose = ctx.obj.get("verbose", False)

    # 验证参数
    if not nct and not reg_id:
        click.echo("错误: 必须指定 --nct 或 --reg-id")
        sys.exit(1)

    if nct and reg_id:
        click.echo("错误: 不能同时指定 --nct 和 --reg-id")
        sys.exit(1)

    if not docx and not pdf:
        click.echo("错误: 必须指定 --docx 或 --pdf")
        sys.exit(1)

    if docx and pdf:
        click.echo("错误: 不能同时指定 --docx 和 --pdf")
        sys.exit(1)

    doc_path = docx or pdf

    # 确定注册号
    reg_identifier = nct or reg_id

    # 获取注册信息
    reg_info = get_registry_info(nct=nct, chictr_reg_id=reg_id, verbose=verbose)

    if reg_info is None:
        click.echo(f"错误: 无法获取注册信息 {reg_identifier}")
        click.echo("提示: 检查注册号是否正确，或网络是否可用")
        sys.exit(1)

    click.echo(f"成功获取注册信息: {reg_identifier}")

    # 执行比对
    try:
        gaps = run_comparison(reg_info, doc_path, reg_identifier)

        # 生成器
        generator = LedgerGenerator()
        sorted_gaps = generator.sort_by_severity(gaps)

        # 输出结果
        if gaps:
            click.echo(f"\n发现 {len(gaps)} 条差距记录:\n")
            click.echo(generator.to_console(sorted_gaps))

            stats = generator.summary_stats(sorted_gaps)
            click.echo(f"\n{stats['summary_text']}")

            # 输出 JSON
            if output_json:
                with open(output_json, "w", encoding="utf-8") as f:
                    json.dump({
                        "reg_id": reg_identifier,
                        "reg_info": reg_info,
                        "gaps": sorted_gaps,
                        "stats": stats,
                    }, f, ensure_ascii=False, indent=2)
                click.echo(f"\nJSON 结果已写入: {output_json}")

        else:
            click.echo("\n未发现差距记录，注册信息与材料一致。")

    except Exception as e:
        click.echo(f"错误: 比对过程异常 {e}")
        if ctx.obj.get("debug"):
            import traceback
            traceback.print_exc()
        sys.exit(1)


@cli.command("batch")
@click.option(
    "--batch-csv",
    type=click.Path(exists=True),
    required=True,
    help="批量比对 CSV 文件路径（需包含 nct/chictr_reg_id 和 doc_path 列）"
)
@click.option(
    "--output-dir",
    type=click.Path(),
    default="./output",
    help="输出目录（默认: ./output）"
)
@click.pass_context
def batch(
    ctx,
    batch_csv: str,
    output_dir: str,
):
    """
    批量比对：批量处理多个伦理材料与注册信息的差距

    CSV 文件格式（必需列）：
    - nct: ClinicalTrials.gov 注册号
    - chictr_reg_id: ChiCTR 注册号（二选一）
    - doc_path: 伦理材料文件路径

    输出文件：
    - batch_gaps.csv: 汇总 CSV
    - batch_gaps.md: 汇总 Markdown
    """
    verbose = ctx.obj.get("verbose", False)

    if verbose:
        click.echo(f"开始批量处理: {batch_csv}")
        click.echo(f"输出目录: {output_dir}")

    process_batch(batch_csv, output_dir, verbose=verbose)


@cli.command("report")
@click.argument("json_file", type=click.Path(exists=True))
@click.option(
    "--format", "-f",
    type=click.Choice(["console", "markdown", "csv"]),
    default="console",
    help="输出格式"
)
@click.option(
    "--output", "-o",
    type=click.Path(),
    help="输出文件路径（默认输出到控制台）"
)
def report(
    json_file: str,
    format: str,
    output: Optional[str],
):
    """
    基于已有比对结果生成报告

    读取之前 compare 命令生成的 JSON 文件，输出格式化报告。
    """
    try:
        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        gaps = data.get("gaps", [])
        generator = LedgerGenerator()
        sorted_gaps = generator.sort_by_severity(gaps)

        if format == "console":
            content = generator.to_console(sorted_gaps)
        elif format == "markdown":
            content = generator.to_markdown(sorted_gaps)
        elif format == "csv":
            # CSV 需要写入文件
            if not output:
                click.echo("错误: CSV 格式需要指定 --output 文件路径")
                sys.exit(1)
            generator.to_csv(sorted_gaps, output)
            click.echo(f"CSV 已写入: {output}")
            return
        else:
            content = generator.to_console(sorted_gaps)

        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(content)
            click.echo(f"报告已写入: {output}")
        else:
            click.echo(content)

        # 输出统计摘要
        stats = generator.summary_stats(sorted_gaps)
        click.echo(f"\n{stats['summary_text']}")

    except json.JSONDecodeError:
        click.echo(f"错误: JSON 文件格式无效 {json_file}")
        sys.exit(1)
    except Exception as e:
        click.echo(f"错误: 生成报告失败 {e}")
        sys.exit(1)


# ===== Main Entry Point =====

def main():
    """CLI 主入口"""
    cli(obj={})


if __name__ == "__main__":
    main()
