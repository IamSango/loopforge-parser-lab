"""Extract one product from a baseline product page."""

from bs4 import BeautifulSoup, Tag
from pydantic import ValidationError

from parser_lab.contracts import (
    Availability,
    ExtractionFailure,
    ExtractionResult,
    ProductExtraction,
)

_AVAILABILITY = {
    "In stock": Availability.IN_STOCK,
    "Out of stock": Availability.OUT_OF_STOCK,
    "Available for preorder": Availability.PREORDER,
    "Availability unknown": Availability.UNKNOWN,
}

_OPTIONAL_FIELDS = (
    ("price", ".product-pricing .current-price"),
    ("original_price", ".product-pricing .original-price"),
    ("currency", ".product-pricing .currency"),
    ("seller", ".merchant .seller-name"),
    ("rating", ".product-rating .rating-value"),
)


def _missing(field: str) -> ExtractionFailure:
    return ExtractionFailure(
        error_code="missing_mandatory_field", field=field, message=f"Missing or empty {field}."
    )


def _ambiguous(field: str) -> ExtractionFailure:
    return ExtractionFailure(
        error_code="ambiguous_mandatory_field",
        field=field,
        message=f"Multiple sources for {field}.",
    )


def _invalid(field: str | None, message: str) -> ExtractionFailure:
    return ExtractionFailure(error_code="invalid_extraction", field=field, message=message)


def _required_text(article: Tag, selector: str, field: str) -> str | ExtractionFailure:
    nodes = article.select(selector, limit=2)
    if len(nodes) > 1:
        return _ambiguous(field)
    text = nodes[0].get_text().strip() if nodes else ""
    return text or _missing(field)


def _duplicate_attribute(attrs: dict, key: str, value: str) -> None:
    # Beautiful Soup normally keeps only the last attribute. Retain ID ambiguity on its tag.
    attrs[key] = [attrs[key], value] if key == "data-product-id" else value


def parse_product(html: str) -> ExtractionResult:
    """Parse one baseline product or return a diagnostic for invalid source data."""
    if not isinstance(html, str):
        raise TypeError("html must be a string")
    # Keep whitespace-only runs between inline formatting tags in product names.
    soup = BeautifulSoup(
        html,
        "html.parser",
        preserve_whitespace_tags={"pre", "textarea", "h1"},
        on_duplicate_attribute=_duplicate_attribute,
    )
    articles = soup.select("article.product-detail", limit=2)
    if not articles:
        return _missing("product_id")
    if len(articles) > 1:
        return _ambiguous("product_id")
    article = articles[0]
    identifier = article.get("data-product-id")
    if isinstance(identifier, list):
        return _ambiguous("product_id")
    if not isinstance(identifier, str) or not identifier.strip():
        return _missing("product_id")
    name = _required_text(article, "h1.product-title", "product_name")
    if isinstance(name, ExtractionFailure):
        return name
    label = _required_text(article, ".availability", "availability")
    if isinstance(label, ExtractionFailure):
        return label
    if label not in _AVAILABILITY:
        return _invalid("availability", "Unsupported availability label.")

    values: dict[str, str | None] = {
        "product_id": identifier,
        "product_name": name,
        "availability": _AVAILABILITY[label],
    }
    for field, selector in _OPTIONAL_FIELDS:
        nodes = article.select(selector, limit=2)
        if len(nodes) > 1:
            return _invalid(field, f"Multiple sources for {field}.")
        text = nodes[0].get_text().strip() if nodes else None
        if text == "":
            return _invalid(field, f"Empty {field}.")
        values[field] = text
    try:
        return ProductExtraction.model_validate(values)
    except ValidationError as exc:
        location = exc.errors(include_input=False)[0]["loc"]
        field = location[0] if location and isinstance(location[0], str) else None
        return _invalid(field, "Extracted values violate the product contract.")
