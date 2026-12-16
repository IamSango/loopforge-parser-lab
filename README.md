# LoopForge Parser Lab

This repository contains the simulated e-commerce environment, parser application, and approved development fixtures used by LoopForge. Private verification and holdout evaluation assets must remain outside the repository.

## Requirements

- Python 3.12
- [uv](https://docs.astral.sh/uv/)

## Setup

```bash
uv sync --locked
```

This creates the repository-local virtual environment and installs the project with its locked development dependencies.

## Validation

```bash
uv run python --version
uv run pytest -v
uv run ruff check .
uv run ruff format --check .
git status --short
```
