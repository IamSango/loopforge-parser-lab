# LoopForge Parser Lab — Repository Instructions

Read [CONTEXT.md](CONTEXT.md) for source and fixture routing. This repository owns the parser and approved development inputs; orchestration and trusted verification belong to the separate LoopForge engine.

When working in the assembled workspace, follow the parent AGENTS.md, shared standards/security rules and assigned task. A standalone checkout still requires explicit scope and approval.

- Never add private, protected-verification or holdout data to this repository.
- Treat generated runtime HTML, logs and outputs as temporary artifacts, not approved fixtures.
- Do not import LoopForge, access catalogue/expected evaluation records or introduce network/AI fallback in the deterministic parser without an approved design change.
- Use Python 3.12, uv, Pytest and Ruff. Do not weaken tests/security or commit/push without approval.
