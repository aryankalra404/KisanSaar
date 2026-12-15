"""MC-5: Param 2 API smoke test, the first thing to run at 6 pm on 16 Dec.
About 30 small requests. Writes eval/results/api_smoke.json and prints the
.env settings to use.

  python -m pipeline.smoke

Measures: response shape, vector dimension, latency, the largest batch that
works, whether long inputs are truncated or rejected, throughput (so we know
if all 485k texts fit in the window), and whether cross-lingual matching
works, with and without "query: " / "passage: " style prefixes.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np

from app.param2 import Param2Client, _normalise, _parse, api_configured

ROOT = Path(__file__).resolve().parent.parent

# Hindi / Punjabi / Tamil farmer questions vs the English way KCC logs them
PAIRS = [
    ("गेहूं की पत्तियां पीली पड़ रही हैं", "yellowing of leaves in wheat crop", "information about pm kisan samman nidhi"),
    ("ਨਰਮੇ ਉੱਤੇ ਗੁਲਾਬੀ ਸੁੰਡੀ ਦਾ ਹਮਲਾ", "control of pink bollworm in cotton", "fertilizer dose for paddy"),
    ("நெல் பயிரில் குலை நோய் தாக்குதல்", "blast disease control in paddy", "weed control in onion"),
    ("गाय के शरीर पर गांठें", "lumpy skin disease in cattle", "variety of mustard"),
    ("gehu me peela pan", "yellowing of leaves in wheat crop", "control of fruit borer in brinjal"),
]
PREFIXES = [("", ""), ("query: ", "passage: "), ("search_query: ", "search_document: ")]
PROBE_BATCHES = [1, 8, 32, 64, 128, 256]


def main() -> None:
    if not api_configured():
        raise SystemExit("Set PARAM2_API_URL and PARAM2_API_KEY in .env first.")
    c = Param2Client()
    out: dict = {"url_host": c.url.split("/")[2] if "//" in c.url else c.url}

    # 1. raw response shape + dimension + latency
    t = time.perf_counter()
    r = c.http.post(c.url, json={"input": ["wheat"], **({"model": c.model} if c.model else {})}, headers=c.headers)
    out["single_latency_ms"] = round((time.perf_counter() - t) * 1000)
    out["status"] = r.status_code
    if r.status_code != 200:
        print(f"HTTP {r.status_code}: {r.text[:500]}")
        print("Check PARAM2_API_URL, PARAM2_AUTH_HEADER / PARAM2_AUTH_SCHEME and PARAM2_MODEL against the API email.")
        return
    j = r.json()
    out["response_keys"] = list(j.keys()) if isinstance(j, dict) else f"list[{type(j[0]).__name__}]"
    v = np.asarray(_parse(j)[0], np.float32)
    out["dim"] = int(v.shape[0])
    out["norm"] = round(float(np.linalg.norm(v)), 4)
    print(f"OK: dim {out['dim']}, norm {out['norm']}, {out['single_latency_ms']} ms, response keys {out['response_keys']}")

    # 2. largest working batch, and time per text
    out["batches"] = {}
    for b in PROBE_BATCHES:
        texts = [f"control of pest number {i} in cotton crop" for i in range(b)]
        t = time.perf_counter()
        try:
            rr = c.http.post(c.url, json={"input": texts, **({"model": c.model} if c.model else {})}, headers=c.headers)
            ok = rr.status_code == 200 and len(_parse(rr.json())) == b
        except Exception:
            ok = False
        dt = time.perf_counter() - t
        out["batches"][b] = {"ok": ok, "ms": round(dt * 1000), "ms_per_text": round(dt * 1000 / b, 1)}
        print(f"  batch {b:>3}: {'ok' if ok else 'FAILED'} in {dt*1000:.0f} ms")
        if not ok:
            break
    good = [b for b, x in out["batches"].items() if x["ok"]]
    out["max_batch"] = max(good) if good else 1

    # 3. long inputs: rejected, truncated, or used?
    base = "aphid attack in mustard crop. "
    out["length"] = {}
    for n in (500, 2000, 8000):
        text = (base * (n // len(base) + 1))[:n]
        try:
            a = c._post([text])[0]
            b2 = c._post([text + " lumpy skin disease in cattle " * 20])[0]
            same = float(_normalise(a) @ _normalise(b2))
            out["length"][n] = {"ok": True, "cos_with_extra_tail": round(same, 4)}
            print(f"  {n} chars: ok; adding a tail changes cosine to {same:.4f}" + (" (tail ignored: input is truncated)" if same > 0.999 else ""))
        except Exception as e:
            out["length"][n] = {"ok": False, "error": str(e)[:200]}
            print(f"  {n} chars: FAILED ({e})")
            break

    # 4. cross-lingual sanity, per prefix scheme
    out["crosslingual"] = {}
    for qp, dp in PREFIXES:
        q = c._post([qp + a for a, _, _ in PAIRS])
        d = c._post([dp + x for _, x, _ in PAIRS] + [dp + y for _, _, y in PAIRS])
        q, d = _normalise(q), _normalise(d)
        pos = (q * d[: len(PAIRS)]).sum(1)
        neg = (q * d[len(PAIRS):]).sum(1)
        key = f"{qp!r}/{dp!r}"
        out["crosslingual"][key] = {"match": [round(float(x), 3) for x in pos], "unrelated": [round(float(x), 3) for x in neg],
                                    "margin": round(float((pos - neg).mean()), 3), "wins": int((pos > neg).sum())}
        print(f"  prefixes {key}: match {pos.mean():.3f} vs unrelated {neg.mean():.3f} (margin {(pos-neg).mean():+.3f}, {int((pos>neg).sum())}/{len(PAIRS)} right)")
    best = max(out["crosslingual"].items(), key=lambda kv: kv[1]["margin"])
    out["best_prefixes"] = best[0]

    # 5. throughput -> does the full build fit?
    b = out["max_batch"]
    per_text = out["batches"][b]["ms_per_text"] / 1000
    texts = 220_089 + 265_181
    for w in (1, 4, 8):
        print(f"  {w} worker(s): ~{texts * per_text / w / 3600:.1f} h for all {texts:,} texts (if the rate limit allows)")
    out["est_hours_1_worker"] = round(texts * per_text / 3600, 2)

    print("\nSuggested .env (check the API email too):")
    print(f"  PARAM2_BATCH={min(b, 128)}")
    if out["length"]:
        whole = [n for n, x in out["length"].items() if x["ok"] and x["cos_with_extra_tail"] < 0.999]
        print(f"  PARAM2_MAX_CHARS={max(whole) if whole else 500}   (longest input whose end still counted)")
    qp, dp = PREFIXES[[f"{a!r}/{b!r}" for a, b in PREFIXES].index(best[0])]
    print(f"  PARAM2_QUERY_PREFIX={qp!r}\n  PARAM2_DOC_PREFIX={dp!r}   (only if the margin clearly beats no prefix)")
    path = ROOT / "eval" / "results" / "api_smoke.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"\nSaved {path}. Copy dim, batch, max length, latency and prefixes into docs/MODEL_CALLS.md (API facts).")


if __name__ == "__main__":
    main()
