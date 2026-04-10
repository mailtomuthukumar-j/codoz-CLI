# CODOZ AGENT v2.0.0

**Autonomous Multi-Agent AI Dataset Generation System**

CODOZ AGENT is a production-grade agentic pipeline where autonomous agents plan, discover, scrape, clean, classify, validate, and package datasets with zero hardcoded dependencies on external resources.

## What Makes CODOZ Different from v1?

| Feature | v1 (Basic) | v2 (CODOZ Agent) |
|---------|-----------|------------------|
| Data Sources | Hardcoded URLs | Auto-discovered via DuckDuckGo |
| Classification | Simple keyword matching | Keyword + TF-IDF/ML fallback |
| Quality Scoring | None | Per-record + dataset-level |
| Parallel Execution | Sequential only | True multi-threaded parallel |
| Memory | None | Persistent SQLite across runs |
| Error Recovery | Crash on failure | Self-healing with retries |
| Vector Storage | None | ChromaDB ingestion |

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        CODOZ AGENT                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────┐    ┌─────────────────────────────────────────┐   │
│  │   CLI    │───▶│           ORCHESTRATOR                   │   │
│  │  (Node)  │    │  ┌─────────────────────────────────────┐  │   │
│  └──────────┘    │  │         CORE INFRASTRUCTURE       │  │   │
│                   │  │  ┌─────────┐ ┌─────────┐ ┌─────┐ │  │   │
│                   │  │  │JobQueue │ │Memory   │ │Bus  │ │  │   │
│                   │  │  │(SQLite) │ │(SQLite) │ │Pub/ │ │  │   │
│                   │  │  └─────────┘ └─────────┘ │Sub  │ │  │   │
│                   │  │                        └─────┘ │  │   │
│                   │  │  ┌─────────────────────────┐   │  │   │
│                   │  │  │    TOOL REGISTRY        │   │  │   │
│                   │  │  └─────────────────────────┘   │  │   │
│                   │  └───────────────────────────────┘  │   │
│                   │                                       │   │
│                   │  ┌─────┐ ┌─────┐ ┌──────┐ ┌──────┐  │   │
│                   │  │Plann│ │Disc │ │Scrap │ │Clean │  │   │
│                   │  │er   │ │very │ │er    │ │er    │  │   │
│                   │  └──┬──┘ └──┬──┘ └──┬───┘ └──┬───┘  │   │
│                   │     │     │       │        │       │   │
│                   │  ┌──┴──┐ ┌─┴──┐ ┌──┴───┐ ┌──┴───┐  │   │
│                   │  │Class│ │Vali│ │Pack  │ │Tools │  │   │
│                   │  │ify  │ │dator│ │ager  │ │      │  │   │
│                   │  └─────┘ └────┘ └──────┘ └──────┘  │   │
│                   └─────────────────────────────────────┘   │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                         TOOLS                              │  │
│  │  ┌──────────┐ ┌──────────┐ ┌─────────┐ ┌──────────────┐   │  │
│  │  │Web Search│ │Web Scraper│ │Cleaner │ │Vector Store  │   │  │
│  │  │(DuckDuck │ │(requests │ │        │ │  (ChromaDB)  │   │  │
│  │  │ Go)      │ │ + BS4)   │ │        │ │              │   │  │
│  │  └──────────┘ └──────────┘ └─────────┘ └──────────────┘   │  │
│  │  ┌──────────┐ ┌──────────┐                                   │  │
│  │  │Embedder  │ │Classifier│                                   │  │
│  │  │(sentence │ │(TF-IDF + │                                   │  │
│  │  │ trans)   │ │ cosine) │                                   │  │
│  │  └──────────┘ └──────────┘                                   │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                        OUTPUT                              │  │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌────────────────┐   │  │
│  │  │  JSON   │ │   CSV   │ │   TXT   │ │ ChromaDB       │   │  │
│  │  │ output/ │ │ output/ │ │ output/ │ │ db/chroma/    │   │  │
│  │  └─────────┘ └─────────┘ └─────────┘ └────────────────┘   │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## Agent Pipeline Flow

```
User Input (domain, size, format)
         │
         ▼
┌─────────────────┐
│  Planner Agent  │ ──▶ Execution Plan
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Discovery Agent │ ──▶ Valid URLs
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Scraper Agent  │ ──▶ Raw Records
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Cleaner Agent  │ ──▶ Clean Records + Quality Scores
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│Classifier Agent │ ──▶ Categorized Records
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Validator Agent │ ──▶ Quality Score + Issues
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Packager Agent  │ ──▶ Dataset Files + Metadata
└─────────────────┘
         │
         ▼
   Final Output
```

## Prerequisites

- **Node.js**: v18.0 or higher
- **Python**: 3.10 or higher
- **RAM**: 4GB minimum (8GB recommended for embeddings)
- **Disk**: 2GB for dependencies and data

## Installation

### 1. Clone and Setup

```bash
git clone <repository-url>
cd codoz-service-installer
```

### 2. Install Node.js Dependencies

```bash
npm install
```

### 3. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 4. Link CLI (optional)

```bash
npm link
```

## Quick Start

### Interactive Installation

```bash
codoz service install
```

This will prompt you for:
1. Domain(s) — comma-separated for multi-domain
2. Output format (JSON, CSV, TXT, ALL)
3. Dataset size per domain (10-10000)
4. Include sources in dataset
5. Ingest into vector store
6. Run in parallel
7. Max parallel jobs

### List All Datasets

```bash
codoz service list
```

### Check Job Status

```bash
codoz service status <jobId>
```

### Replay a Job

```bash
codoz service replay <jobId>
```

## Output Format Guide

### JSON Format

```json
[
  {
    "id": 1,
    "topic": "Understanding Diabetes Management",
    "content": "Full text content of the record...",
    "category": "treatment",
    "confidence": 0.85,
    "quality": 0.82,
    "domain": "medical",
    "char_count": 1234,
    "word_count": 187,
    "source": "https://example.com/article"
  }
]
```

### CSV Format

| id | topic | content | category | confidence | quality | domain | char_count | word_count | source |
|----|-------|---------|----------|------------|---------|--------|------------|------------|--------|
| 1 | Topic | Content | category | 0.85 | 0.82 | medical | 1234 | 187 | url |

### TXT Format

```
[1] Topic Title
Category: treatment
Quality: 0.82
Source: https://example.com

Full text content of the record...

--------------------------------------------------------------------------------
```

## ChromaDB Integration

CODOZ automatically ingests datasets into ChromaDB when enabled. Query example:

```python
import chromadb

client = chromadb.PersistentClient(path="db/chroma")
collection = client.get_collection(name="codoz_medical")

results = collection.query(
    query_texts=["diabetes symptoms"],
    n_results=5,
    where={"category": "diagnosis"}
)

for doc, meta, dist in zip(
    results["documents"][0],
    results["metadatas"][0],
    results["distances"][0]
):
    print(f"Category: {meta['category']}")
    print(f"Quality: {meta['quality']}")
    print(f"Content: {doc[:200]}...")
    print(f"Distance: {dist}")
    print("---")
```

## Supported Domains

CODOZ works with **any domain** through autonomous discovery. Pre-configured categories include:

- Medical (diagnosis, medication, anatomy, procedures)
- Law (criminal, civil, corporate, intellectual)
- Finance (investing, banking, crypto, accounting)
- Education (curriculum, pedagogy, assessment)
- E-commerce (product, transaction, customer, shipping)
- Sports (gameplay, teams, training, statistics)
- Technology (programming, hardware, software, security)
- Science (biology, chemistry, physics, research)
- Psychology (therapy, development, mental health, cognition)
- Environment (climate, wildlife, sustainability, pollution)
- History (events, cultures, figures, periods)
- Food (recipes, nutrition, cuisine, preparation)
- Travel (destinations, planning, accommodation, activities)

## Environment Variables

No environment variables are required for basic usage. Optional variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `SERPAPI_API_KEY` | Enhanced search via SerpAPI | DuckDuckGo (free) |
| `CHROMA_PATH` | ChromaDB storage path | `db/chroma` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `MAX_SCRAPER_WORKERS` | Max concurrent scrapers | `4` |
| `SCRAPE_TIMEOUT` | Web request timeout (sec) | `12` |

## Troubleshooting

### "Module not found" errors

```bash
pip install -r requirements.txt
```

### "beautifulsoup4 not installed"

```bash
pip install beautifulsoup4 lxml
```

### ChromaDB errors

```bash
pip install chromadb
```

### Slow embedding generation

The first run downloads the sentence-transformer model (~90MB). This is cached for subsequent runs.

### Rate limiting from search

CODOZ automatically retries with exponential backoff. For higher rates, add `SERPAPI_API_KEY`.

### Database locked errors

Ensure only one instance runs at a time, or check for leftover connections.

## File Structure

```
codoz/
├── cli.js                    # Node.js CLI entry point
├── package.json               # Node dependencies
├── requirements.txt           # Python dependencies
├── .env.example               # Environment variables
│
├── agents/                    # Agent implementations
│   ├── base_agent.py          # Abstract base class
│   ├── planner_agent.py       # Execution planning
│   ├── discovery_agent.py     # Source discovery
│   ├── scraper_agent.py       # Web scraping
│   ├── cleaner_agent.py       # Data cleaning
│   ├── classifier_agent.py    # Topic classification
│   ├── validator_agent.py     # Quality validation
│   └── packager_agent.py     # Output packaging
│
├── core/                      # Core infrastructure
│   ├── orchestrator.py        # Main controller
│   ├── job_queue.py           # Async job queue
│   ├── tool_registry.py      # Tool registry
│   ├── agent_memory.py        # Persistent memory
│   └── event_bus.py           # Event system
│
├── tools/                     # Tool implementations
│   ├── web_search.py          # DuckDuckGo search
│   ├── web_scraper.py         # HTML scraping
│   ├── text_cleaner.py        # Text normalization
│   ├── classifier_tool.py     # ML classification
│   ├── embedder.py            # Sentence embeddings
│   └── vector_store.py        # ChromaDB storage
│
├── db/                        # Database storage
│   ├── codoz.db               # SQLite job database
│   └── chroma/                # ChromaDB vector store
│
├── data/                      # Raw scrape cache
├── output/                    # Generated datasets
└── logs/                      # Log files
```

## License

MIT License

## Version History

- **2.0.0** — Full agentic pipeline with autonomous discovery, ML classification, quality scoring, and vector storage
- **1.0.0** — Basic scraper with hardcoded sources
