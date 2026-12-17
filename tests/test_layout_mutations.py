from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from parser_lab.contracts import ExtractionFailure, ProductExtraction
from parser_lab.layout_mutations import LayoutMutation, mutate_layout
from parser_lab.parser import parse_product

BASELINE = Path(__file__).resolve().parents[1] / "fixtures/development/baseline-000001.html"
SYNTHETIC = """
<aside><span class="current-price">42</span></aside>
<article class="product-detail" data-product-id="tea-X">
  <h1 class="product-title featured">Thé &amp; &lt;Mint&gt;</h1>
  <div class="product-pricing">
    <span class="current-price sale">1.00000000000000001</span>
    <del class="original-price old">1.00000000000000002</del>
    <span class="currency">GBP</span>
  </div>
  <p class="availability">Out of stock</p>
</article>
"""
TITLE = LayoutMutation.RENAME_PRODUCT_TITLE
PRICE = LayoutMutation.RENAME_CURRENT_PRICE
DISCOUNT = LayoutMutation.MISLEADING_DISCOUNT


@pytest.mark.parametrize("mutation", list(LayoutMutation))
@pytest.mark.parametrize(
    "html, expected",
    [
        (
            BASELINE.read_text(encoding="utf-8"),
            dict(
                product_id="000001",
                product_name="Wireless Headphones",
                price="79.90",
                original_price="99.90",
                currency="EUR",
                availability="in_stock",
                seller="Example Electronics",
                rating="4.75",
            ),
        ),
        (
            SYNTHETIC,
            dict(
                product_id="tea-X",
                product_name="Thé & <Mint>",
                price="1.00000000000000001",
                original_price="1.00000000000000002",
                currency="GBP",
                availability="out_of_stock",
                seller=None,
                rating=None,
            ),
        ),
    ],
    ids=["baseline", "synthetic"],
)
def test_incident(html, expected, mutation):
    source = html.encode("utf-8")
    assert parse_product(html) == ProductExtraction(**expected)
    changed = mutate_layout(html, mutation)
    assert changed != html
    assert changed == mutate_layout(html, mutation)
    assert html.encode("utf-8") == source
    with pytest.raises(ValueError):
        mutate_layout(changed, mutation)

    # Compare the complete DOM against the intended class-only edits.
    wanted = BeautifulSoup(html, "html.parser")
    article = wanted.select_one("article.product-detail")
    if mutation == TITLE:
        article.select_one("h1")["class"][0] = "listing-title"
    else:
        article.select_one(".current-price")["class"][0] = "selling-price"
        if mutation == DISCOUNT:
            article.select_one("del")["class"][0] = "current-price"
    assert BeautifulSoup(changed, "html.parser") == wanted
    if html == SYNTHETIC:
        assert "Thé &amp; &lt;Mint&gt;" in changed

    result = parse_product(changed)
    if mutation == TITLE:
        assert isinstance(result, ExtractionFailure)
        assert (result.error_code, result.field) == ("missing_mandatory_field", "product_name")
    else:
        assert isinstance(result, ProductExtraction)
        prices = (
            {"price": None}
            if mutation == PRICE
            else {"price": expected["original_price"], "original_price": None}
        )
        assert result.model_dump(mode="json") == expected | prices


@pytest.mark.parametrize("mutation", list(LayoutMutation))
@pytest.mark.parametrize("html", ["", SYNTHETIC * 2])
def test_requires_one_product(html, mutation):
    with pytest.raises(ValueError):
        mutate_layout(html, mutation)


@pytest.mark.parametrize(
    "mutation, old, new",
    [
        (TITLE, "product-title", "absent"),
        (TITLE, "Thé &amp; &lt;Mint&gt;", " "),
        (TITLE, "</h1>", '</h1><h1 class="product-title">Other</h1>'),
        (TITLE, "featured", "listing-title"),
        (PRICE, "current-price sale", "absent"),
        (PRICE, "1.00000000000000001", ""),
        (PRICE, "1.00000000000000001", "1 <b>2</b>"),
        (PRICE, "</div>", '</div><div class="product-pricing"></div>'),
        (PRICE, "current-price sale", "current-price current-price"),
        (PRICE, "current-price sale", "current-price original-price"),
        (PRICE, "</div>", '<i class="current-price">3</i></div>'),
        (PRICE, "</div>", '<i class="selling-price">3</i></div>'),
        (DISCOUNT, "original-price", "absent"),
        (DISCOUNT, "</div>", '<del class="original-price">3</del></div>'),
        (DISCOUNT, "del", "b"),
        (DISCOUNT, "1.00000000000000002", "1.00000000000000001"),
        (DISCOUNT, "1.00000000000000002", "0.99"),
        (DISCOUNT, "1.00000000000000002", "NaN"),
        (DISCOUNT, "1.00000000000000001", "-1"),
        (DISCOUNT, "sale", "selling-price"),
    ],
)
def test_rejects_unsuitable_layout(mutation, old, new):
    with pytest.raises(ValueError):
        mutate_layout(SYNTHETIC.replace(old, new), mutation)


@pytest.mark.parametrize("mutation", [PRICE, DISCOUNT])
@pytest.mark.parametrize(
    "prices",
    [
        '<del class="original-price">9<span class="current-price">1</span></del>',
        '<span class="current-price">1<b><del class="original-price">9</del></b></span>',
        '<span class="current-price original-price">1</span>',
    ],
    ids=["selling-inside-original", "original-inside-selling", "shared-element"],
)
def test_rejects_overlapping_prices(prices, mutation):
    html = f'<article class="product-detail"><div class="product-pricing">{prices}</div></article>'
    with pytest.raises(ValueError):
        mutate_layout(html, mutation)


def test_unknown_mutation():
    with pytest.raises(ValueError):
        mutate_layout(SYNTHETIC, "unknown")
