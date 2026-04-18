"""
Flask Web Application - 伦理审查材料与注册信息差距台账 Web 界面

提供三个功能：
1. 单条比对表单页
2. 批量上传比对页
3. 结果查询页（按注册号查询历史比对结果）

启动方式：python web_app.py 或通过 main.py 自动选择
"""

import json
import logging
import os
import tempfile
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

from flask import (
    Flask,
    request,
    jsonify,
    render_template,
    send_from_directory,
    redirect,
    url_for,
    flash,
)
import werkzeug.utils

# 导入核心模块
from ctgov_client import ClinicalTrialsGovClient
from chictr_scraper import ChictrScraper
from document_parser import DocumentParser
from clause_extractor import ClauseExtractor
from comparison_engine import ComparisonEngine
from ledger_generator import LedgerGenerator
from database import Database

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# 获取项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "history.db"

# 确保 data 目录存在
DATA_DIR.mkdir(parents=True, exist_ok=True)

# 数据库实例
_db: Optional[Database] = None


def get_db() -> Database:
    """Get or create the database instance."""
    global _db
    if _db is None:
        _db = Database(str(DB_PATH))
        _db.init_db()
    return _db

# 内存存储：用于存储当前会话的比对结果（简单实现，不依赖 SQLite）
# key: reg_id, value: {reg_info, gaps, timestamp}
_session_results: Dict[str, Dict[str, Any]] = {}


def create_app() -> Flask:
    """创建并配置 Flask 应用"""
    app = Flask(
        __name__,
        template_folder=str(PROJECT_ROOT / "templates"),
        static_folder=str(PROJECT_ROOT / "static"),
    )

    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "irb-ledger-secret-key-2024")
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 最大 16MB
    app.config["UPLOAD_FOLDER"] = str(DATA_DIR / "uploads")
    app.config["DATABASE"] = str(DB_PATH)

    # 确保上传目录存在
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    # 初始化数据库
    get_db().init_db()

    # 注册路由
    register_routes(app)

    return app




def register_routes(app: Flask) -> None:
    """注册所有路由"""

    # 静态文件由 Flask 自动处理（app.static_folder 已由构造函数设置）

    # ===== 首页 =====
    @app.route("/")
    def index():
        """渲染比对表单首页"""
        return render_template("index.html")

    # ===== 单条比对 API =====
    @app.route("/api/compare", methods=["POST"])
    def compare_api():
        """
        接收表单数据，执行比对，返回 JSON 结果

        表单参数：
        - reg_type: "nct" 或 "chictr"
        - reg_id: 注册号
        - doc_file: 上传的文档文件（docx/pdf）
        """
        try:
            # 获取表单数据
            reg_type = request.form.get("reg_type", "nct")
            reg_id = request.form.get("reg_id", "").strip()
            doc_file = request.files.get("doc_file")

            # 验证参数
            if not reg_id:
                return jsonify({"success": False, "error": "请输入注册号"}), 400

            if not doc_file:
                return jsonify({"success": False, "error": "请上传伦理材料文件"}), 400

            # 保存上传的文件
            filename = werkzeug.utils.secure_filename(doc_file.filename)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            unique_filename = f"{timestamp}_{uuid.uuid4().hex[:8]}_{filename}"
            upload_path = Path(app.config["UPLOAD_FOLDER"]) / unique_filename
            doc_file.save(str(upload_path))

            logger.info(f"[web_app] 上传文件已保存: {upload_path}")

            # 1. 获取注册信息
            reg_info = None
            if reg_type == "nct":
                client = ClinicalTrialsGovClient()
                try:
                    reg_info = client.get_study_by_nct(reg_id)
                finally:
                    client.close()
            else:
                scraper = ChictrScraper()
                try:
                    reg_info = scraper.get_study_by_reg_id(reg_id)
                finally:
                    scraper.close()

            if reg_info is None:
                # 清理上传的文件
                upload_path.unlink(missing_ok=True)
                return jsonify({
                    "success": False,
                    "error": f"无法获取注册信息 {reg_id}，请检查注册号是否正确"
                }), 404

            reg_info["source"] = "clinicaltrials.gov" if reg_type == "nct" else "chictr"
            if reg_type == "nct":
                reg_info["nct_id"] = reg_id.upper()

            # 2. 解析文档
            parser = DocumentParser()
            doc_text = parser.parse(str(upload_path))

            # 3. 提取条款
            extractor = ClauseExtractor()
            doc_info = extractor.extract_all(doc_text)

            # 4. 执行比对
            engine = ComparisonEngine()
            gaps = engine.generate_gap_ledger(reg_info, doc_info, reg_id)

            # 5. 生成器
            generator = LedgerGenerator()
            sorted_gaps = generator.sort_by_severity(gaps)
            stats = generator.summary_stats(sorted_gaps)

            # 6. 存储结果（内存 + SQLite）
            result_id = str(uuid.uuid4())
            result_data = {
                "reg_id": reg_id,
                "reg_type": reg_type,
                "doc_filename": filename,
                "doc_path": str(upload_path),
                "reg_info": reg_info,
                "gaps": sorted_gaps,
                "stats": stats,
                "timestamp": datetime.now().isoformat(),
            }

            # 存储到内存
            _session_results[reg_id] = result_data

            # 存储到 SQLite
            get_db().store_comparison(
                reg_id=reg_id,
                reg_type=reg_type,
                doc_filename=filename,
                doc_path=str(upload_path),
                reg_info=reg_info,
                gaps=sorted_gaps,
                stats=stats
            )

            logger.info(f"[web_app] 比对完成: {reg_id}, 发现 {len(gaps)} 条差距")

            # 清理上传文件
            upload_path.unlink(missing_ok=True)

            return jsonify({
                "success": True,
                "result_id": result_id,
                "reg_id": reg_id,
                "gap_count": len(gaps),
                "gaps": sorted_gaps,
                "stats": stats,
                "reg_info": {
                    "study_title": reg_info.get("study_title", ""),
                    "source": reg_info.get("source", ""),
                },
            })

        except Exception as e:
            logger.exception(f"[web_app] 比对过程异常: {e}")
            return jsonify({
                "success": False,
                "error": f"比对过程异常: {str(e)}"
            }), 500

    # ===== 批量上传页 =====
    @app.route("/batch")
    def batch_page():
        """渲染批量上传页"""
        return render_template("batch.html")

    # ===== 批量比对 API =====
    @app.route("/api/batch", methods=["POST"])
    def batch_api():
        """
        处理批量比对

        支持上传 CSV 或 ZIP 包
        CSV 格式：nct,chictr_reg_id,doc_path（或内含 docx/pdf 文件）
        """
        try:
            batch_file = request.files.get("batch_file")

            if not batch_file:
                return jsonify({"success": False, "error": "请上传批量文件"}), 400

            filename = werkzeug.utils.secure_filename(batch_file.filename)
            upload_path = Path(app.config["UPLOAD_FOLDER"]) / filename
            batch_file.save(str(upload_path))

            results = []

            # 如果是 ZIP 文件，解压处理
            if filename.lower().endswith(".zip"):
                import zipfile
                with zipfile.ZipFile(str(upload_path), "r") as zf:
                    extract_dir = Path(app.config["UPLOAD_FOLDER"]) / f"batch_{uuid.uuid4().hex[:8]}"
                    extract_dir.mkdir(parents=True, exist_ok=True)
                    zf.extractall(str(extract_dir))

                    # 查找 CSV 文件
                    csv_files = list(extract_dir.glob("*.csv"))
                    if not csv_files:
                        return jsonify({"success": False, "error": "ZIP 包中未找到 CSV 文件"}), 400

                    csv_path = csv_files[0]
            else:
                # 直接使用 CSV 文件
                csv_path = upload_path
                extract_dir = None

            # 读取 CSV 并处理
            import csv as csv_module
            with open(str(csv_path), "r", encoding="utf-8-sig") as f:
                reader = csv_module.DictReader(f)
                for row_num, row in enumerate(reader, 1):
                    nct = row.get("nct", "").strip()
                    chictr_reg_id = row.get("chictr_reg_id", "").strip()
                    doc_path = row.get("doc_path", "").strip()

                    reg_id = nct or chictr_reg_id
                    if not reg_id:
                        results.append({
                            "row": row_num,
                            "status": "skipped",
                            "reason": "缺少注册号"
                        })
                        continue

                    if not doc_path:
                        results.append({
                            "row": row_num,
                            "reg_id": reg_id,
                            "status": "skipped",
                            "reason": "缺少文档路径"
                        })
                        continue

                    # 处理相对路径
                    if extract_dir:
                        doc_full_path = extract_dir / doc_path
                    else:
                        doc_full_path = Path(doc_path)

                    if not doc_full_path.exists():
                        results.append({
                            "row": row_num,
                            "reg_id": reg_id,
                            "status": "skipped",
                            "reason": f"文档不存在: {doc_path}"
                        })
                        continue

                    # 获取注册信息
                    reg_info = None
                    if nct:
                        client = ClinicalTrialsGovClient()
                        try:
                            reg_info = client.get_study_by_nct(nct)
                            if reg_info:
                                reg_info["source"] = "clinicaltrials.gov"
                                reg_info["nct_id"] = nct.upper()
                        finally:
                            client.close()
                    else:
                        scraper = ChictrScraper()
                        try:
                            reg_info = scraper.get_study_by_reg_id(chictr_reg_id)
                            if reg_info:
                                reg_info["source"] = "chictr"
                        finally:
                            scraper.close()

                    if reg_info is None:
                        results.append({
                            "row": row_num,
                            "reg_id": reg_id,
                            "status": "failed",
                            "reason": "无法获取注册信息"
                        })
                        continue

                    # 解析文档
                    try:
                        parser = DocumentParser()
                        doc_text = parser.parse(str(doc_full_path))

                        extractor = ClauseExtractor()
                        doc_info = extractor.extract_all(doc_text)

                        engine = ComparisonEngine()
                        gaps = engine.generate_gap_ledger(reg_info, doc_info, reg_id)

                        results.append({
                            "row": row_num,
                            "reg_id": reg_id,
                            "status": "success",
                            "gap_count": len(gaps)
                        })
                    except Exception as e:
                        results.append({
                            "row": row_num,
                            "reg_id": reg_id,
                            "status": "failed",
                            "reason": str(e)
                        })

            # 清理临时文件
            if extract_dir:
                import shutil
                shutil.rmtree(str(extract_dir), ignore_errors=True)
            upload_path.unlink(missing_ok=True)

            success_count = sum(1 for r in results if r["status"] == "success")
            logger.info(f"[web_app] 批量处理完成: {success_count}/{len(results)} 成功")

            return jsonify({
                "success": True,
                "total": len(results),
                "success_count": success_count,
                "results": results
            })

        except Exception as e:
            logger.exception(f"[web_app] 批量处理异常: {e}")
            return jsonify({
                "success": False,
                "error": f"批量处理异常: {str(e)}"
            }), 500

    # ===== 历史记录页 =====
    @app.route("/history")
    def history_page():
        """渲染历史记录查询页"""
        return render_template("history.html")

    # ===== 历史记录 API =====
    @app.route("/api/history", methods=["GET"])
    def history_api():
        """
        查询历史比对记录

        Query 参数：
        - reg_id: 可选，按注册号筛选
        - limit: 可选，返回记录数（默认 50）
        """
        reg_id = request.args.get("reg_id", "").strip() or None
        limit = request.args.get("limit", 50, type=int)

        records = get_db().get_history(reg_id=reg_id, limit=limit)

        return jsonify({
            "success": True,
            "records": records,
            "total": len(records)
        })

    # ===== 差距台账详情页 =====
    @app.route("/gap/<reg_id>")
    def gap_ledger_page(reg_id: str):
        """
        渲染具体比对结果的 Ledger 页面

        从 SQLite 读取最新的比对结果
        """
        gap_detail = get_db().get_gap_detail(reg_id)

        if not gap_detail:
            flash(f"未找到注册号 {reg_id} 的比对记录")
            return redirect(url_for("history_page"))

        reg_info = gap_detail["reg_info"]
        gaps = gap_detail["gaps"]
        stats = gap_detail["stats"]
        created_at = gap_detail["created_at"]

        # 转换为 Markdown 格式
        generator = LedgerGenerator()
        markdown_table = generator.to_markdown(gaps)
        console_output = generator.to_console(gaps)

        return render_template(
            "gap_detail.html",
            reg_id=reg_id,
            reg_info=reg_info,
            gaps=gaps,
            stats=stats,
            markdown_table=markdown_table,
            console_output=console_output,
            created_at=created_at,
        )

    # ===== 404 错误处理 =====
    @app.errorhandler(404)
    def not_found(error):
        """404 错误页面"""
        return render_template("error.html", error="页面未找到", code=404), 404

    # ===== 500 错误处理 =====
    @app.errorhandler(500)
    def internal_error(error):
        """500 错误页面"""
        logger.exception(f"[web_app] 500 错误: {error}")
        return render_template("error.html", error="服务器内部错误", code=500), 500


# ===== 启动应用 =====
def run_server(host: str = "0.0.0.0", port: int = 5001, debug: bool = False):
    """启动 Flask 服务器"""
    app = create_app()
    logger.info(f"[web_app] 启动服务器: http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    import os

    host = os.environ.get("IRB_LEDGER_HOST", "0.0.0.0")
    port = int(os.environ.get("IRB_LEDGER_PORT", "5001"))
    debug = os.environ.get("IRB_LEDGER_DEBUG", "false").lower() == "true"

    run_server(host=host, port=port, debug=debug)
