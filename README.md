# lfm3-kit

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![llama.cpp](https://img.shields.io/badge/Backend-llama.cpp-orange.svg)](https://github.com/ggml-org/llama.cpp)

Single-source toolkit for building grounded **2B-parameter local LLM tutors** (`llama.cpp`) paired with **deterministic external RAG** and automated evaluation benchmarks.

Instead of letting a small 2B model orchestrate multi-step retrieval or improvise citations, `lfm3-kit` moves retrieval, similarity gating, and citation verification outside the model so the 2B model only synthesizes answers from verified context.

## Key Engineering Ideas

- **Deterministic RAG outside the model (`scripts/tutor.py`):** Retrieval runs in Python before the LLM call. If no chunk meets the similarity threshold (`LFM3_MIN_SIM`, default `0.45`), the script returns a deterministic refusal without invoking generation—eliminating fabricated citations.
- **Two-pass metadata gate:** General queries use standard top-k semantic retrieval; metadata queries (author, publisher, year) trigger a targeted second-pass query using the document title so front-matter chunks are not drowned out by body chunks.
- **Taming 2B tool-calling & reasoning loops:**
  - Disabling reasoning tokens (`--reasoning off`) prevents multi-minute reasoning loops and citation hallucination on 2B models.
  - Low sampling temperature (`--temp 0.1` for tool selection, `0.0` for Q&A) stabilizes tool-call emission.
  - Replacing bloated default system prompts with a compact, abstract contract prevents context dilution.
- **Variant generator (`novo-projeto.sh`):** Scaffolds domain-specific tutor workspaces from shared templates (`templates/`), keeping runtime scripts (`tutor.py`, `bench.py`) in one place.

## Architecture

```mermaid
flowchart LR
    Q["User Query / MCQ"] --> RAG["External RAG CLI\n(Top-k + Metadata Pass)"]
    RAG --> Gate{"Similarity >= LFM3_MIN_SIM?"}
    Gate -- No --> Refusal["Deterministic Refusal\n(Zero Hallucinated Citations)"]
    Gate -- Yes --> LLM["Local 2B LLM (llama.cpp)\n--reasoning off · --temp 0.0/0.1"]
    LLM --> Out["Grounded Answer + Citations"]
```

## Repository Structure

```text
lfm3-kit/
├── novo-projeto.sh          # Scaffolds a new domain-specific tutor variant
├── scripts/
│   ├── tutor.py             # Deterministic RAG + llama-server client (Q&A, MCQ, mock exam)
│   └── bench.py             # Automated MCQ benchmark runner
└── templates/
    ├── AGENTS.md.template   # Variant documentation template
    ├── omp-lfm3.sh          # Minimal-context agent launcher
    ├── omp-assistente.sh    # Assistant launcher wrapper
    ├── profile-config.yml   # Isolated profile config (memory disabled)
    └── profile-models.yml   # Local OpenAI-compatible llama.cpp endpoint config
```

## Prerequisites

- A local OpenAI-compatible `llama-server` (`llama.cpp`) running on `http://127.0.0.1:8086` (override via `LFM3_BASE`) with `--reasoning off` and `--temp 0.1`.
- An external RAG CLI/index returning document chunks and similarity scores.

## Usage

### Create a new tutor variant

```bash
./novo-projeto.sh <target-project-dir> <doc_id[,doc_id2]> "<Topic>" [code]
```

### Query the tutor directly

```bash
# Grounded Q&A with page citations
python3 scripts/tutor.py duvida "Explain the main concept"

# Multiple-choice question evaluation
python3 scripts/tutor.py mcq - <<'EOF'
Question text and options...
EOF
```

### Run the MCQ benchmark

```bash
python3 scripts/bench.py <questions.md> <answer-key> --think 0
```

## License

MIT — see [LICENSE](LICENSE).
