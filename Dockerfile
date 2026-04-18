# IRB Registration Gap Ledger
# 伦理审查材料与临床试验注册信息差距台账

FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖（用于 python-docx 和 PyPDF2）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目代码
COPY . .

# 创建日志目录
RUN mkdir -p /app/logs

# 暴露端口
EXPOSE 5001

# 环境变量
ENV IRB_LEDGER_MODE=web
ENV IRB_LEDGER_HOST=0.0.0.0
ENV IRB_LEDGER_PORT=5001
ENV IRB_LEDGER_DEBUG=false

# 默认启动命令（Web 模式）
CMD ["python", "main.py"]