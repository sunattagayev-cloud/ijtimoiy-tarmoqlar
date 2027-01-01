"""Excel hisobot: output/hisobot_YYYY-MM-DD.xlsx (GitHub'da Artifacts bo'limidan yuklab olinadi)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .marts import build_latest
from .settings import Settings
from .storage import ACCOUNT_COLUMNS, DAILY_COLUMNS, POST_COLUMNS, load_months, read_table

WIDTHS = {"org_name": 42, "url": 38, "text": 60, "account_id": 30, "published_at": 24,
          "message": 30, "reactions": 24, "last_post_at": 24, "also_used_by": 24}


def _write_sheet(writer: pd.ExcelWriter, name: str, frame: pd.DataFrame) -> None:
    frame.to_excel(writer, sheet_name=name, index=False, freeze_panes=(1, 0))
    sheet = writer.sheets[name]
    sheet.auto_filter.ref = sheet.dimensions
    for index, column in enumerate(frame.columns, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = WIDTHS.get(column, 14)
        head = sheet.cell(row=1, column=index)
        head.font = Font(bold=True, color="FFFFFF")
        head.fill = PatternFill("solid", fgColor="1F4E78")
    # "=" bilan boshlangan post matni formula emas, matn bo'lib qolsin.
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            if cell.data_type == "f":
                cell.data_type = "s"


def build_report(settings: Settings, day: date) -> Path:
    names = read_table(settings.data_dir / "accounts.csv", ACCOUNT_COLUMNS)[
        ["account_id", "platform", "sector", "org_name"]]
    daily = load_months(settings, "account_daily", DAILY_COLUMNS, day - timedelta(days=92))
    posts = load_months(settings, "posts", POST_COLUMNS, day - timedelta(days=31))
    posts = posts[posts["published_at"].str[:10] > (day - timedelta(days=30)).isoformat()]

    path = settings.output_dir / f"hisobot_{day.isoformat()}.xlsx"
    path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        _write_sheet(writer, "Hisoblar", build_latest(settings, day))
        _write_sheet(writer, "Kunlik", names.merge(daily, on="account_id", how="right"))
        _write_sheet(writer, "Postlar_30_kun",
                     names.merge(posts, on="account_id", how="right")
                     .sort_values("published_at", ascending=False))
    return path
