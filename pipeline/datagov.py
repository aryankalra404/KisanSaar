"""Pull complete KCC state-months from the official data.gov.in API.

Why: the 1M-row Hugging Face copy holds only 2-4 whole months per year, so
the radar backtest (E6) months are missing. data.gov.in publishes the same
KCC transcripts (Ministry of Agriculture & Farmers Welfare):

  catalog   https://www.data.gov.in/catalog/district-wise-and-month-wise-queries-farmers-kisan-call-centre-kcc
  resource  cef25fe2-9231-4128-8aec-2c948fedd43f
  fields    StateName, DistrictName, BlockName, Season, Sector, Category,
            Crop, QueryType, QueryText, KccAns, Year, Month

No model is involved: this is a plain HTTP download. It needs a free
data.gov.in API key (register at data.gov.in), in .env as DATAGOV_API_KEY.

  python -m pipeline.datagov probe                 # 1st: check fields + filter syntax
  python -m pipeline.datagov pull                  # all E6 windows (resumable)
  python -m pipeline.datagov pull --state GUJARAT --from 2022-01 --to 2022-10

Each finished state-month is written to data/datagov/<STATE>_<YYYY-MM>.parquet
and skipped on the next run. pipeline/clean.py then uses these complete months
in place of the Hugging Face rows for the same state-month (no double counting).
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import httpx
import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "datagov"
STATE_FILE = OUT / "_api.json"  # learned filter syntax, written by `probe`
load_dotenv(ROOT / ".env")

RESOURCE = os.getenv("DATAGOV_RESOURCE", "cef25fe2-9231-4128-8aec-2c948fedd43f")
BASE = f"https://api.data.gov.in/resource/{RESOURCE}"
PAGE = int(os.getenv("DATAGOV_PAGE", "1000"))
COLUMNS = ["StateName", "DistrictName", "BlockName", "Season", "Sector", "Category",
           "Crop", "QueryType", "QueryText", "KccAns"]

# Default windows: 9 months before each E6 reference month to 2 after, so the
# radar has a baseline of earlier months (references: docs/PREP.md section 1).
WINDOWS = [
    ("GUJARAT", "2021-08", "2022-07"),    # lumpy skin disease, ref 2022-05
    ("RAJASTHAN", "2021-11", "2022-10"),  # lumpy skin disease, ref 2022-08
    ("PUNJAB", "2020-12", "2021-11"),     # pink bollworm, ref 2021-09
    ("HARYANA", "2020-12", "2021-11"),    # pink bollworm, ref 2021-09
    ("RAJASTHAN", "2019-08", "2020-07"),  # desert locust, ref 2020-05
    ("KARNATAKA", "2017-10", "2018-09"),  # fall armyworm, ref 2018-07
]


def months(a: str, b: str) -> list[tuple[int, int]]:
    y, m = map(int, a.split("-"))
    yb, mb = map(int, b.split("-"))
    out = []
    while (y, m) <= (yb, mb):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


class Api:
    def __init__(self, key: str, transport: httpx.BaseTransport | None = None) -> None:
        if not key:
            raise SystemExit("Set DATAGOV_API_KEY in .env (free key from data.gov.in).")
        self.key = key
        self.http = httpx.Client(timeout=90, transport=transport, headers={"User-Agent": "KisanSaar-pipeline"})
        self.syntax = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else None

    def get(self, params: dict) -> dict:
        params = {"api-key": self.key, "format": "json", **params}
        delay = 2.0
        for attempt in range(8):
            try:
                r = self.http.get(BASE, params=params)
                if r.status_code == 429 or r.status_code >= 500:
                    raise httpx.HTTPStatusError(f"HTTP {r.status_code}", request=r.request, response=r)
                r.raise_for_status()
                j = r.json()
                if isinstance(j, dict) and str(j.get("status", "ok")).lower() == "error":
                    raise ValueError(j.get("message", "API error"))
                return j
            except (httpx.HTTPError, ValueError) as e:
                if attempt == 7:
                    raise
                print(f"    retry {attempt + 1} after {type(e).__name__}: {e}", flush=True)
                time.sleep(delay)
                delay = min(delay * 2, 120)
        raise RuntimeError("unreachable")

    def probe(self, state: str = "GUJARAT", year: int = 2022, month: int = 9) -> dict:
        """Learn field ids and a filter syntax that the API honours."""
        j = self.get({"limit": 1})
        total_all = int(j.get("total", 0))
        ids = [f.get("id") for f in j.get("field", [])]
        print(f"total records: {total_all:,}")
        print("fields:", ", ".join(f"{f.get('id')} ({f.get('type')})" for f in j.get("field", [])))
        if j.get("records"):
            print("sample:", {k: str(v)[:60] for k, v in j["records"][0].items()})
        low = {i.lower(): i for i in ids}
        base = {k: low.get(k, k) for k in ("statename", "year", "month")}
        tried = []
        for suffix in ("", ".keyword"):
            for num_text in (False, True):
                for case in ("upper", "title"):
                    syn = {
                        "fields": {"state": base["statename"] + suffix, "year": base["year"] + suffix, "month": base["month"] + suffix},
                        "numbers_as_text": num_text or bool(suffix),
                        "case": case,
                    }
                    st = state if case == "upper" else state.title()
                    params = {"limit": 1,
                              f"filters[{syn['fields']['state']}]": st,
                              f"filters[{syn['fields']['year']}]": str(year) if syn["numbers_as_text"] else year,
                              f"filters[{syn['fields']['month']}]": str(month) if syn["numbers_as_text"] else month}
                    try:
                        t = int(self.get(params).get("total", 0))
                    except Exception as e:
                        t = -1
                        print(f"  {syn['fields']} text={syn['numbers_as_text']} {case}: error {e}")
                    tried.append((t, syn))
                    print(f"  {syn['fields']['state']} = {st}, numbers as text {syn['numbers_as_text']}: {t:,} rows")
                    if 0 < t < total_all:
                        OUT.mkdir(parents=True, exist_ok=True)
                        STATE_FILE.write_text(json.dumps(syn))
                        print(f"OK: filters work. {state} {year}-{month:02d} has {t:,} calls. Saved to {STATE_FILE}.")
                        self.syntax = syn
                        return syn
        raise SystemExit("No filter syntax narrowed the results. Check the field list above and set it in " + str(STATE_FILE))

    def pull_month(self, state: str, year: int, month: int) -> pd.DataFrame:
        s = self.syntax
        st = state if s.get("case", "upper") == "upper" else state.title()
        f = s["fields"]
        num = (lambda v: str(v)) if s["numbers_as_text"] else (lambda v: v)
        flt = {f"filters[{f['state']}]": st, f"filters[{f['year']}]": num(year), f"filters[{f['month']}]": num(month)}
        rows, offset, total = [], 0, None
        while total is None or offset < total:
            j = self.get({**flt, "offset": offset, "limit": PAGE})
            total = int(j.get("total", 0))
            recs = j.get("records", [])
            if not recs:
                break
            rows.extend(recs)
            offset += len(recs)
        return normalise(pd.DataFrame(rows), state, year, month)


def normalise(df: pd.DataFrame, state: str, year: int, month: int) -> pd.DataFrame:
    """Map API records to the Hugging Face schema used by pipeline/clean.py."""
    lower = {c.lower(): c for c in df.columns}
    out = pd.DataFrame({c: (df[lower[c.lower()]] if c.lower() in lower else pd.Series([None] * len(df), dtype=object)) for c in COLUMNS})
    out = out.astype(object).where(pd.notna(out), None)
    out["StateName"] = state.upper()
    out["CreatedOn"] = None
    out["year"] = int(year)
    out["month"] = int(month)
    out["source"] = "data.gov.in"
    return out


def path_for(state: str, year: int, month: int) -> Path:
    return OUT / f"{state.upper().replace(' ', '_')}_{year}-{month:02d}.parquet"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["probe", "pull"])
    ap.add_argument("--state")
    ap.add_argument("--from", dest="start")
    ap.add_argument("--to", dest="end")
    args = ap.parse_args()
    api = Api(os.getenv("DATAGOV_API_KEY", ""))
    if args.cmd == "probe":
        api.probe()
        return
    if not api.syntax:
        api.probe()
    jobs = []
    windows = [(args.state.upper(), args.start, args.end)] if args.state else WINDOWS
    for st, a, b in windows:
        jobs += [(st, y, m) for y, m in months(a, b)]
    jobs = list(dict.fromkeys(jobs))
    OUT.mkdir(parents=True, exist_ok=True)
    todo = [j for j in jobs if not path_for(*j).exists()]
    print(f"{len(jobs)} state-months, {len(jobs) - len(todo)} already pulled")
    for k, (st, y, m) in enumerate(todo, 1):
        t0 = time.time()
        df = api.pull_month(st, y, m)
        tmp = path_for(st, y, m).with_suffix(".tmp")
        df.to_parquet(tmp, index=False)
        tmp.rename(path_for(st, y, m))  # written atomically: a crash never leaves half a month
        print(f"  [{k}/{len(todo)}] {st} {y}-{m:02d}: {len(df):,} calls in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
