"""Offline test of the data.gov.in pull against a fake API (no key, no network).

  python -m tests.test_datagov
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx

import pipeline.datagov as dg

FIELDS = ["StateName", "DistrictName", "BlockName", "Season", "Sector", "Category", "Crop", "QueryType", "QueryText", "KccAns", "Year", "Month"]


def make_rows():
    rows = []
    for st, y, m, n in [("GUJARAT", 2022, 9, 2345), ("GUJARAT", 2022, 10, 10), ("PUNJAB", 2021, 9, 0)]:
        for i in range(n):
            rows.append({"StateName": st, "DistrictName": "KUTCH", "BlockName": "B", "Season": "KHARIF", "Sector": "ANIMAL HUSBANDRY",
                         "Category": "Animal", "Crop": "Cow", "QueryType": "Animal Husbandry", "QueryText": f"lumpy skin disease {i}",
                         "KccAns": "isolate the animal and call the veterinary officer", "Year": str(y), "Month": str(m)})
    return rows


def fake_api(rows, needs_keyword=True):
    """Behaves like api.data.gov.in: ignores filters it doesn't understand."""
    calls = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        q = {k: v[0] for k, v in parse_qs(urlparse(str(req.url)).query).items()}
        assert q["api-key"] == "test-key"
        sel = rows
        for k, v in q.items():
            if k.startswith("filters["):
                f = k[8:-1]
                if needs_keyword and not f.endswith(".keyword"):
                    continue  # silently ignored, like the real API for unknown fields
                f = f.removesuffix(".keyword")
                sel = [r for r in sel if str(r[f]) == str(v)]
        off, lim = int(q.get("offset", 0)), int(q.get("limit", 10))
        body = {"status": "ok", "total": len(sel), "field": [{"id": f, "type": "keyword"} for f in FIELDS], "records": sel[off:off + lim]}
        return httpx.Response(200, json=body)

    return httpx.MockTransport(handler), calls


def main():
    rows = make_rows()
    with tempfile.TemporaryDirectory() as tmp:
        dg.OUT = Path(tmp)
        dg.STATE_FILE = Path(tmp) / "_api.json"
        transport, calls = fake_api(rows)
        api = dg.Api("test-key", transport=transport)
        syn = api.probe("GUJARAT", 2022, 9)
        assert syn["fields"]["state"] == "StateName.keyword", syn
        assert json.loads(dg.STATE_FILE.read_text())["fields"]["year"] == "Year.keyword"

        dg.PAGE = 1000
        df = api.pull_month("GUJARAT", 2022, 9)
        assert len(df) == 2345, len(df)  # 3 pages, nothing lost or duplicated
        assert df["QueryText"].nunique() == 2345
        assert list(df.columns[:10]) == dg.COLUMNS and set(df["source"]) == {"data.gov.in"}
        assert (df["year"] == 2022).all() and (df["month"] == 9).all() and (df["StateName"] == "GUJARAT").all()
        assert len(api.pull_month("PUNJAB", 2021, 9)) == 0  # empty month is fine
        assert dg.months("2021-11", "2022-02") == [(2021, 11), (2021, 12), (2022, 1), (2022, 2)]
        print(f"ok: probe found the filter syntax, paging pulled 2,345 rows exactly, {calls['n']} fake API calls")


if __name__ == "__main__":
    main()
