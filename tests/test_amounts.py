import json
from decimal import Decimal
from pathlib import Path

import pytest

from janzeer import add_amounts, compare_amounts, format_jnz, from_scaled, is_valid_amount, normalize_amount, parse_jnz, sub_amounts, to_scaled


def test_scaling_is_exact_and_half_up():
    assert to_scaled("0.01") == 1_000_000
    assert to_scaled("1.5") == 150_000_000
    assert to_scaled("0.000000015") == 2          # ninth digit 5 rounds up
    assert to_scaled("0.000000014") == 1
    assert to_scaled("-2.5") == -250_000_000
    assert to_scaled(3) == 300_000_000
    assert to_scaled(Decimal("0.1")) == 10_000_000
    assert to_scaled("92233720368.54775807") == 9_223_372_036_854_775_807


def test_floats_are_refused_everywhere():
    for fn in (to_scaled, normalize_amount, format_jnz):
        with pytest.raises(TypeError):
            fn(0.1)
    assert is_valid_amount(0.1) is False
    with pytest.raises(TypeError):
        to_scaled(True)


def test_garbage_is_refused():
    for bad in ("", "1e3", "+1", "1.", ".5", "1,5", "abc", "0x10"):
        with pytest.raises(ValueError):
            normalize_amount(bad)
    assert is_valid_amount("1.123456789") is False and is_valid_amount("1.12345678") is True


def test_only_ascii_digits_are_amounts():
    # \d in a str pattern also matches Arabic-Indic and other Unicode digits; the node and the other SDKs refuse them
    for bad in ("١٠", "1٫5", "１２", "۱۰.۵"):
        with pytest.raises(ValueError):
            normalize_amount(bad)
        assert not is_valid_amount(bad)


def test_round_trip_and_arithmetic():
    assert from_scaled(150_000_000) == "1.50000000" and from_scaled(-1) == "-0.00000001"
    assert add_amounts("0.1", "0.2") == "0.30000000"          # the sum a float gets wrong
    assert sub_amounts("100000", "1.26") == "99998.74000000"
    assert compare_amounts("1.0", "1") == 0 and compare_amounts("0.09", "0.1") == -1 and compare_amounts("2", "1.99999999") == 1


def test_formatting():
    assert format_jnz("1.50000000") == "1.5 JNZ"
    assert format_jnz("1234567.5", group=True, ticker=False) == "1,234,567.5"
    assert format_jnz("1.23456789", decimals=2) == "1.23 JNZ"       # truncates, never rounds
    assert format_jnz("5", trim=False, decimals=2, ticker=False) == "5.00"
    assert parse_jnz(" 1,234.5 jnz ") == "1234.5"


@pytest.mark.parametrize("value", ["1.2", "1.20", "1.234", "1.23400000"])
def test_format_precision_boundary(value):
    # a negative precision used to slice from the END of the input, so "1.2" and "1.20" printed differently (#21)
    for bad in (-1, -2, -8):
        with pytest.raises(ValueError):
            format_jnz(value, decimals=bad)
    assert format_jnz(value, decimals=0) == "1 JNZ"
    assert format_jnz(value, decimals=1) == "1.2 JNZ"
    assert format_jnz("1.2", decimals=3) == format_jnz("1.20", decimals=3) == "1.2 JNZ"
    with pytest.raises(TypeError):
        format_jnz(value, decimals=True)


# ---- shared conformance vectors: every SDK prints exactly these strings ----

_FORMAT = json.loads((Path(__file__).parent / "vectors" / "amount-format-vectors.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", _FORMAT["format"], ids=lambda c: json.dumps({k: v for k, v in c.items() if k != "expected"}))
def test_format_vectors(case):
    options = {k: case[k] for k in ("decimals", "trim", "ticker", "group") if k in case}
    assert format_jnz(case["amount"], **options) == case["expected"]


@pytest.mark.parametrize("amount", _FORMAT["rejectedAmounts"])
def test_format_vectors_rejected_amounts(amount):
    with pytest.raises(ValueError):
        format_jnz(amount)


@pytest.mark.parametrize("decimals", _FORMAT["rejectedDecimals"])
def test_format_vectors_rejected_decimals(decimals):
    with pytest.raises(ValueError):
        format_jnz("1.5", decimals=decimals)


@pytest.mark.parametrize("case", _FORMAT["parse"], ids=lambda c: c["input"])
def test_parse_vectors(case):
    assert parse_jnz(case["input"]) == case["expected"]
