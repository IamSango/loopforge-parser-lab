import json
from decimal import Decimal

import pytest
from pydantic import TypeAdapter, ValidationError

from parser_lab import contracts

PRODUCT = {
    "product_id": "000123",
    "product_name": "Headphones",
    "price": "79.90",
    "original_price": "99.90",
    "currency": "EUR",
    "availability": "in_stock",
    "seller": "Example Merchant",
    "rating": "4.750",
}


NO_AMOUNTS = PRODUCT | {"price": None, "original_price": None, "rating": None}


@pytest.fixture(params=["python", "json"])
def validate(request):
    model = contracts.ProductExtraction
    if request.param == "json":
        return lambda data: model.model_validate_json(json.dumps(data))
    return model.model_validate


@pytest.mark.parametrize("field", PRODUCT)
def test_omitted_key_is_invalid(validate, field):
    with pytest.raises(ValidationError):
        validate({key: value for key, value in NO_AMOUNTS.items() if key != field})


def test_explicit_nulls_survive_serialization(validate):
    data = dict.fromkeys(PRODUCT) | {
        "product_id": "000123",
        "product_name": "Headphones",
        "availability": "unknown",
    }
    assert json.loads(validate(data).model_dump_json()) == data


@pytest.mark.parametrize("status", ["in_stock", "out_of_stock", "preorder", "unknown"])
def test_normalized_text_and_exact_enum(validate, status):
    record = validate(
        NO_AMOUNTS
        | dict(product_id=" 000123 ", product_name=" A  B ", seller=" Shop ", availability=status)
    )
    assert (record.product_id, record.product_name, record.seller) == ("000123", "A  B", "Shop")
    assert record.availability is contracts.Availability(status)
    with pytest.raises(ValidationError):
        record.product_id = "other"


@pytest.mark.parametrize(
    "changes",
    [
        {"extra": None},
        {"product_id": None},
        {"product_name": None},
        {"availability": None},
        {"product_id": " "},
        {"product_name": ""},
        {"seller": "\t"},
        {"product_id": 1},
        {"product_name": True},
        {"seller": 2},
        {"availability": False},
        {"availability": 1},
        {"availability": "IN_STOCK"},
        {"availability": " in_stock "},
        {"availability": "available"},
    ],
)
def test_invalid_shape_or_text(validate, changes):
    with pytest.raises(ValidationError):
        validate(NO_AMOUNTS | changes)


def test_exact_round_trip(validate):
    data = PRODUCT | {"price": "79.90000000000000000000000000000100"}
    record = validate(data)
    assert isinstance(record.price, Decimal)
    assert record.price == Decimal(data["price"])
    assert isinstance(record.original_price, Decimal)
    assert isinstance(record.rating, Decimal)
    assert record.model_dump(mode="json") == json.loads(record.model_dump_json()) == data
    assert validate(json.loads(record.model_dump_json())) == record


def test_native_python_types_and_fixed_point():
    record = contracts.ProductExtraction.model_validate(
        PRODUCT
        | {
            "price": Decimal("1E-9"),
            "original_price": Decimal("1E+2"),
            "rating": Decimal("5.00"),
            "availability": contracts.Availability.IN_STOCK,
        }
    )
    assert json.loads(record.model_dump_json()) == PRODUCT | {
        "price": "0.000000001",
        "original_price": "100",
        "rating": "5.00",
    }
    assert contracts.ProductExtraction.model_validate(record.model_dump()) == record


@pytest.mark.parametrize("field", ["price", "original_price", "rating"])
@pytest.mark.parametrize(
    "value", [1, 1.5, True, "", " 1", "1e0", "1,0", "1_0", "NaN", "Infinity", "-Infinity"]
)
def test_invalid_decimal_input(validate, field, value):
    with pytest.raises(ValidationError):
        validate(NO_AMOUNTS | {field: value})


@pytest.mark.parametrize("value", [Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")])
def test_nonfinite_native_decimal(value):
    with pytest.raises(ValidationError):
        contracts.ProductExtraction.model_validate(NO_AMOUNTS | {"price": value})


@pytest.mark.parametrize("currency", ["", "EU", "EURO", "US1", "€", "uſd", "ısd", "aß", 123])
def test_currency_syntax_before_case_conversion(validate, currency):
    with pytest.raises(ValidationError):
        validate(NO_AMOUNTS | {"currency": currency})


@pytest.mark.parametrize(
    "changes",
    [
        {"price": "-0.01"},
        {"original_price": "-1"},
        {"rating": "-0.001"},
        {"rating": "5.0001"},
        {"price": "2", "original_price": "1.999"},
        {"price": "0", "currency": None},
        {"original_price": "0", "currency": None},
    ],
)
def test_invalid_business_values(validate, changes):
    with pytest.raises(ValidationError):
        validate(NO_AMOUNTS | changes)


@pytest.mark.parametrize(
    "changes",
    [
        {"price": "0", "rating": "0"},
        {"original_price": "0", "rating": "5"},
        {"price": "2.00", "original_price": "2"},
        {},
    ],
)
def test_valid_boundaries(validate, changes):
    data = NO_AMOUNTS | changes
    assert validate(data | {"currency": " eur "}).model_dump(mode="json") == data


def test_semantically_wrong_price_is_structurally_valid(validate):
    # Suppose the displayed selling price is 79.90. No source evidence enters validation.
    record = validate(PRODUCT | {"price": "49.99"})
    assert record.price == Decimal("49.99")


def test_contract_identity():
    assert (contracts.CONTRACT_ID, contracts.CONTRACT_VERSION) == ("PRODUCT-EXTRACTION", "1.0")


@pytest.mark.parametrize(
    ("code", "field"),
    [
        ("missing_mandatory_field", "product_id"),
        ("ambiguous_mandatory_field", "availability"),
        ("invalid_extraction", "rating"),
        ("invalid_extraction", None),
    ],
)
def test_result_round_trip(code, field):
    adapter = TypeAdapter(contracts.ExtractionResult)
    failure = {"error_code": code, "field": field, "message": "Extraction failed"}
    for data, expected in [
        (PRODUCT, contracts.ProductExtraction),
        (failure, contracts.ExtractionFailure),
    ]:
        result = adapter.validate_python(data)
        assert isinstance(result, expected)
        assert json.loads(adapter.dump_json(result)) == data
        assert adapter.validate_json(adapter.dump_json(result)) == result


@pytest.mark.parametrize(
    "changes",
    [
        {"error_code": "INVALID_EXTRACTION"},
        {"error_code": 1},
        {"field": "missing"},
        {"field": None},
        {"field": "seller"},
        {"message": " "},
        {"price": None},
        {"error_code": "ambiguous_mandatory_field", "field": "rating"},
    ],
)
def test_invalid_failure(changes):
    data = {"error_code": "missing_mandatory_field", "field": "product_name", "message": "Missing"}
    adapter = TypeAdapter(contracts.ExtractionResult)
    with pytest.raises(ValidationError):
        adapter.validate_python(data | changes)
    with pytest.raises(ValidationError):
        adapter.validate_json(json.dumps(data | changes))
