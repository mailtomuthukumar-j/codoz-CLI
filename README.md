# CODOZ CLI

Autonomous AI Dataset Generation CLI

## Quick Start

```bash
npx codoz service install
```

## Usage

```bash
# Generate a dataset
npx codoz service install
# Enter domain(s): medical, finance
# Enter size: 500

# List datasets
npx codoz service list
```

## Output

Datasets are saved to `./dataset/` folder as JSON files:
- `dataset/medical.json`
- `dataset/finance.json`

## Requirements

- Node.js 18+
- Python 3.10+
