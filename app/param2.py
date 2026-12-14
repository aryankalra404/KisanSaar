"""The ONLY place KisanSaar calls a model: Param 2 Embedding (BharatGen).

Every model call in the product goes through `embed_texts` below, so
`grep -rnE "embed_texts|Param2Client|embed_query|query_vectors" app pipeline eval`
finds them all. See docs/MODEL_CALLS.md (MC-1 .. MC-5).

The API shape is not public until 16 Dec, 6 pm IST. The request/response
handling accepts the common shapes and is configured from .env:

  PARAM2_API_URL        full embeddings endpoint
  PARAM2_API_KEY        team key (never commit it)
  PARAM2_MODEL          optional model name sent in the body
  PARAM2_BATCH          texts per request (default 32)
  PARAM2_MAX_CHARS      truncate inputs to this many characters (default 2000)
  PARAM2_QUERY_PREFIX   optional prefix for queries   (e.g. "query: ")
  PARAM2_DOC_PREFIX     optional prefix for documents (e.g. "passage: ")
  PARAM2_AUTH_HEADER    header name for the key (default Authorization)
  PARAM2_AUTH_SCHEME    scheme before the key (default Bearer; empty for raw)

Development without the key: set KISANSAAR_DEV_EMBED=1 to use a hashing
vectoriser (app/dev_embed.py). It is NOT a model and NOT cross-lingual;
it only lets the plumbing run. The UI shows a DEV MODE banner while it is
on, and it must be off for the submission.
"""
from __future__ import annotations

import hashlib
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Literal

import httpx
import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

Kind = Literal["query", "doc"]


def dev_mode() -> bool:
    return os.getenv("KISANSAAR_DEV_EMBED", "") == "1"


def api_configured() -> bool:
    return bool(os.getenv("PARAM2_API_URL")) and bool(os.getenv("PARAM2_API_KEY"))


def embedder_name() -> str:
    if dev_mode():
        return "dev-hash (NOT Param 2)"
    return "param2-embedding"


def _normalise(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float32)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    n[n == 0] = 1.0
    return v / n


def _parse(payload) -> list[list[float]]:
    """Accept the usual embedding-API response shapes."""
    if isinstance(payload, dict):
        if "data" in payload:  # OpenAI style
            items = sorted(payload["data"], key=lambda d: d.get("index", 0))
            return [d["embedding"] for d in items]
        for key in ("embeddings", "vectors", "embedding", "output", "result"):
            if key in payload:
                return _parse(payload[key])
    if isinstance(payload, list):
        if payload and isinstance(payload[0], (int, float)):
            return [payload]
        if payload and isinstance(payload[0], dict):
            return [d.get("embedding") or d.get("vector") for d in payload]
        return payload
    raise ValueError(f"Unrecognised embedding response: {str(payload)[:200]}")


class Param2Client:
    def __init__(self) -> None:
        self.url = os.getenv("PARAM2_API_URL", "")
        self.key = os.getenv("PARAM2_API_KEY", "")
        self.model = os.getenv("PARAM2_MODEL", "")
        self.batch = int(os.getenv("PARAM2_BATCH", "32"))
        self.max_chars = int(os.getenv("PARAM2_MAX_CHARS", "2000"))
        self.prefix = {"query": os.getenv("PARAM2_QUERY_PREFIX", ""), "doc": os.getenv("PARAM2_DOC_PREFIX", "")}
        header = os.getenv("PARAM2_AUTH_HEADER", "Authorization")
        scheme = os.getenv("PARAM2_AUTH_SCHEME", "Bearer")
        self.headers = {header: f"{scheme} {self.key}".strip(), "Content-Type": "application/json"}
        self.http = httpx.Client(timeout=60)
        self.calls = 0  # HTTP requests made (for E4)

    def _post(self, texts: list[str]) -> np.ndarray:
        body: dict = {"input": texts}
        if self.model:
            body["model"] = self.model
        delay = 1.0
        for attempt in range(8):
            try:
                r = self.http.post(self.url, json=body, headers=self.headers)
                if r.status_code == 429 or r.status_code >= 500:
                    raise httpx.HTTPStatusError(f"HTTP {r.status_code}", request=r.request, response=r)
                r.raise_for_status()
                self.calls += 1
                vecs = _parse(r.json())
                if len(vecs) != len(texts):
                    raise ValueError(f"asked for {len(texts)} vectors, got {len(vecs)}")
                return np.asarray(vecs, dtype=np.float32)
            except (httpx.HTTPError, ValueError) as e:
                if attempt == 7:
                    raise
                retry_after = None
                if isinstance(e, httpx.HTTPStatusError) and e.response is not None:
                    retry_after = e.response.headers.get("retry-after")
                time.sleep(float(retry_after) if retry_after else delay)
                delay = min(delay * 2, 60)
        raise RuntimeError("unreachable")

    def embed(self, texts: list[str], kind: Kind) -> np.ndarray:
        pre = self.prefix[kind]
        prepared = [(pre + (t or " "))[: self.max_chars] for t in texts]
        out = [self._post(prepared[i : i + self.batch]) for i in range(0, len(prepared), self.batch)]
        return _normalise(np.vstack(out)) if out else np.zeros((0, 0), np.float32)


_client: Param2Client | None = None
_dev = None


def embed_texts(texts: list[str], kind: Kind) -> np.ndarray:
    """THE model call. Returns unit-length float32 vectors, one per text."""
    global _client, _dev
    if dev_mode():
        from app.dev_embed import DevHashEmbedder

        _dev = _dev or DevHashEmbedder()
        return _normalise(_dev.embed(texts))
    if not api_configured():
        raise RuntimeError("Param 2 API not configured (PARAM2_API_URL / PARAM2_API_KEY in .env)")
    _client = _client or Param2Client()
    return _client.embed(texts, kind)


# ---------------------------------------------------------------- query cache
class QueryCache:
    """sqlite cache of query vectors, so cached queries cost 0 model calls and
    keep working after the API ends (17 Dec, 6 pm IST)."""

    def __init__(self, path: Path | None = None) -> None:
        path = path or ROOT / "cache" / f"queries-{'dev' if dev_mode() else 'param2'}.sqlite"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS q (key TEXT PRIMARY KEY, text TEXT, vec BLOB)")
        self.lock = threading.Lock()

    @staticmethod
    def key(text: str) -> str:
        return hashlib.sha1(" ".join(text.split()).lower().encode()).hexdigest()

    def get(self, text: str) -> np.ndarray | None:
        row = self.db.execute("SELECT vec FROM q WHERE key=?", (self.key(text),)).fetchone()
        return np.frombuffer(row[0], dtype=np.float32) if row else None

    def put(self, text: str, vec: np.ndarray) -> None:
        with self.lock:
            self.db.execute(
                "INSERT OR REPLACE INTO q VALUES (?,?,?)",
                (self.key(text), text, np.asarray(vec, np.float32).tobytes()),
            )
            self.db.commit()

    def embed_query(self, text: str) -> tuple[np.ndarray, int]:
        """Returns (vector, model calls used: 0 if cached else 1).  MC-3."""
        v = self.get(text)
        if v is not None:
            return v, 0
        v = embed_texts([text], "query")[0]
        self.put(text, v)
        return v, 1
