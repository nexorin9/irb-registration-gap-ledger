# IRB Registration Gap Ledger

Ethics Review Materials vs. Clinical Trial Registration Information Gap Ledger

## Project Overview

Uses NLP to extract key clauses from ethics review materials (informed consent forms, research protocols), compare completeness against clinical trial registration information (ClinicalTrials.gov/ChiCTR) fields, and output a gap ledger to help ethics committees accelerate initial review.

**Core Features**:
- Pure rule engine, no LLM hallucination risk
- Supports ClinicalTrials.gov API and ChiCTR web scraping
- Supports Word (.docx) and PDF document parsing
- CLI and Web dual interface

## Tech Stack

- Python 3.11+
- requests + BeautifulSoup (network requests and parsing)
- python-docx + PyPDF2 (document parsing)
- jieba (Chinese word segmentation)
- Click (CLI)
- Flask (Web interface)

## Installation

### Requirements

- Python 3.11 or higher
- pip package manager

### Installation Steps

1. After cloning the project, enter the project directory:
```bash
cd irb-registration-gap-ledger
```

2. Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
.\venv\Scripts\activate  # Windows
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Verify installation:
```bash
python main.py --help
```

### Docker Deployment (Optional)

The project supports Docker containerized deployment, suitable for users who don't want to configure a Python environment.

#### Prerequisites

- Docker 20.10 or higher
- docker-compose 2.0 or higher (optional)

#### Quick Start

1. Enter the project directory:
```bash
cd irb-registration-gap-ledger
```

2. Start with docker-compose:
```bash
docker-compose up -d
```

3. Access `http://localhost:5001` to view the Web interface

#### Manual Image Build

```bash
# Build image
docker build -t irb-gap-ledger .

# Run container
docker run -d \
  -p 5001:5001 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/logs:/app/logs \
  --name irb-gap-ledger \
  irb-gap-ledger
```

#### Configuration

Can be configured via environment variables or docker-compose.yml:

| Environment Variable | Description | Default Value |
|---------------------|-------------|---------------|
| `IRB_LEDGER_PORT` | Web service port | 5001 |
| `IRB_LEDGER_DEBUG` | Debug mode | false |
| `HTTP_PROXY` / `HTTPS_PROXY` | HTTP/HTTPS proxy (for ChiCTR scraper) | - |
| `CTGOV_API_KEY` | ClinicalTrials.gov API Key | - |

#### Data Persistence

- `./data` mounted to `/app/data`: preserves history and output files
- `./logs` mounted to `/app/logs`: preserves log files

#### Stopping Services

```bash
# Stop using docker-compose
docker-compose down

# Stop and remove data volumes
docker-compose down -v
```

#### Viewing Logs

```bash
# View container logs
docker-compose logs -f

# View web service logs
docker-compose logs -f web
```

## Configuration

The project configuration file is `config.json`, located in the project root directory. Main configuration items are explained below:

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

**Configuration Item Details**:

| Config Item | Description | Default Value |
|-------------|-------------|---------------|
| `clinicaltrials_gov.api_base_url` | ClinicalTrials.gov API address | https://clinicaltrials.gov/api/v2/studies |
| `clinicaltrials_gov.timeout_seconds` | API request timeout (seconds) | 30 |
| `clinicaltrials_gov.max_retries` | Maximum retry attempts | 3 |
| `chictr.request_interval_seconds` | ChiCTR scraper request interval (seconds) | 2 |
| `chictr.timeout_seconds` | ChiCTR request timeout (seconds) | 30 |
| `comparison.sample_size_tolerance_percent` | Sample size difference tolerance (%) | 10 |
| `comparison.endpoint_similarity_threshold` | Primary endpoint similarity threshold | 0.7 |
| `web.default_port` | Web service default port | 5001 |
| `web.debug` | Flask debug mode | false |

**Environment Variable Override**:

Configuration can be overridden via environment variables:

| Environment Variable | Description |
|---------------------|-------------|
| `CTGOV_API_KEY` | ClinicalTrials.gov API Key (optional) |
| `HTTP_PROXY` / `HTTPS_PROXY` | HTTP/HTTPS proxy address (for ChiCTR scraper) |
| `IRB_LEDGER_MODE` | Startup mode: web or cli |
| `IRB_LEDGER_HOST` | Web service listen address |
| `IRB_LEDGER_PORT` | Web service port |
| `IRB_LEDGER_DEBUG` | Debug mode: true or false |

## Usage

### CLI Mode

CLI mode provides three commands: single comparison, batch comparison, and report generation.

#### Single Comparison

**ClinicalTrials.gov registration number (NCT number)**:
```bash
python main.py compare --nct NCT00000001 --docx data/sample_ethics_docs/SAMPLE_protocol.docx
```

**ChiCTR registration number**:
```bash
python main.py compare --reg-id ChiCTR20000001 --pdf data/sample_ethics_docs/SAMPLE_protocol.pdf
```

**Output format options**:
```bash
# Default output to terminal (formatted table)
python main.py compare --nct NCT00000001 --docx data/sample_ethics_docs/SAMPLE_protocol.docx

# Output to JSON file
python main.py compare --nct NCT00000001 --docx data/sample_ethics_docs/SAMPLE_protocol.docx --output-json result.json

# Output Markdown format report
python main.py report --input-json result.json --output report.md
```

**Terminal output format description**:

```
╔══════════════════════════════════════════════════════════════════════════════╗
║          Ethics Review Materials vs. Registration Info Gap Ledger            ║
╠════╦══════════════╦════════════════╦═══════════╦═══════════╦════════════════════╣
║ No. ║  Registry ID ║   Gap Type    ║ Registry  ║   Doc     ║  Difference Desc  ║
╠════╬══════════════╬════════════════╬═══════════╬═══════════╬════════════════════╣
║  1  ║ NCT00000001 ║ Sample Size   ║   180    ║   200    ║ Reg 180 vs Doc 200 ║
║  2  ║ NCT00000001 ║ Endpoint Mismatch ║  OS  ║   PFS    ║ Endpoint diff     ║
╚════╩══════════════╩════════════════╩═══════════╩═══════════╩════════════════════╝

Statistics Summary:
  Total gaps: 2
  By type: Sample Size(1) | Endpoint Mismatch(1) | Eligibility Missing(0)
  By severity: High(1) | Medium(1) | Low(0)
```

**JSON output format**:

```json
{
  "reg_id": "NCT00000001",
  "gaps": [
    {
      "seq": 1,
      "gap_type": "Sample Size Difference",
      "reg_value": "180",
      "doc_value": "200",
      "description": "Reg 180 vs Doc 200, diff -20, -10.0%",
      "severity": "High"
    },
    {
      "seq": 2,
      "gap_type": "Primary Endpoint Mismatch",
      "reg_value": "OS",
      "doc_value": "PFS",
      "description": "Endpoint description differs",
      "severity": "Medium"
    }
  ],
  "stats": {
    "total_gaps": 2,
    "by_type": {"Sample Size Difference": 1, "Primary Endpoint Mismatch": 1, "Eligibility Missing": 0},
    "by_severity": {"High": 1, "Medium": 1, "Low": 0}
  }
}
```

#### Batch Comparison

Batch comparison requires preparing a CSV file with the following format:

```csv
nct_or_reg_id,doc_path
NCT00000001,/path/to/protocol1.docx
NCT00000002,/path/to/protocol2.pdf
ChiCTR20000001,/path/to/protocol3.docx
```

**Execute batch comparison**:
```bash
python main.py batch --batch-csv batch_input.csv --output-dir output/
```

**Output files**:
- `output/summary.csv` - All gaps summary
- `output/report.md` - Markdown format summary report
- `output/NCT00000001.json` - Individual results per registration ID

#### Generate Report

Generate reports from existing JSON results:

```bash
# Output to terminal
python main.py report --input-json result.json

# Output to Markdown file
python main.py report --input-json result.json --output report.md --format markdown

# Output to CSV file
python main.py report --input-json result.json --output result.csv --format csv
```

#### Logging and Debugging

```bash
# View detailed logs
python main.py compare --nct NCT00000001 --docx sample.docx -v

# View debug info
python main.py compare --nct NCT00000001 --docx sample.docx -d

# Specify log level
python main.py --log-level DEBUG compare --nct NCT00000001 --docx sample.docx
```

### Web Mode

Web mode provides a graphical interface, suitable for non-technical users.

#### Start Web Service

```bash
# Default start (port 5001)
python main.py

# Specify port
python main.py --port 8080

# Debug mode
python main.py --debug

# Using environment variables
export IRB_LEDGER_PORT=8080
python main.py
```

#### Feature Pages

After starting, access `http://localhost:5001` (or specified port):

| Page | Route | Description |
|------|-------|-------------|
| Home | `/` | Single comparison form, enter registration ID and upload ethics materials |
| Batch Comparison | `/batch` | Batch upload CSV and file archive |
| History | `/history` | Query historical comparison results |
| Ledger Detail | `/gap/<reg_id>` | View detailed ledger of specific comparison results |

#### Single Comparison Flow

1. Access home page `http://localhost:5001/`
2. Select registration source type (ClinicalTrials.gov / ChiCTR)
3. Enter registration ID (e.g., NCT00000001)
4. Upload ethics material file (.docx or .pdf)
5. Click "Submit Comparison" button
6. View comparison results and gap ledger

#### Batch Comparison Flow

1. Access batch page `http://localhost:5001/batch`
2. Upload CSV file (containing registration ID and file path mapping)
3. Or upload ZIP package (containing all files to compare)
4. Click "Start Batch Processing" button
5. View processing progress and summary results

## Project Structure

```
irb-registration-gap-ledger/
├── .gitignore
├── buymeacoffee.png
├── README.md
├── README_EN.md
├── requirements.txt
├── config.json
├── main.py              # Main entry (CLI/Web dual mode)
├── src/
│   ├── __init__.py
│   ├── cli.py           # Click CLI module
│   ├── web_app.py       # Flask Web application
│   ├── ctgov_client.py       # ClinicalTrials.gov API client
│   ├── chictr_scraper.py     # ChiCTR web scraper
│   ├── document_parser.py    # Document parsing module
│   ├── clause_extractor.py   # NLP clause extraction engine
│   ├── comparison_engine.py  # Field comparison engine
│   └── ledger_generator.py   # Ledger generation module
├── templates/           # Flask HTML templates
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
│   ├── sample_ethics_docs/   # Sample ethics materials
│   │   ├── SAMPLE_protocol.docx
│   │   ├── SAMPLE_informed_consent.docx
│   │   └── sample_reg_info.json
│   └── history.db            # SQLite history database
├── tests/               # Unit tests and integration tests
│   ├── test_ctgov_client.py
│   ├── test_chictr_scraper.py
│   ├── test_document_parser.py
│   ├── test_clause_extractor.py
│   ├── test_comparison_engine.py
│   └── test_integration.py
└── logs/                # Log files directory (if needed)
```

## Sample Data

The project provides simulated ethics review materials and registration information for testing:

- `data/sample_ethics_docs/SAMPLE_protocol.docx` - Simulated research protocol (with sample size 200, primary endpoint OS, complete eligibility criteria)
- `data/sample_ethics_docs/SAMPLE_informed_consent.docx` - Simulated informed consent form
- `data/sample_reg_info.json` - Corresponding registration information (enrollment: 180, creating a difference from the document's 200 for testing purposes)

**Validate with sample data**:

```bash
# Single comparison with sample file
python main.py compare --nct SAMPLE_NCT --docx data/sample_ethics_docs/SAMPLE_protocol.docx

# Note: Registration IDs in sample data are mock values and won't request real APIs
```

## Output Format

### Gap Type Description

| Gap Type | Description | Decision Rules |
|-----------|-------------|----------------|
| Sample Size Difference | Sample size inconsistency between registration info and document | Difference exceeds configured tolerance (default 10%) |
| Primary Endpoint Mismatch | Primary endpoint/efficacy indicator description mismatch | Text similarity below threshold (default 0.7) |
| Eligibility Missing | Document has eligibility description but registration info is missing | Keyword hit detection |

### Severity Description

| Severity | Condition |
|----------|-----------|
| High | Sample size difference >= 20% |
| Medium | Primary endpoint mismatch or sample size difference 10%-20% |
| Low | Eligibility criteria missing |

### Ledger Field Description

| Field | Description |
|-------|-------------|
| No. | Gap record number (starting from 1, incrementing) |
| Registry ID | NCT or ChiCTR registration ID |
| Gap Type | Sample Size Difference / Primary Endpoint Mismatch / Eligibility Missing |
| Registry Value | Value claimed at registration |
| Document Value | Declared value in ethics document |
| Difference Description | Specific difference description (including numeric comparison or percentage) |
| Severity | High / Medium / Low |

## Common Issues and Error Handling

### ChiCTR Scraper Rate Limited or Blocked

**Symptoms**: Scraper requests return 403 Forbidden or connection reset

**Solutions**:
1. Set proxy (recommended):
```bash
export HTTP_PROXY=http://your-proxy:8080
export HTTPS_PROXY=http://your-proxy:8080
python main.py compare --reg-id ChiCTR20000001 --docx sample.docx
```

2. Increase request interval (modify `config.json`):
```json
"chictr": {
  "request_interval_seconds": 5
}
```

3. Use ClinicalTrials.gov instead (recommended)

### ClinicalTrials.gov API 429 Rate Limit

**Symptoms**: API returns "429 Too Many Requests"

**Solutions**:
1. Wait a while before retrying (recommended: over 1 minute)
2. Set API Key (if needed):
```bash
export CTGOV_API_KEY=your_api_key
```
3. Reduce request frequency (modify `config.json`):
```json
"rate_limiting": {
  "requests_per_minute": 30
}
```

### ClinicalTrials.gov API 404 Not Found

**Symptoms**: API returns 404 error

**Possible causes**:
- NCT number doesn't exist or format is incorrect
- Study not yet registered

**Solutions**:
1. Check NCT number format (should start with NCT, e.g., NCT00000001)
2. Confirm the study is actually registered on ClinicalTrials.gov
3. Try using correct 8-digit NCT number (e.g., NCT04392756)

### Document Parsing Failed

**Symptoms**: `ParseError: Failed to parse document`

**Possible causes**:
- Unsupported file format (only .docx and .pdf supported)
- File corrupted or encrypted
- Incorrect file path

**Solutions**:
1. Confirm file is in .docx or .pdf format
2. Check if file is encrypted (encrypted PDFs cannot be parsed)
3. Verify file path is correct
4. Try opening file in other software to confirm integrity

### Sample Size/Endpoint Extraction Empty

**Symptoms**: Comparison result shows sample size difference as "Not extracted"

**Possible causes**:
- Document doesn't use standard terminology
- Document structure doesn't match expected format

**Solutions**:
1. Check if document contains standard keywords:
   - Sample size: 样本量, 入组, 例, etc.
   - Primary endpoint: 主要终点, 主要疗效指标, etc.
2. Confirm document content is in Chinese or mixed Chinese/English
3. Manually search for corresponding terms in document to verify

### Web Service Unable to Start

**Symptoms**: `Address already in use` or port occupied

**Solutions**:
1. Use a different port:
```bash
python main.py --port 8080
```

2. Check port usage:
```bash
# Windows
netstat -ano | findstr :5001

# End the occupying process and retry
```

3. Use environment variables:
```bash
export IRB_LEDGER_PORT=8080
python main.py
```

### Memory or Database Issues

**Symptoms**: History query failed or database error

**Solutions**:
1. Check if `data/history.db` exists and is writable
2. Delete old database and reinitialize:
```bash
rm data/history.db
python main.py  # will automatically rebuild database
```

## Verify Installation

After installation, verify the project works correctly with the following commands:

```bash
# 1. Verify CLI is available
python main.py --help

# 2. Verify all module imports are normal
python -c "from src import ctgov_client, chictr_scraper, document_parser, clause_extractor, comparison_engine, ledger_generator; print('All modules OK')"

# 3. Run test suite
pytest tests/ -v

# 4. Verify Web service can start
python main.py --mode web &
# Access http://localhost:5001 to confirm it's accessible
```

## License

MIT License
