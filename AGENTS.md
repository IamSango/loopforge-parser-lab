# LoopForge Parser Lab — Repository Instructions

These instructions supplement the workspace-level `AGENTS.md`.

## Scope and layout

- `src/parser_lab/`: simulated website and parser application.
- `tests/`: automated tests.
- `fixtures/development/`: approved, non-sensitive development fixtures only.
- Keep automation orchestration and trusted verification in the sibling LoopForge repository.

## Fixture boundary

- Never add private, protected-verification, or holdout evaluation assets to this repository.
- Treat runtime-generated HTML, logs, and execution output as temporary artifacts rather than fixtures.
