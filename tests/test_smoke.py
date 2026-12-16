from importlib import import_module


def test_package_imports() -> None:
    module = import_module("parser_lab")

    assert module is not None
