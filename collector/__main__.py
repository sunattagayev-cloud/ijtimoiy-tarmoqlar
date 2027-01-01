"""Buyruqlar:

python -m collector collect                       hamma platforma
python -m collector collect --platforms telegram  faqat bittasi
python -m collector collect --only-missing        bugun olinmagan hisoblar
python -m collector collect --lookback-days 365   eski postlarni ham yig'ish
python -m collector plan                          hozir yig'ish kerakmi va qancha kutish kerak
python -m collector report                        Excel hisobot
python -m collector dashboard                     brauzerda ochiladigan dashboard
python -m collector check                         ro'yxatlardagi xatolarni ko'rish
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from datetime import date, datetime, time, timedelta

from . import storage
from .accounts import PLATFORMS, load_accounts
from .dashboard import build_dashboard
from .marts import save_latest
from .models import BLOCKED, ERROR, FINAL_STATUSES, PlatformStop, Result
from .report import build_report
from .settings import Settings
from .sources import SOURCES, Context
from .textutil import redact

# Shu ulushdan ko'p hisob olinmasa, ishga tushirish "muvaffaqiyatsiz" deb belgilanadi
# va GitHub egasiga xat yuboradi.
MAX_FAILED_SHARE = 0.3

# GitHub jadvali kechikishi yoki tushib qolishi mumkin. Shuning uchun u kech oqshomdan uyg'otadi,
# dastur esa 00:01 gacha kutadi; tundagi va ertalabki urinishlar qolib ketganini oladi.
START = time(0, 1)
WAIT_FROM = time(22, 0)


def _run_platform(name: str, settings: Settings, context: Context, day: date, run_id: str,
                  only_missing: bool, limit: int | None) -> dict:
    started = settings.now()
    accounts, _ = load_accounts(settings.config_dir, name)
    storage.save_accounts(settings, name, accounts, day)
    row = {"run_id": run_id, "date": day.isoformat(), "platform": name,
           "started_at": started.isoformat(), "accounts": len(accounts), "state": "ok"}

    source = SOURCES[name]
    missing = source.configured(settings, context.env)
    if missing or not settings.platform(name).get("enabled", True):
        reason = missing or "settings.toml da o'chirilgan"
        print(f"[{name}] o'tkazib yuborildi: {reason}")
        return {**row, "state": "skipped", "message": reason,
                "finished_at": settings.now().isoformat()}

    if only_missing:
        done = storage.finished_accounts(settings, day)
        accounts = [a for a in accounts if a.account_id not in done]
    # Chegara tugab qolsa, avval dashboardda ko'rinadigan sohalar olingan bo'lsin.
    accounts.sort(key=lambda a: a.sector in settings.hidden_sectors)
    accounts = accounts[:limit] if limit else accounts
    print(f"[{name}] {len(accounts)} ta hisob yig'iladi")

    results: list[Result] = []
    try:
        if accounts:
            for number, result in enumerate(source.collect(accounts, context), start=1):
                results.append(result)
                print(f"[{name}] {number}/{len(accounts)} {result.account.handle}: "
                      f"{result.status}, obunachi={result.metrics.get('followers')}, "
                      f"post={len(result.posts)} {result.message}", flush=True)
    except PlatformStop as stop:
        row.update(state="stopped", message=redact(stop))
    except Exception as error:  # bitta platforma yiqilsa, qolganlari davom etsin
        row.update(state="failed", message=redact(error))
    if row["state"] != "ok":
        print(f"[{name}] TO'XTADI: {row['message']}")

    storage.save_results(settings, day, started, results)
    counts = Counter(r.status for r in results)
    failed = counts[ERROR] + counts[BLOCKED]
    if row["state"] == "ok" and results and failed / len(results) > MAX_FAILED_SHARE:
        row.update(state="failed", message=f"{failed} ta hisob olinmadi")
    return {**row, "accounts": len(accounts), "posts": sum(len(r.posts) for r in results),
            "finished_at": settings.now().isoformat(),
            **{status: counts[status] for status in (*FINAL_STATUSES, BLOCKED, ERROR)}}


def _summary(rows: list[dict], problems: list[str], day: date) -> str:
    lines = [f"## {day.isoformat()} yig'ish natijasi", "",
             "| Platforma | Holat | Hisob | ok | qisman | statistikasiz | topilmadi | blok "
             "| xato | Post | Izoh |", "|---|---|" + "--:|" * 8 + "---|"]
    for row in rows:
        cells = [row["platform"], row["state"], *(row.get(k, 0) for k in (
            "accounts", "ok", "partial", "no_data", "not_found", "blocked", "error",
            "posts")),
            row.get("message", "")]
        lines.append("| " + " | ".join(str(c) for c in cells) + " |")
    if problems:
        lines += ["", "<details><summary>Ro'yxatlarda tekshirish kerak bo'lgan qatorlar</summary>",
                  "", *(f"- {p}" for p in problems), "", "</details>"]
    return "\n".join(lines) + "\n"


def command_collect(args, settings: Settings) -> int:
    started = settings.now()
    day = settings.snapshot_date(started)
    lookback = args.lookback_days or settings.lookback_days
    since = datetime.combine(day - timedelta(days=lookback), time.min, settings.timezone)
    context = Context(settings=settings, env=os.environ, since=since)
    run_id = started.strftime("%Y%m%d-%H%M%S")
    print(f"Sana: {day}, postlar {since:%Y-%m-%d} dan boshlab")

    rows, problems = [], []
    for name in args.platforms:
        rows.append(_run_platform(name, settings, context, day, run_id, args.only_missing,
                                  args.limit))
        problems += load_accounts(settings.config_dir, name)[1]
        storage.append_runs(settings, rows[-1:])
    save_latest(settings, day)

    text = _summary(rows, problems, day)
    print("\n" + text)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as file:
            file.write(text)
    broken = [r for r in rows if r["state"] in {"failed", "stopped"}]
    if os.environ.get("GITHUB_ACTIONS"):
        for row in broken:  # sababi GitHub sahifasining o'zida ko'rinsin
            print(f"::error title={row['platform']}::{row['message']}")
    return 1 if broken else 0


def make_plan(settings: Settings, now: datetime, env) -> dict:
    """Jadval bo'yicha uyg'onganda: kutish soniyalari va olinmay qolgan hisoblar soni."""
    if now.time() >= WAIT_FROM:
        start = datetime.combine(now.date() + timedelta(days=1), START, settings.timezone)
        return {"run": True, "wait": int((start - now).total_seconds()), "missing": None}
    done = storage.finished_accounts(settings, settings.snapshot_date(now))
    missing = 0
    for name in PLATFORMS:
        if SOURCES[name].configured(settings, env) or not settings.platform(name).get("enabled", True):
            continue
        missing += sum(a.account_id not in done for a in load_accounts(settings.config_dir, name)[0])
    return {"run": missing > 0, "wait": 0, "missing": missing}


def command_plan(args, settings: Settings) -> int:
    plan = make_plan(settings, settings.now(), os.environ)
    print("run=" + str(plan["run"]).lower())
    print(f"wait={plan['wait']}")
    return 0


def command_report(args, settings: Settings) -> int:
    print(build_report(settings, settings.snapshot_date(settings.now())))
    return 0


def command_dashboard(args, settings: Settings) -> int:
    now = settings.now()
    print(build_dashboard(settings, settings.snapshot_date(now), now))
    return 0


def command_check(args, settings: Settings) -> int:
    for name in PLATFORMS:
        accounts, problems = load_accounts(settings.config_dir, name)
        print(f"{name}: {len(accounts)} ta hisob, {len(problems)} ta izoh")
        for problem in problems:
            print("  -", problem)
    return 0


def _platform_list(value: str) -> list[str]:
    names = [v.strip().lower() for v in value.split(",") if v.strip()] or list(PLATFORMS)
    unknown = set(names) - set(PLATFORMS)
    if unknown:
        raise argparse.ArgumentTypeError(f"noma'lum platforma: {', '.join(sorted(unknown))}")
    return names


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="collector", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("collect")
    collect.add_argument("--platforms", type=_platform_list, default=list(PLATFORMS))
    collect.add_argument("--only-missing", action="store_true")
    collect.add_argument("--lookback-days", type=int)
    collect.add_argument("--limit", type=int, help="sinov uchun: faqat birinchi N ta hisob")
    collect.set_defaults(run=command_collect)
    commands.add_parser("plan").set_defaults(run=command_plan)
    commands.add_parser("report").set_defaults(run=command_report)
    commands.add_parser("dashboard").set_defaults(run=command_dashboard)
    commands.add_parser("check").set_defaults(run=command_check)
    args = parser.parse_args(argv)
    return args.run(args, Settings.load())


if __name__ == "__main__":
    sys.exit(main())
