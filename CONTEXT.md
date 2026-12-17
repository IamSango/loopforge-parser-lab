# Parser Lab — Development Context

One job: provide the target parser application and approved development HTML for the repair loop. It is not the trusted verifier.

| Responsibility | Source / evidence |
|---|---|
| PRODUCT-EXTRACTION v1.0, success/failure models (LF-008) | [contracts.py](src/parser_lab/contracts.py), [contract tests](tests/test_contracts.py) |
| Deterministic baseline HTML parsing (LF-011) | [parser.py](src/parser_lab/parser.py), [parser tests](tests/test_parser.py) |
| Baseline development inputs (LF-010) | [fixtures/development/](fixtures/development/) |
| In-memory layout mutations (LF-012) | [helper](src/parser_lab/layout_mutations.py), [incident tests](tests/test_layout_mutations.py), [reproduction](README.md#development-layout-mutations) |
| Setup and validation | [README](README.md), [pyproject.toml](pyproject.toml) |

## Work contract

Inputs: assigned task, relevant contract/source/tests and approved development HTML. Never read or import the trusted catalogue, protected verification data or expected holdout outputs. The operational parser uses supplied HTML alone. Development mutations demonstrate a missing mandatory field, silent omission and wrong price. They provide no independent verification.

Outputs: scoped parser code/tests and approved synthetic fixtures only. No protected data or experiment artifacts. See repository AGENTS.md for constraints.

## Check

Run the approved parser-lab validation commands (README); report results in the workspace. Update this context map if a new component is implemented or responsibilities change.
