# IRB Registration Gap Ledger

伦理审查材料与临床试验注册信息差距台账

## 项目简介

用 NLP 从伦理审查材料（知情同意书、研究方案）中抽取关键条款，与临床试验注册信息（ClinicalTrials.gov/ChiCTR）字段做完整性比对，输出差距台账供伦理办加速初审。

**核心特点**：
- 纯规则引擎，无 LLM 幻觉风险
- 支持 ClinicalTrials.gov API 和 ChiCTR 网页抓取
- 支持 Word(.docx) 和 PDF 文档解析
- CLI 和 Web 双界面

## 技术栈

- Python 3.11+
- requests + BeautifulSoup（网络请求与解析）
- python-docx + PyPDF2（文档解析）
- jieba（中文分词）
- Click（CLI）
- Flask（Web 界面）

## 安装

### 环境要求

- Python 3.11 或更高版本
- pip 包管理器

### 安装步骤

1. 克隆项目后，进入项目目录：
```bash
cd irb-registration-gap-ledger
```

2. 创建虚拟环境（推荐）：
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
.\venv\Scripts\activate  # Windows
```

3. 安装依赖：
```bash
pip install -r requirements.txt
```

4. 验证安装：
```bash
python main.py --help
```

### Docker 部署（可选）

项目支持 Docker 容器化部署，适合不想配置 Python 环境的用户。

#### 前置要求

- Docker 20.10 或更高版本
- docker-compose 2.0 或更高版本（可选）

#### 快速启动

1. 进入项目目录：
```bash
cd irb-registration-gap-ledger
```

2. 使用 docker-compose 启动：
```bash
docker-compose up -d
```

3. 访问 `http://localhost:5001` 查看 Web 界面

#### 手动构建镜像

```bash
# 构建镜像
docker build -t irb-gap-ledger .

# 运行容器
docker run -d \
  -p 5001:5001 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/logs:/app/logs \
  --name irb-gap-ledger \
  irb-gap-ledger
```

#### 配置说明

可通过环境变量或 docker-compose.yml 配置：

| 环境变量 | 说明 | 默认值 |
|----------|------|--------|
| `IRB_LEDGER_PORT` | Web 服务端口 | 5001 |
| `IRB_LEDGER_DEBUG` | 调试模式 | false |
| `HTTP_PROXY` / `HTTPS_PROXY` | HTTP/HTTPS 代理（用于 ChiCTR 爬虫） | - |
| `CTGOV_API_KEY` | ClinicalTrials.gov API Key | - |

#### 数据持久化

- `./data` 目录挂载到 `/app/data`：保留历史记录和输出文件
- `./logs` 目录挂载到 `/app/logs`：保留日志文件

#### 停止服务

```bash
# 使用 docker-compose 停止
docker-compose down

# 停止并删除数据卷
docker-compose down -v
```

#### 查看日志

```bash
# 查看容器日志
docker-compose logs -f

# 查看 web 服务日志
docker-compose logs -f web
```

## 配置

项目配置文件为 `config.json`，位于项目根目录。主要配置项说明如下：

```json
{
  "clinicaltrials_gov": {
    "api_base_url": "https://clinicaltrials.gov/api/v2/studies",
    "api_version": "v2",
    "timeout_seconds": 30,
    "max_retries": 3
  },
  "chictr": {
    "base_url": "http://www.chictr.org.cn/showproj",
    "request_interval_seconds": 2,
    "timeout_seconds": 30,
    "max_retries": 3
  },
  "comparison": {
    "sample_size_tolerance_percent": 10,
    "endpoint_similarity_threshold": 0.7,
    "eligibility_keyword_match_threshold": 0.6
  },
  "logging": {
    "level": "INFO",
    "log_dir": "logs",
    "log_file_pattern": "irb_ledger_{date}.log"
  },
  "web": {
    "default_port": 5001,
    "host": "0.0.0.0",
    "debug": false
  },
  "rate_limiting": {
    "requests_per_minute": 60
  }
}
```

**配置项说明**：

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `clinicaltrials_gov.api_base_url` | ClinicalTrials.gov API 地址 | https://clinicaltrials.gov/api/v2/studies |
| `clinicaltrials_gov.timeout_seconds` | API 请求超时时间（秒） | 30 |
| `clinicaltrials_gov.max_retries` | 最大重试次数 | 3 |
| `chictr.request_interval_seconds` | ChiCTR 爬虫请求间隔（秒） | 2 |
| `chictr.timeout_seconds` | ChiCTR 请求超时时间（秒） | 30 |
| `comparison.sample_size_tolerance_percent` | 样本量差异容忍度（%） | 10 |
| `comparison.endpoint_similarity_threshold` | 主要终点相似度阈值 | 0.7 |
| `web.default_port` | Web 服务默认端口 | 5001 |
| `web.debug` | Flask 调试模式 | false |

**环境变量覆盖**：

可通过环境变量覆盖配置文件：

| 环境变量 | 说明 |
|----------|------|
| `CTGOV_API_KEY` | ClinicalTrials.gov API Key（可选） |
| `HTTP_PROXY` / `HTTPS_PROXY` | HTTP/HTTPS 代理地址（ChiCTR 爬虫用） |
| `IRB_LEDGER_MODE` | 启动模式：web 或 cli |
| `IRB_LEDGER_HOST` | Web 服务监听地址 |
| `IRB_LEDGER_PORT` | Web 服务端口 |
| `IRB_LEDGER_DEBUG` | 调试模式：true 或 false |

## 使用方法

### CLI 模式

CLI 模式提供三种命令：单条比对、批量比对、报告生成。

#### 单条比对

**ClinicalTrials.gov 注册号（NCT 号）**：
```bash
python main.py compare --nct NCT00000001 --docx data/sample_ethics_docs/SAMPLE_protocol.docx
```

**ChiCTR 注册号**：
```bash
python main.py compare --reg-id ChiCTR20000001 --pdf data/sample_ethics_docs/SAMPLE_protocol.pdf
```

**输出格式选项**：
```bash
# 默认输出到终端（格式化表格）
python main.py compare --nct NCT00000001 --docx data/sample_ethics_docs/SAMPLE_protocol.docx

# 输出到 JSON 文件
python main.py compare --nct NCT00000001 --docx data/sample_ethics_docs/SAMPLE_protocol.docx --output-json result.json

# 输出 Markdown 格式报告
python main.py report --input-json result.json --output report.md
```

**终端输出格式说明**：

```
╔══════════════════════════════════════════════════════════════════════════════╗
║                    伦理审查材料与注册信息差距台账                            ║
╠════╦══════════════╦════════════════╦═══════════╦═══════════╦════════════════════╣
║ 序号 ║   注册号    ║   差距类型     ║  注册值   ║  材料值   ║     差异描述      ║
╠════╬══════════════╬════════════════╬═══════════╬═══════════╬════════════════════╣
║  1  ║ NCT00000001 ║ 样本量差异     ║   180    ║   200    ║ 注册180 vs 材料200 ║
║  2  ║ NCT00000001 ║ 主要终点不一致 ║    OS    ║   PFS    ║ 终点描述存在差异  ║
╚════╩══════════════╩════════════════╩═══════════╩═══════════╩════════════════════╝

统计摘要：
  总差距数：2
  按类型：样本量差异(1) | 主要终点不一致(1) | 入排标准缺失(0)
  按严重程度：高(1) | 中(1) | 低(0)
```

**JSON 输出格式**：

```json
{
  "reg_id": "NCT00000001",
  "gaps": [
    {
      "seq": 1,
      "gap_type": "样本量差异",
      "reg_value": "180",
      "doc_value": "200",
      "description": "注册180 vs 材料200，差值-20例，-10.0%",
      "severity": "高"
    },
    {
      "seq": 2,
      "gap_type": "主要终点不一致",
      "reg_value": "OS",
      "doc_value": "PFS",
      "description": "终点描述存在差异",
      "severity": "中"
    }
  ],
  "stats": {
    "total_gaps": 2,
    "by_type": {"样本量差异": 1, "主要终点不一致": 1, "入排标准缺失": 0},
    "by_severity": {"高": 1, "中": 1, "低": 0}
  }
}
```

#### 批量比对

批量比对需要准备 CSV 文件，格式如下：

```csv
nct_or_reg_id,doc_path
NCT00000001,/path/to/protocol1.docx
NCT00000002,/path/to/protocol2.pdf
ChiCTR20000001,/path/to/protocol3.docx
```

**执行批量比对**：
```bash
python main.py batch --batch-csv batch_input.csv --output-dir output/
```

**输出文件**：
- `output/summary.csv` - 所有差距汇总
- `output/report.md` - Markdown 格式汇总报告
- `output/NCT00000001.json` - 各注册号单独结果

#### 生成报告

基于已有的 JSON 结果生成报告：

```bash
# 输出到终端
python main.py report --input-json result.json

# 输出到 Markdown 文件
python main.py report --input-json result.json --output report.md --format markdown

# 输出到 CSV 文件
python main.py report --input-json result.json --output result.csv --format csv
```

#### 日志与调试

```bash
# 查看详细日志
python main.py compare --nct NCT00000001 --docx sample.docx -v

# 查看调试信息
python main.py compare --nct NCT00000001 --docx sample.docx -d

# 指定日志级别
python main.py --log-level DEBUG compare --nct NCT00000001 --docx sample.docx
```

### Web 模式

Web 模式提供图形化界面，适合非技术用户使用。

#### 启动 Web 服务

```bash
# 默认启动（端口 5001）
python main.py

# 指定端口
python main.py --port 8080

# 调试模式
python main.py --debug

# 使用环境变量
export IRB_LEDGER_PORT=8080
python main.py
```

#### 功能页面

启动后访问 `http://localhost:5001`（或指定端口）：

| 页面 | 路由 | 说明 |
|------|------|------|
| 首页 | `/` | 单条比对表单，输入注册号并上传伦理材料 |
| 批量比对 | `/batch` | 批量上传 CSV 和文件压缩包 |
| 历史记录 | `/history` | 查询历史比对结果 |
| 台账详情 | `/gap/<reg_id>` | 查看具体比对结果的详细台账 |

#### 单条比对流程

1. 访问首页 `http://localhost:5001/`
2. 选择注册源类型（ClinicalTrials.gov / ChiCTR）
3. 输入注册号（如 NCT00000001）
4. 上传伦理材料文件（.docx 或 .pdf）
5. 点击「提交比对」按钮
6. 查看比对结果和差距台账

#### 批量比对流程

1. 访问批量页面 `http://localhost:5001/batch`
2. 上传 CSV 文件（包含注册号和文件路径映射）
3. 或上传 ZIP 包（包含所有待比对文件）
4. 点击「开始批量处理」按钮
5. 查看处理进度和汇总结果

## 项目结构

```
irb-registration-gap-ledger/
├── .gitignore
├── buymeacoffee.png
├── README.md
├── requirements.txt
├── config.json
├── main.py              # 主入口（CLI/Web 双模式）
├── src/
│   ├── __init__.py
│   ├── cli.py           # Click CLI 模块
│   ├── web_app.py       # Flask Web 应用
│   ├── ctgov_client.py       # ClinicalTrials.gov API 客户端
│   ├── chictr_scraper.py     # ChiCTR 网页爬虫
│   ├── document_parser.py    # 文档解析模块
│   ├── clause_extractor.py   # NLP 条款抽取引擎
│   ├── comparison_engine.py  # 字段比对引擎
│   └── ledger_generator.py   # Ledger 生成模块
├── templates/           # Flask HTML 模板
│   ├── base.html
│   ├── index.html
│   ├── batch.html
│   ├── history.html
│   ├── gap_detail.html
│   └── error.html
├── static/
│   ├── css/style.css
│   └── js/ledger.js
├── data/
│   ├── sample_ethics_docs/   # 示例伦理材料
│   │   ├── SAMPLE_protocol.docx
│   │   ├── SAMPLE_informed_consent.docx
│   │   └── sample_reg_info.json
│   └── history.db            # SQLite 历史记录数据库
├── tests/               # 单元测试和集成测试
│   ├── test_ctgov_client.py
│   ├── test_chictr_scraper.py
│   ├── test_document_parser.py
│   ├── test_clause_extractor.py
│   ├── test_comparison_engine.py
│   └── test_integration.py
└── logs/                # 日志文件目录（如需）
```

## 示例数据

项目提供了模拟的伦理审查材料和注册信息用于测试：

- `data/sample_ethics_docs/SAMPLE_protocol.docx` - 模拟研究方案（含样本量 200 例、主要终点 OS、完整入排标准）
- `data/sample_ethics_docs/SAMPLE_informed_consent.docx` - 模拟知情同意书
- `data/sample_reg_info.json` - 对应的注册信息（ enrollment: 180，与材料 200 制造差异用于测试）

**使用示例数据验证**：

```bash
# 使用示例文件进行单条比对
python main.py compare --nct SAMPLE_NCT --docx data/sample_ethics_docs/SAMPLE_protocol.docx

# 注意：示例数据中的注册号为模拟值，实际不会请求真实 API
```

## 输出格式

### 差距类型说明

| 差距类型 | 说明 | 判定规则 |
|----------|------|----------|
| 样本量差异 | 注册信息与材料中的样本量不一致 | 差值超过配置的容忍度（默认 10%） |
| 主要终点不一致 | 主要终点/疗效指标描述不符 | 文本相似度低于阈值（默认 0.7） |
| 入排标准缺失 | 材料中有入排描述但注册信息缺失 | 关键词命中检测 |

### 严重程度说明

| 严重程度 | 条件 |
|----------|------|
| 高 | 样本量差异 ≥ 20% |
| 中 | 主要终点不一致 或 样本量差异 10%-20% |
| 低 | 入排标准缺失 |

### 台账字段说明

| 字段 | 说明 |
|------|------|
| 序号 | 差距记录编号（从 1 开始递增） |
| 注册号 | NCT 或 ChiCTR 注册号 |
| 差距类型 | 样本量差异 / 主要终点不一致 / 入排标准缺失 |
| 注册值 | 注册时的声称值 |
| 材料值 | 伦理材料中的声明值 |
| 差异描述 | 具体差异说明（含数值对比或百分比） |
| 严重程度 | 高 / 中 / 低 |

## 常见问题与错误处理

### ChiCTR 爬虫被限流或封禁

**症状**：爬虫请求返回 403 Forbidden 或连接被重置

**解决方法**：
1. 设置代理（推荐）：
```bash
export HTTP_PROXY=http://your-proxy:8080
export HTTPS_PROXY=http://your-proxy:8080
python main.py compare --reg-id ChiCTR20000001 --docx sample.docx
```

2. 增加请求间隔（修改 `config.json`）：
```json
"chictr": {
  "request_interval_seconds": 5
}
```

3. 使用 ClinicalTrials.gov 替代（推荐）

### ClinicalTrials.gov API 429 限流

**症状**：API 返回 "429 Too Many Requests"

**解决方法**：
1. 等待一段时间后重试（建议 1 分钟以上）
2. 设置 API Key（如需要）：
```bash
export CTGOV_API_KEY=your_api_key
```
3. 减少请求频率（修改 `config.json`）：
```json
"rate_limiting": {
  "requests_per_minute": 30
}
```

### ClinicalTrials.gov API 404 Not Found

**症状**：API 返回 404 错误

**可能原因**：
- NCT 号不存在或格式错误
- 研究尚未注册

**解决方法**：
1. 检查 NCT 号格式（应为 NCT 开头，如 NCT00000001）
2. 确认研究确实已在 ClinicalTrials.gov 注册
3. 尝试使用正确的 8 位数字 NCT 号（如 NCT04392756）

### 文档解析失败

**症状**：`ParseError: Failed to parse document`

**可能原因**：
- 文件格式不支持（仅支持 .docx 和 .pdf）
- 文件损坏或加密
- 文件路径错误

**解决方法**：
1. 确认文件为 .docx 或 .pdf 格式
2. 检查文件是否加密（如加密 PDF 无法解析）
3. 验证文件路径是否正确
4. 尝试用其他软件打开文件确认完整性

### 样本量/终点提取为空

**症状**：比对结果显示样本量差异为"未提取到"

**可能原因**：
- 文档中未使用标准表述
- 文档结构不符合预期格式

**解决方法**：
1. 检查文档内容是否包含标准关键词：
   - 样本量：样本量、入组、例等
   - 主要终点：主要终点、主要疗效指标等
2. 确认文档内容为中文或中英文混合
3. 可手动在文档中搜索对应表述验证

### Web 服务无法启动

**症状**：`Address already in use` 或端口被占用

**解决方法**：
1. 使用其他端口：
```bash
python main.py --port 8080
```

2. 检查端口占用：
```bash
# Windows
netstat -ano | findstr :5001

# 结束占用进程后重试
```

3. 使用环境变量：
```bash
export IRB_LEDGER_PORT=8080
python main.py
```

### 内存或数据库问题

**症状**：历史记录查询失败或数据库错误

**解决方法**：
1. 检查 `data/history.db` 是否存在且可写
2. 删除旧数据库重新初始化：
```bash
rm data/history.db
python main.py  # 会自动重建数据库
```

## 验证安装

安装完成后，可通过以下命令验证项目是否正常工作：

```bash
# 1. 验证 CLI 可用
python main.py --help

# 2. 验证所有模块导入正常
python -c "from src import ctgov_client, chictr_scraper, document_parser, clause_extractor, comparison_engine, ledger_generator; print('All modules OK')"

# 3. 运行测试套件
pytest tests/ -v

# 4. 验证 Web 服务可启动
python main.py --mode web &
# 访问 http://localhost:5001 确认可访问
```

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
