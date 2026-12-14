"""Local page for the hand-labelling in E2, E3, E6 and threshold tuning.
Separate from the product (no model calls; it only reads task files and
writes judgements).

  python -m eval.label_server        # then open http://localhost:8770
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.param2 import dev_mode
from eval.labels import KINDS, labels_dir, read_labels, read_tasks, save_label

HERE = Path(__file__).resolve().parent
app = FastAPI(title="KisanSaar labelling")
HIDDEN = {"pairs", "runs", "bands"}  # unblinding data and run details never reach the page


class LabelIn(BaseModel):
    key: str
    value: bool | str | None


@app.get("/api/kinds")
def kinds():
    out = []
    for k, meta in KINDS.items():
        t, lab = read_tasks(k), read_labels(k)
        keys = {i["key"] for i in t["items"]}
        out.append({"kind": k, **meta, "items": len(keys), "judged": len(keys & lab.keys())})
    return {"dev_mode": dev_mode(), "folder": str(labels_dir()), "kinds": out}


@app.get("/api/tasks/{kind}")
def tasks(kind: str):
    if kind not in KINDS:
        raise HTTPException(404)
    t = {k: v for k, v in read_tasks(kind).items() if k not in HIDDEN}
    return {**t, "labels": read_labels(kind)}


@app.post("/api/label/{kind}")
def label(kind: str, body: LabelIn):
    if kind not in KINDS:
        raise HTTPException(404)
    if KINDS[kind]["type"] == "pairwise" and body.value not in ("A", "B", "tie", None):
        raise HTTPException(400, "A, B or tie")
    if KINDS[kind]["type"] == "binary" and body.value not in (True, False, None):
        raise HTTPException(400, "true or false")
    return {"judged": save_label(kind, body.key, body.value)}


@app.get("/")
def page():
    return FileResponse(HERE / "label.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8770)
