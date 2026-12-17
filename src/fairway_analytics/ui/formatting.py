"""Display formatting helpers (missing values render as an em dash)."""

from __future__ import annotations

import math
from datetime import date

import pandas as pd

DASH = "—"


def is_missing(value: object) -> bool:
    if value is None or value is pd.NA:
        return True
    try:
        return bool(isinstance(value, float) and math.isnan(value)) or bool(pd.isna(value))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False


def fmt_num(value: object, digits: int = 1) -> str:
    return DASH if is_missing(value) else f"{float(value):.{digits}f}"  # type: ignore[arg-type]


def fmt_int(value: object) -> str:
    return DASH if is_missing(value) else f"{int(value)}"  # type: ignore[call-overload]


def fmt_signed(value: object, digits: int = 0) -> str:
    if is_missing(value):
        return DASH
    v = float(value)  # type: ignore[arg-type]
    if round(v, digits) == 0:
        return "E"
    return f"{v:+.{digits}f}"


def fmt_pct(value: object, digits: int = 0) -> str:
    return DASH if is_missing(value) else f"{float(value):.{digits}f}%"  # type: ignore[arg-type]


def fmt_date(value: date | pd.Timestamp) -> str:
    return f"{value:%b} {value.day}, {value:%Y}"


def fmt_ratio(hit: object, total: object) -> str:
    if is_missing(total) or not int(total):  # type: ignore[call-overload]
        return DASH
    pct = int(hit) / int(total) * 100  # type: ignore[call-overload]
    return f"{int(hit)}/{int(total)} ({pct:.0f}%)"  # type: ignore[call-overload]
