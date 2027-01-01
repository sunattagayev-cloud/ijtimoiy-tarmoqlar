"""Matn va sonlarni tozalash."""

from __future__ import annotations

import re

_MULTIPLIERS = {
    "K": 1_000, "ТЫС": 1_000, "MING": 1_000,
    "M": 1_000_000, "МЛН": 1_000_000, "MLN": 1_000_000,
    "B": 1_000_000_000, "МЛРД": 1_000_000_000, "MLRD": 1_000_000_000,
}
_COUNT_RE = re.compile(
    r"(\d[\d\s\u00a0\u202f.,]*)\s*(MLRD|MLN|MING|МЛРД|МЛН|ТЫС|[KMB])?(?![A-ZА-Я])", re.IGNORECASE
)
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffe\uffff]")
_SECRET_RE = re.compile(
    r"(access_token|key|client_secret|appsecret_proof)=[^&\s'\"]+|AIza[\w-]{20,}|EAA\w{20,}",
    re.IGNORECASE,
)


def parse_count(value: object) -> int | None:
    """'93 813', '1.2K', '3,4M', '12,345' -> butun son. Son topilmasa None (0 EMAS)."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    match = _COUNT_RE.search(str(value).strip())
    if not match:
        return None
    digits = re.sub(r"[\s\u00a0\u202f]", "", match.group(1)).rstrip(".,")
    suffix = (match.group(2) or "").upper()
    if suffix:
        # Qo'shimchali sonda nuqta/vergul o'nlik belgisi: 3,4M = 3 400 000
        return round(float(digits.replace(",", ".")) * _MULTIPLIERS[suffix])
    return int(re.sub(r"[.,]", "", digits))


def clean_text(value: object, limit: int | None = None) -> str:
    """Boshqaruv belgilarini olib tashlaydi, bo'shliqlarni siqadi, uzunlikni cheklaydi."""
    text = _CONTROL_RE.sub("", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] if limit else text


def parse_duration(value: str | None) -> int | None:
    """'0:16' yoki '1:02:03' -> soniya."""
    if not value or not re.fullmatch(r"\d+(:\d{1,2}){1,2}", value.strip()):
        return None
    seconds = 0
    for part in value.strip().split(":"):
        seconds = seconds * 60 + int(part)
    return seconds


def parse_iso_duration(value: str | None) -> int | None:
    """YouTube davomiyligi 'P1DT2H3M4S' -> soniya."""
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value or "")
    if not match or not any(match.groups()):
        return None
    days, hours, minutes, seconds = (int(x or 0) for x in match.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def redact(value: object) -> str:
    """Xato matnidan kalit va tokenlarni o'chiradi: log va jadvallar hammaga ochiq."""
    return clean_text(_SECRET_RE.sub("***", str(value)), 300)
