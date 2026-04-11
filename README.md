# CODOZ AGENT v1.0.0

**Autonomous Multi-Agent AI Dataset Generation CLI**

CODOZ is a production-grade CLI tool that autonomously generates AI-ready datasets using a multi-agent pipeline.

## Quick Start

```bash
npx codoz service install
```

That's it! The CLI will guide you through dataset generation.

## Installation

### Option 1: NPX (Recommended - No Install)

```bash
npx codoz service install
npx codoz service list
npx codoz service status <jobId>
```

### Option 2: Global Install

```bash
npm install -g codoz
codoz service install
```

### Option 3: Local Development

```bash
git clone https://github.com/mailtomuthukumar-j/codoz-CLI.git
cd codoz-CLI
npm install
npm link
codoz service install
```

## Commands

### `codoz service install`
Start interactive dataset generation.

```bash
codoz service install
```

Prompts for:
- Domain(s) — comma-separated (e.g., `python, javascript, medical`)
- Output format (JSON, CSV, TXT, ALL)
- Dataset size (10-10000 records)
- Include sources (yes/no)
- Vector store ingestion (yes/no)
- Parallel execution (yes/no)

### `codoz service list`
List all generated datasets.

```bash
codoz service list
```

### `codoz service status <jobId>`
Check job status.

```bash
codoz service status abc12345
```

### `codoz service replay <jobId>`
Re-run a completed job with new parameters.

```bash
codoz service replay abc12345
```

## Features

- **Auto-discovery**: Finds data sources automatically via DuckDuckGo
- **Multi-agent Pipeline**: Planner → Discovery → Scraper → Cleaner → Classifier → Validator → Packager
- **ML Classification**: TF-IDF with keyword fallback
- **Quality Scoring**: Per-record and dataset-level validation
- **Parallel Execution**: Multi-threaded domain processing
- **Vector Storage**: ChromaDB integration for RAG/fine-tuning
- **Multiple Formats**: JSON, CSV, TXT output

## Requirements

- **Node.js**: v18.0 or higher
- **Python**: 3.10 or higher
- **RAM**: 4GB minimum (8GB recommended)
- **Disk**: 2GB for dependencies and data

## Output

Datasets are saved to:
- **Windows**: `%APPDATA%\codoz-agent\output\`
- **macOS/Linux**: `~/.codoz-agent/output/`

## Environment Variables (Optional)

| Variable | Description | Default |
|----------|-------------|---------|
| `SERPAPI_API_KEY` | Enhanced search via SerpAPI | DuckDuckGo (free) |
| `CHROMA_PATH` | ChromaDB storage path | `~/.codoz-agent/chroma` |
| `LOG_LEVEL` | Logging level | `INFO` |

## Troubleshooting

### "command not found: codoz"

```bash
npm install -g codoz
```

### "npx: command not found"

Upgrade Node.js to v18+:
```bash
# Using nvm (recommended)
nvm install 18
nvm use 18

# Or download from nodejs.org
```

### "Python not found"

Install Python 3.10+:
```bash
# Windows
winget install Python.Python.3.11

# macOS
brew install python3

# Linux
sudo apt install python3 python3-pip
```

### "Module not found" errors

```bash
npm install
pip install -r requirements.txt
```

### "Permission denied" on npm link

```bash
sudo npm link
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                      CODOZ CLI                           │
├─────────────────────────────────────────────────────────┤
│  cli.js (Entry Point)                                   │
│    └── src/commands/service.js (Commands)                │
│          └── Python Backend                              │
│                ├── core/orchestrator.py                 │
│                ├── agents/ (7 agents)                   │
│                └── tools/ (6 tools)                      │
└─────────────────────────────────────────────────────────┘
```

## License

MIT License

## Version History

- **1.0.0** — Production CLI with clean architecture, NPX support, and full pipeline

## Support

- Report issues: [GitHub Issues](https://github.com/mailtomuthukumar-j/codoz-CLI/issues)
- Documentation: [GitHub README](https://github.com/mailtomuthukumar-j/codoz-CLI#readme)
