# LoopForge Parser Lab

This repository contains the simulated e-commerce environment, parser application, and approved development fixtures used by LoopForge. Private verification and holdout evaluation assets must remain outside the repository.


Development routing: [AGENTS.md](AGENTS.md) and [CONTEXT.md](CONTEXT.md).
## Requirements

- Python 3.12
- [uv](https://docs.astral.sh/uv/)

## Setup

```bash
uv sync --locked
```

This creates the repository-local virtual environment and installs the project with its locked development dependencies.

## PRODUCT-EXTRACTION v1.0

`parser_lab.contracts` exposes `CONTRACT_ID` and `CONTRACT_VERSION` outside the payload.
Use `ProductExtraction.model_validate(data)` for Python or `model_validate_json(raw)` for JSON.

```python
from parser_lab.contracts import ProductExtraction

product = ProductExtraction(
    product_id="000123",
    product_name="Headphones",
    availability="in_stock",
    price="79.90",
    original_price="99.90",
    currency="eur",
    seller=None,
    rating="4.750",
)
payload = product.model_dump_json()
assert ProductExtraction.model_validate_json(payload) == product
```

All eight keys are required. Only `price`, `original_price`, `currency`, `seller` and
`rating` accept explicit nulls. Use the default dump settings to retain nulls. Models are
frozen and reject extra keys. ID, name and seller are trimmed, nonblank strings. Availability
is exactly `in_stock`, `out_of_stock`, `preorder` or `unknown`; never infer `unknown` from omission.

Prices and ratings accept finite Python `Decimal` values or plain decimal strings (ASCII digits,
optional leading minus and optional fractional part with digits). Numbers in JSON, floats,
integers and exponent strings are rejected. JSON uses fixed-point strings for all three fields,
preserving fractional zeros without rounding. Prices are nonnegative; original price must be
at least the current price when both exist. Ratings range from 0 through 5. Either price,
including zero, requires currency. Currency alone is valid. After trimming, currency must be
three ASCII letters **before** uppercasing. This checks syntax only, not ISO 4217 membership.

`ExtractionResult` is a product or an `ExtractionFailure`, e.g.
`{"error_code":"missing_mandatory_field","field":"product_id","message":"No product ID"}`.
The parser must report missing or ambiguous mandatory information using `missing_mandatory_field`
or `ambiguous_mandatory_field` with the affected ID, name or availability field. For
`invalid_extraction`, supply a known field or `null` for a record-level error. Messages must be
nonblank. Invalid model inputs raise Pydantic `ValidationError`; the parser chooses the failure.

### Verification and resource boundaries

- Local checks cover EC-001/002/005/006/008/009/014. For EC-010/011/015, the contract enforces
  null and error shapes; source evidence determines actual absence or ambiguity. EC-003/004/007/012/013
  require independent checks of price roles, displayed currency, fabrication and product/seller
  attribution. A plausible but incorrect price can pass validation.
- The trusted LoopForge evaluator must **never import candidate-controlled contract code** for
  independent verification. Trusted contract distribution and version pinning are deferred.
- A compact native `Decimal` with a huge positive or negative exponent can exhaust memory or CPU
  during fixed-point formatting. No business precision cap is imposed. Future input boundaries
  must bound payload and token sizes and reject native decimals whose estimated fixed-point length
  exceeds the output budget **before formatting**, using coefficient length and exponent.

## Baseline product parser

```python
from parser_lab.parser import parse_product

result = parse_product(html)  # Pass decoded HTML, not a filename or URL.
```

The parser uses Beautiful Soup with `html.parser` and returns `ProductExtraction` or
`ExtractionFailure`. It checks for one `article.product-detail`, then the identifier, title
and availability. Only the four baseline availability labels are supported; an unexpected
label is invalid. Optional selectors are checked in order: `price`, `original_price`,
`currency`, `seller`, `rating`. Missing optional elements become null; blank or duplicate
matches fail, even for identical duplicates. Final contract validation handles decimal text
and cross-field constraints. Non-string input raises `TypeError`; unexpected errors propagate.

Only the established baseline layout is supported. A missing selector does not prove the
information is absent from the page. Recovery of malformed HTML may misinterpret content,
and a contract-valid result does not establish semantic correctness.

## Development layout mutations

After setup, run `uv run --locked pytest -v tests/test_layout_mutations.py` from this
checkout. To inspect the incidents, run this snippet with `uv run --locked python`.

```python
from pathlib import Path
from parser_lab.layout_mutations import LayoutMutation, mutate_layout
from parser_lab.parser import parse_product

html = Path("fixtures/development/baseline-000001.html").read_text(encoding="utf-8")
print("baseline", parse_product(html))
for variant in LayoutMutation:
    print(variant.value, parse_product(mutate_layout(html, variant)))
```

The baseline sells for EUR 79.90 with EUR 99.90 crossed out. Each example starts
from that same input and changes only CSS classes within one `article.product-detail`.

| Variant | Layout change | Unchanged parser result |
|---|---|---|
| `rename_product_title` | Rename the nonempty `h1.product-title` to `.listing-title` | Explicit `missing_mandatory_field` for `product_name` |
| `rename_current_price` | Rename `span.current-price` to `.selling-price` | Success with `price=None` despite the visible 79.90 |
| `misleading_discount` | Also rename `del.original-price` to `.current-price` | Success with `price=99.90` and `original_price=None` |

Price changes require one `.product-pricing` block and a nonnegative plain decimal
selling price. The discount requires a strictly higher crossed-out amount, compared
as exact decimals from the HTML. Missing or ambiguous targets, destination class
collisions, repeated application and unknown variants raise `ValueError`.

The helper returns HTML in memory. Serialization can normalize formatting and
entity spelling. These controlled layouts preserve the displayed values and roles.
The contract allows null prices and checks price ordering only when both values
exist. It cannot tell which amount was crossed out. These development cases
demonstrate parser behavior and supply no trusted expectations for verification.

## Validation

```bash
uv run python --version
uv run pytest -v
uv run ruff check .
uv run ruff format --check .
git status --short
```
