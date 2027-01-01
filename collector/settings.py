"""Sozlamalar, papkalar va sana bilan ishlash."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    raw: dict
    config_dir: Path = ROOT / "config"
    data_dir: Path = ROOT / "data"
    output_dir: Path = ROOT / "output"

    @classmethod
    def load(cls, path: Path = ROOT / "config" / "settings.toml") -> "Settings":
        return cls(raw=tomllib.loads(path.read_text(encoding="utf-8")))

    def platform(self, name: str) -> dict:
        return self.raw.get(name, {})

    @property
    def timezone(self) -> ZoneInfo:
        return ZoneInfo(self.raw["umumiy"]["timezone"])

    @property
    def lookback_days(self) -> int:
        return int(self.raw["umumiy"]["lookback_days"])

    @property
    def text_limit(self) -> int:
        return int(self.raw["umumiy"]["text_limit"])

    @property
    def hidden_sectors(self) -> set[str]:
        """Yig'iladi, lekin dashboardda ko'rsatilmaydi."""
        return set(self.raw.get("dashboard", {}).get("hidden_sectors", []))

    def now(self) -> datetime:
        return datetime.now(self.timezone).replace(microsecond=0)

    def snapshot_date(self, moment: datetime) -> date:
        """Yig'ish 00:01 da boshlanadi va har doim tugagan, ya'ni oldingi kun hisobiga yoziladi."""
        return moment.date() - timedelta(days=1)
