"""Deterministic class changes for development product pages."""

import re
from decimal import Decimal
from enum import StrEnum

from bs4 import BeautifulSoup, Tag


class LayoutMutation(StrEnum):
    RENAME_PRODUCT_TITLE = "rename_product_title"
    RENAME_CURRENT_PRICE = "rename_current_price"
    MISLEADING_DISCOUNT = "misleading_discount"


def _one(parent: Tag, selector: str) -> Tag:
    matches = parent.select(selector, limit=2)
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {selector}")
    return matches[0]


def _rename(article: Tag, target: Tag, old: str, new: str) -> None:
    classes = target.get_attribute_list("class")
    if classes.count(old) != 1 or article.select_one(f".{new}") is not None:
        raise ValueError(f"Ambiguous class change from {old} to {new}")
    classes[classes.index(old)] = new
    target["class"] = classes


def _amount(tag: Tag) -> Decimal:
    text = tag.get_text().strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", text):
        raise ValueError("Expected a nonnegative plain decimal price")
    return Decimal(text)


def mutate_layout(html: str, mutation: LayoutMutation) -> str:
    """Change one baseline product layout in memory. Reject unsuitable layouts with ValueError."""
    if not isinstance(html, str):
        raise TypeError("html must be a string")
    mutation = LayoutMutation(mutation)
    soup = BeautifulSoup(html, "html.parser", preserve_whitespace_tags={"pre", "textarea", "h1"})
    article = _one(soup, "article.product-detail")
    if mutation is LayoutMutation.RENAME_PRODUCT_TITLE:
        title = _one(article, "h1.product-title")
        if not title.get_text().strip():
            raise ValueError("Expected a visible product title")
        _rename(article, title, "product-title", "listing-title")
    else:
        pricing = _one(article, ".product-pricing")
        current = _one(pricing, ".current-price")
        if current.name != "span" or pricing.select_one(
            ".current-price.original-price, .original-price .current-price, "
            ".current-price .original-price"
        ):
            raise ValueError("Expected a distinct selling price in a span")
        selling = _amount(current)
        _rename(article, current, "current-price", "selling-price")
        if mutation is LayoutMutation.MISLEADING_DISCOUNT:
            original = _one(pricing, ".original-price")
            if original.name != "del" or _amount(original) <= selling:
                raise ValueError("Expected a higher crossed-out original price")
            _rename(article, original, "original-price", "current-price")
    return str(soup)
