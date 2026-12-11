"""All data comes from ~/market-data-hub. Nothing here calls an outside service or touches the database."""

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "market-data-hub"))

from market_data_hub import Hub, filings  # noqa: E402


def open_hub():
    return Hub("book-analysis-financial-intelligence", description="책 '숫자의 진짜 의미를 읽어내는 재무제표 분석법'의 점검 항목을 상장사에 적용하는 분석")


def collect(hub, code, today=None):
    today = today or dt.date.today()
    stale = []

    def checked(label, result):
        if result.stale:
            stale.append(label)
        return result.rows

    fin = {"FY": {}, "Q": {}}
    for row in checked("재무제표", hub.financials("KR", code)):
        fin[row["period_type"]].setdefault(row["period_end"], {})[row["metric"]] = row["value"]
    price = checked("주가", hub.price("KR", code))
    shares = filings.shares(hub, code)
    preferred_price = None
    if (shares.get("preferred") or {}).get("issued"):
        preferred_price = checked("우선주 주가", hub.price("KR", code[:5] + "5"))[-1]["close"]
    annual = checked("연간 EBITDA·감가상각", hub.series("yahoo_annual", f"{code}.KS", dt.timedelta(days=7)))
    index = checked("코스피 지수", hub.series("yahoo_index", "^KS11", dt.timedelta(days=1)))
    treasury = checked("국고채 금리", hub.series("kisrating", "국고채"))
    return {
        "code": code,
        "today": today.isoformat(),
        "company": filings.company(hub, code),
        "fy": dict(sorted(fin["FY"].items())),
        "q": dict(sorted(fin["Q"].items())),
        "price": price,
        "preferred_price": preferred_price,
        "shares": shares,
        "annual": {r["date"][:4]: r for r in annual},
        "index": {r["date"]: r["value"] for r in index},
        "rf": treasury[-1].get("5Y") if treasury else None,
        "audit": filings.audit_opinions(hub, code, range(today.year - 4, today.year)),
        "filings": filings.filing_list(hub, code, dt.date(2024, 1, 1), today)["rows"],
        "stale": stale,
    }
