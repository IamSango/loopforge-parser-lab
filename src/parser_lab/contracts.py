"""Product extraction data contracts for the parser laboratory."""

import re
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_serializer,
    field_validator,
    model_validator,
)

CONTRACT_ID = "PRODUCT-EXTRACTION"
CONTRACT_VERSION = "1.0"

_CONFIG = ConfigDict(strict=True, extra="forbid", frozen=True)
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Money = Annotated[Decimal, Field(ge=0)]


class Availability(StrEnum):
    IN_STOCK = "in_stock"
    OUT_OF_STOCK = "out_of_stock"
    PREORDER = "preorder"
    UNKNOWN = "unknown"


class ProductExtraction(BaseModel):
    model_config = _CONFIG

    product_id: Text
    product_name: Text
    price: Money | None
    original_price: Money | None
    currency: str | None
    availability: Availability
    seller: Text | None
    rating: Annotated[Decimal, Field(ge=0, le=5)] | None

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        code = value.strip()
        if not re.fullmatch(r"[A-Za-z]{3}", code):
            raise ValueError("Expected three ASCII letters")
        return code.upper()

    @model_validator(mode="after")
    def check_prices(self) -> Self:
        if self.currency is None and (self.price is not None or self.original_price is not None):
            raise ValueError("Currency is required with either price")
        if self.price is not None and self.original_price is not None:
            if self.original_price < self.price:
                raise ValueError("Original price cannot be below selling price")
        return self

    @field_validator("availability", mode="before")
    @classmethod
    def parse_availability(cls, value: object) -> Availability:
        return Availability(value)

    @field_validator("price", "original_price", "rating", mode="before")
    @classmethod
    def parse_decimal(cls, value: object) -> Decimal | None:
        if value is None:
            return None
        if isinstance(value, str) and re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", value):
            return Decimal(value)
        if isinstance(value, Decimal) and value.is_finite():
            return value
        raise ValueError("Expected a finite Decimal or plain decimal string")

    @field_serializer("price", "original_price", "rating", when_used="json-unless-none")
    def serialize_decimal(self, value: Decimal) -> str:
        return format(value, "f")


class ExtractionFailure(BaseModel):
    model_config = _CONFIG

    error_code: Literal[
        "missing_mandatory_field", "ambiguous_mandatory_field", "invalid_extraction"
    ]
    field: str | None
    message: Text

    @model_validator(mode="after")
    def check_field(self) -> Self:
        if self.field is not None and self.field not in ProductExtraction.model_fields:
            raise ValueError("Unknown product field")
        if self.error_code != "invalid_extraction" and self.field not in (
            "product_id",
            "product_name",
            "availability",
        ):
            raise ValueError("Missing or ambiguous information must identify a mandatory field")
        return self


type ExtractionResult = ProductExtraction | ExtractionFailure
