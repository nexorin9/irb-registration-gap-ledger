"""
Main Entry Point - 伦理审查材料与注册信息差距台账

支持两种启动模式：
1. CLI 模式：通过命令行进行单条或批量比对
2. Web 模式：启动 Flask Web 界面

使用方式：
    python main.py                          # 启动 Web 界面（默认端口 5001）
    python main.py --mode web               # 启动 Web 界面
    python main.py --mode cli compare ...    # CLI 模式
    python main.py --help                    # 查看帮助
"""

import os
import sys

# 添加 src 目录到 Python 路径
src_dir = os.path.join(os.path.dirname(__file__), 'src')
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)


def main():
    """主入口函数"""
    import argparse

    # 默认配置
    default_port = 5001
    default_host = "0.0.0.0"

    parser = argparse.ArgumentParser(
        description="伦理审查材料与注册信息差距台账",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
启动示例：
    python main.py                                    # 启动 Web 界面
    python main.py --mode web --port 8080            # 自定义端口
    python main.py --mode cli compare --nct NCT00000001 --docx protocol.docx
        """
    )

    parser.add_argument(
        "--mode", "-m",
        choices=["web", "cli"],
        default=None,
        help="启动模式：web（Web界面）或 cli（命令行），默认自动检测"
    )

    parser.add_argument(
        "--host",
        default=os.environ.get("IRB_LEDGER_HOST", default_host),
        help=f"Web 服务监听地址（默认: {default_host}）"
    )

    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("IRB_LEDGER_PORT", str(default_port))),
        help=f"Web 服务监听端口（默认: {default_port}）"
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        default=os.environ.get("IRB_LEDGER_DEBUG", "false").lower() == "true",
        help="启用调试模式"
    )

    # 解析参数（不拦截 CLI 子命令）
    args, remaining = parser.parse_known_args()

    # 判断启动模式
    mode = args.mode

    if mode is None:
        # 自动检测：检查是否有 CLI 子命令
        if remaining and remaining[0] not in ["-h", "--help", "help"]:
            mode = "cli"
        else:
            mode = "web"

    # 根据模式启动
    if mode == "web":
        # Web 模式：启动 Flask
        print(f"启动 Web 界面: http://{args.host}:{args.port}")
        print("按 Ctrl+C 停止服务")

        try:
            from src.web_app import run_server
            run_server(host=args.host, port=args.port, debug=args.debug)
        except KeyboardInterrupt:
            print("\n服务已停止")
        except Exception as e:
            print(f"启动失败: {e}", file=sys.stderr)
            sys.exit(1)

    else:
        # CLI 模式：调用 Click CLI
        from src.cli import cli
        # 重新解析，传入子命令
        sys.argv = [sys.argv[0]] + remaining
        try:
            cli(obj={})
        except SystemExit:
            pass
        except Exception as e:
            print(f"CLI 错误: {e}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
