from pathlib import Path

import pytest

from parser_lab.contracts import ExtractionFailure, ProductExtraction
from parser_lab.parser import parse_product

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "development"


@pytest.mark.parametrize(
    "identifier,name,price,original,currency,status,seller,rating",
    [
        (
            "000001",
            "Wireless Headphones",
            "79.90",
            "99.90",
            "EUR",
            "in_stock",
            "Example Electronics",
            "4.75",
        ),
        ("000002", "Compact Keyboard", "45.00", None, "USD", "in_stock", "Desk Works", "4.2"),
        (
            "000003",
            "27-inch Monitor",
            "32000",
            None,
            "JPY",
            "out_of_stock",
            "Example Electronics",
            "4.0",
        ),
        ("000004", "Pocket Recorder", "89.95", None, "GBP", "preorder", "Sound Bench", None),
        ("000005", "Travel Adapter", "18.50", None, "EUR", "unknown", "Cable Corner", "3.8"),
        (
            "000006",
            "Digital Wallpaper Pack",
            "0.00",
            "2.99",
            "USD",
            "in_stock",
            "Pixel Loft",
            "4.5",
        ),
        ("000007", "Custom Desk Frame", None, None, None, "preorder", "Desk Works", None),
        ("000008", "Braided Charging Cable", "7.99", None, "GBP", "in_stock", None, None),
        ("000009", "Folding Laptop Stand", "15.00", "15.00", "EUR", "in_stock", "Desk Works", "0"),
        (
            "000010",
            "Cloud Storage Unit",
            "0.0123456789012345678900",
            None,
            "USD",
            "in_stock",
            "Pixel Loft",
            "5",
        ),
    ],
)
def test_baseline(identifier, name, price, original, currency, status, seller, rating):
    html = (FIXTURES / f"baseline-{identifier}.html").read_text(encoding="utf-8")
    result = parse_product(html)
    assert isinstance(result, ProductExtraction)
    assert result.model_dump(mode="json") == {
        "product_id": identifier,
        "product_name": name,
        "price": price,
        "original_price": original,
        "currency": currency,
        "availability": status,
        "seller": seller,
        "rating": rating,
    }


TITLE = '<h1 class="product-title">Tea</h1>'
STATUS = '<p class="availability">In stock</p>'


def page(extra="", *, identifier="00Z-9", title=TITLE, status=STATUS):
    return (
        f'<article class="product-detail" data-product-id="{identifier}">'
        f"{title}{status}{extra}</article>"
    )


def pricing(content):
    return f'<div class="product-pricing">{content}</div>'


def test_unseen_nested_text_and_entities():
    html = page(
        '<p class="merchant"><span class="seller-name"> A &amp;amp; B </span></p>',
        identifier=" 00Z&amp;9 ",
        title='<h1 class="product-title"> Café <b>雪</b>  <i>Édi</i>tion &lt;S&gt; </h1>',
    )
    result = parse_product(html)
    assert result.model_dump(mode="json") == {
        "product_id": "00Z&9",
        "product_name": "Café 雪  Édition <S>",
        "seller": "A &amp; B",
        "price": None,
        "original_price": None,
        "currency": None,
        "rating": None,
        "availability": "in_stock",
    }


@pytest.mark.parametrize("amount", [None, "12.340", "0.000000000000000123450"])
def test_same_identifier_different_content_and_scope(amount):
    outside = TITLE + STATUS + pricing('<span class="current-price">999</span>')
    original = f'<del class="original-price"> {amount} </del>' if amount else ""
    html = outside + page(pricing(original + '<span class="currency"> cad </span>'))
    result = parse_product(html)
    assert result == parse_product(html)
    assert result.product_id == "00Z-9"
    assert result.price is None
    assert result.model_dump(mode="json")["original_price"] == amount
    assert result.currency == "CAD"


def assert_failure(html, code, field):
    result = parse_product(html)
    assert isinstance(result, ExtractionFailure)
    assert (result.error_code, result.field) == (code, field)
    assert result == parse_product(html)


@pytest.mark.parametrize(
    ("html", "field"),
    [
        ("", "product_id"),
        (TITLE + STATUS, "product_id"),
        (page().replace(' data-product-id="00Z-9"', ""), "product_id"),
        (page(identifier="  ", title=""), "product_id"),
        (page(title="", status=""), "product_name"),
        (page(title=TITLE.replace("Tea", " ")), "product_name"),
        (page(status=""), "availability"),
        (page(status=STATUS.replace("In stock", " ")), "availability"),
        (
            '<article class="product-detail" data-product-id="X"><h1 class="product-title">Tea',
            "availability",
        ),
    ],
)
def test_missing(html, field):
    assert_failure(html, "missing_mandatory_field", field)


@pytest.mark.parametrize(
    ("html", "field"),
    [
        (page() + page(identifier="Q"), "product_id"),
        (page(page()), "product_id"),
        (page(title=TITLE * 2), "product_name"),
        (page(title=TITLE + TITLE.replace("Tea", "Coffee")), "product_name"),
        (page(status=STATUS * 2), "availability"),
        (page(status=STATUS + STATUS.replace("In stock", "Out of stock")), "availability"),
    ],
)
def test_ambiguous(html, field):
    assert_failure(html, "ambiguous_mandatory_field", field)


def test_duplicate_identifier_attribute():
    html = page().replace("data-product-id=", 'data-product-id="other" data-product-id=')
    assert_failure(html, "ambiguous_mandatory_field", "product_id")


def test_recoverable_missing_end_tags():
    assert parse_product(page().removesuffix("</p></article>")) == parse_product(page())


def test_unrecognized_availability_is_not_unknown():
    assert_failure(
        page(status=STATUS.replace("In stock", "Sold soon")), "invalid_extraction", "availability"
    )


@pytest.mark.parametrize("second", ["3", "4"])
def test_duplicate_optional(second):
    html = page(
        pricing(f'<span class="current-price">3</span><span class="current-price">{second}</span>')
    )
    assert_failure(html, "invalid_extraction", "price")


BLANKS = [
    ("price", pricing('<span class="current-price"> </span>')),
    ("original_price", pricing('<del class="original-price"></del>')),
    ("currency", pricing('<span class="currency"></span>')),
    ("seller", '<p class="merchant"><span class="seller-name"></span></p>'),
    ("rating", '<p class="product-rating"><span class="rating-value"></span></p>'),
]


@pytest.mark.parametrize("index", range(len(BLANKS)))
def test_blank_optional_precedence_independent_of_dom_order(index):
    html = page("".join(tag for _, tag in reversed(BLANKS[index:])))
    assert_failure(html, "invalid_extraction", BLANKS[index][0])


@pytest.mark.parametrize(
    ("current", "original", "currency", "field"),
    [
        ("-1", None, "USD", "price"),
        ("1e2", None, "USD", "price"),
        ("NaN", "Infinity", "USD", "price"),
        (None, "Infinity", "USD", "original_price"),
        ("1", None, "US1", "currency"),
        ("0", None, None, None),
        (None, "0", None, None),
        ("12.01", "12.00", "GBP", None),
    ],
)
def test_invalid_pricing(current, original, currency, field):
    content = ""
    if original is not None:
        content += f'<del class="original-price">{original}</del>'
    if current is not None:
        content += f'<span class="current-price">{current}</span>'
    if currency is not None:
        content += f'<span class="currency">{currency}</span>'
    assert_failure(page(pricing(content)), "invalid_extraction", field)


@pytest.mark.parametrize("value", ["-0.01", "5.01", "bad"])
def test_invalid_rating(value):
    html = page(f'<p class="product-rating"><span class="rating-value">{value}</span></p>')
    assert_failure(html, "invalid_extraction", "rating")


def test_bytes_are_caller_error():
    with pytest.raises(TypeError):
        parse_product(page().encode())


def test_unexpected_validation_error_propagates(monkeypatch):
    def broken(data):
        raise RuntimeError("programming error")

    monkeypatch.setattr(ProductExtraction, "model_validate", broken)
    with pytest.raises(RuntimeError, match="programming error"):
        parse_product(page())
