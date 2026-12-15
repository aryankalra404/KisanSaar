"""KisanSaar web API (FastAPI) and static page.

Model calls per request: at most 1 (the query embedding, MC-3), 0 when the
query is in the cache. Radar drill-downs and "what did experts advise?" reuse
the cached vector, so they cost 0.

  uvicorn app.main:app --port 8000
"""
from __future__ import annotations

import json
import time

import numpy as np
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.ask import ask_vector
from app.emerging import emerging, months_for
from app.index import get_index
from app.param2 import QueryCache, api_configured, dev_mode, embedder_name
from app.radar import calls_for, watch_vector

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
EXAMPLES = json.loads((Path(__file__).parent / "resources" / "examples.json").read_text(encoding="utf-8"))
MAX_LEN = 500

app = FastAPI(title="KisanSaar", docs_url="/api/docs")
cache = QueryCache()


def _vector(text: str):
    text = " ".join((text or "").split())[:MAX_LEN]
    if not text:
        raise HTTPException(400, "Type a question first.")
    v = cache.get(text)
    if v is not None:
        return text, v, 0
    if not (api_configured() or dev_mode()):
        raise HTTPException(
            503,
            "This question isn't in the saved set, and the live Param 2 API is not available. "
            "Try one of the example questions.",
        )
    try:
        v, n = cache.embed_query(text)
    except Exception as e:  # API down: say so, don't crash
        raise HTTPException(503, f"The embedding service didn't answer ({type(e).__name__}). Try an example question.")
    return text, v, n


def _source(q: str, qid: int | None):
    """A past question's stored vector (0 calls) when `qid` is given, else the text's."""
    if qid is None:
        return _vector(q)
    idx = get_index()
    if not (0 <= qid < len(idx.questions)) or not idx.qdone[qid]:
        raise HTTPException(404, "Unknown past question.")
    return idx.questions.at[qid, "question"], np.asarray(idx.qvec[qid], np.float32), 0


class AskIn(BaseModel):
    q: str = Field("", max_length=2000)
    qid: int | None = None  # use a past question's stored vector (0 model calls)
    state: str | None = None
    crop: str | None = None
    advisor: bool = False


class RadarIn(BaseModel):
    q: str = Field("", max_length=2000)
    qid: int | None = None
    theta: float | None = None


@app.get("/api/status")
def status():
    idx = get_index()
    return {
        "embedder": embedder_name(),
        "dev_mode": dev_mode(),
        "live_api": api_configured(),
        "index_ready": idx.ready,
        "questions_embedded": int(idx.qdone.sum()) if idx.ready else 0,
        "questions_total": len(idx.questions),
        "answers_embedded": int(idx.adone.sum()) if idx.adone is not None else 0,
        "answer_texts_total": int(idx.answers["tid"].nunique()),
        "calls": len(idx.calls),
    }


@app.get("/api/examples")
def examples():
    return EXAMPLES


@app.get("/api/filters")
def filters():
    idx = get_index()
    states = idx.answers["state"].value_counts()
    crops = idx.answers["crop"].value_counts()
    return {
        "states": [s for s in states.index if s not in ("NA", "0")],
        "crops": [c for c in crops.index[:150] if c and not str(c).isdigit()],
    }


@app.post("/api/ask")
def ask(body: AskIn):
    idx = get_index()
    if not idx.ready:
        raise HTTPException(503, "The search index is still being built.")
    t0 = time.perf_counter()
    text, v, n = _source(body.q, body.qid)
    out = ask_vector(v, text, n, state=body.state or None, crop=body.crop or None, advisor=body.advisor)
    out["glass"]["latency_ms"] = round((time.perf_counter() - t0) * 1000)
    return out


@app.post("/api/radar")
def radar(body: RadarIn):
    idx = get_index()
    if not idx.ready:
        raise HTTPException(503, "The search index is still being built.")
    t0 = time.perf_counter()
    text, v, n = _source(body.q, body.qid)
    out = watch_vector(v, text, n, theta=body.theta)
    out["qid"] = body.qid
    out["glass"]["latency_ms"] = round((time.perf_counter() - t0) * 1000)
    return out


@app.get("/api/radar/calls")
def radar_calls(state: str, year: int, month: int, q: str = "", qid: int | None = None, theta: float | None = None):
    if qid is not None:
        _, v, _ = _source(q, qid)
    else:
        v = cache.get(" ".join(q.split())[:MAX_LEN])
        if v is None:
            raise HTTPException(404, "Run the radar for this problem first.")
    return {"calls": calls_for(v, state, year, month, theta), "model_calls": 0}


@app.get("/api/emerging/states")
def emerging_states():
    """States with enough months to compare, newest month first."""
    idx = get_index()
    out = []
    for s in sorted(x for x in idx.totals["state"].unique() if x not in ("NA", "0")):
        ms = [m for m in months_for(s) if m["has_baseline"]]
        if ms:
            out.append({"key": s, "name": s.title().replace(" And ", " and "), "months": ms[::-1]})
    return out


@app.get("/api/emerging")
def emerging_issues(state: str, year: int, month: int, problems_only: bool = True):
    if not get_index().ready:
        raise HTTPException(503, "The search index is still being built.")
    t0 = time.perf_counter()
    out = emerging(state, year, month, problems_only=problems_only)
    out.setdefault("glass", {})["latency_ms"] = round((time.perf_counter() - t0) * 1000)
    return out


@app.get("/")
def index_page():
    return FileResponse(WEB / "index.html")


app.mount("/web", StaticFiles(directory=WEB), name="web")
