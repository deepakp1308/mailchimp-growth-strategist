"""Small, explicit checks for JSON inputs. No input expression is executed."""

from datetime import date
import math
import re


def require(test, message):
    if not test:
        raise ValueError(message)


def keys(obj, *names):
    require(
        isinstance(obj, dict) and set(obj) == set(names),
        "Expected exactly these fields: " + ", ".join(names),
    )


def line(value, label):
    require(
        isinstance(value, str) and bool(value.strip()) and len(value) <= 2000,
        label + " must contain 1–2000 characters",
    )


def string_list(items, label, minimum=1):
    require(
        isinstance(items, list) and minimum <= len(items) <= 50,
        f"{label} needs {minimum}–50 entries",
    )
    for item in items:
        line(item, label)
    require(
        len(set(s.strip().casefold() for s in items)) == len(items),
        f"Duplicate entry in {label}",
    )


def records(obj, key, identity, fields):
    items = obj[key]
    require(
        isinstance(items, list) and 1 <= len(items) <= 60, f"{key} needs 1–60 records"
    )
    for item in items:
        keys(item, *fields)
        line(item[identity], identity)
    require(
        len({i[identity].strip().casefold() for i in items}) == len(items),
        f"Duplicate {identity}",
    )
    return items


def choice(value, options, label):
    require(value in options, f"{label} must be one of {', '.join(options)}")


def number(value, minimum, maximum, label, integer=False):
    require(
        type(value) in ((int,) if integer else (int, float))
        and minimum <= value <= maximum
        and (type(value) is int or math.isfinite(value)),
        f"{label} must be between {minimum} and {maximum}",
    )


def day(value):
    require(
        isinstance(value, str) and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)),
        "Use ISO dates YYYY-MM-DD",
    )
    return date.fromisoformat(value)


def ref(value, ids):
    require(
        isinstance(value, str) and value in ids, "Unknown or missing evidence reference"
    )


def flag(value):
    require(type(value) is bool, "Expected a JSON boolean")
