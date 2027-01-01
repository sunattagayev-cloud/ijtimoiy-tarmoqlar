"""Har bir platforma uchun yig'uvchilar.

Har modulda ikkita funksiya bor:
  configured(settings, env) -> str | None   None bo'lsa tayyor, aks holda nima yetishmayotgani
  collect(accounts, context) -> Iterator[Result]
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Mapping

from ..settings import Settings
from . import facebook, instagram, telegram, youtube


@dataclass(frozen=True)
class Context:
    settings: Settings
    env: Mapping[str, str]
    since: datetime          # shu vaqtdan yangi postlar olinadi


SOURCES = {
    "telegram": telegram,
    "youtube": youtube,
    "instagram": instagram,
    "facebook": facebook,
}
