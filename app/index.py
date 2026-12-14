"""Loads the cleaned corpus and stored vectors once, and runs cosine search.

Vectors are unit length, so cosine similarity is a dot product. They stay in
float16 and are scored in float32 chunks to keep memory low. Rows that the
(resumable) embedding job hasn't reached yet are skipped.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd

from app.param2 import dev_mode

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CHUNK = 32768


def _load_vecs(name: str) -> tuple[np.ndarray | None, np.ndarray | None]:
    d = ROOT / "vectors" / ("dev" if dev_mode() else "param2")
    vp, dp = d / f"{name}.f16.npy", d / f"{name}.done.npy"
    if not vp.exists():
        return None, None
    return np.load(vp, mmap_mode="r"), np.load(dp)


@dataclass
class Index:
    questions: pd.DataFrame
    answers: pd.DataFrame
    calls: pd.DataFrame
    totals: pd.DataFrame
    qvec: np.ndarray | None
    qdone: np.ndarray | None
    avec: np.ndarray | None
    adone: np.ndarray | None
    meta: dict = field(default_factory=dict)

    @classmethod
    def load(cls) -> "Index":
        questions = pd.read_parquet(DATA / "questions.parquet")
        answers = pd.read_parquet(DATA / "answers.parquet")
        calls = pd.read_parquet(DATA / "calls.parquet")
        totals = pd.read_parquet(DATA / "totals.parquet")
        qvec, qdone = _load_vecs("questions")
        avec, adone = _load_vecs("answers")
        if qvec is not None:  # load question vectors into RAM: they're scanned on every query
            qvec = np.ascontiguousarray(qvec)
        return cls(questions, answers, calls, totals, qvec, qdone, avec, adone)

    @property
    def ready(self) -> bool:
        return self.qvec is not None

    @cached_property
    def answers_by_qid(self) -> dict[int, np.ndarray]:
        """qid -> row positions in `answers`."""
        order = np.argsort(self.answers["qid"].to_numpy(), kind="stable")
        qids = self.answers["qid"].to_numpy()[order]
        starts = np.flatnonzero(np.r_[True, qids[1:] != qids[:-1]])
        ends = np.r_[starts[1:], len(qids)]
        return {int(qids[s]): order[s:e] for s, e in zip(starts, ends)}

    @cached_property
    def call_counts(self) -> np.ndarray:
        """Number of kept calls per qid (how often a question was asked)."""
        return np.bincount(self.calls["qid"].to_numpy(), minlength=len(self.questions))

    def question_scores(self, v: np.ndarray) -> np.ndarray:
        """Cosine similarity of `v` to every question; -1 where not embedded yet."""
        v = np.asarray(v, np.float32)
        out = np.empty(len(self.qvec), np.float32)
        for s in range(0, len(self.qvec), CHUNK):
            out[s : s + CHUNK] = self.qvec[s : s + CHUNK].astype(np.float32) @ v
        out[~self.qdone] = -1.0
        return out

    def answer_vectors(self, tids: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(vectors, embedded-mask) for answer-text ids."""
        if self.avec is None:
            return np.zeros((len(tids), 1), np.float32), np.zeros(len(tids), bool)
        return self.avec[tids].astype(np.float32), self.adone[tids]


_INDEX: Index | None = None


def get_index() -> Index:
    global _INDEX
    if _INDEX is None:
        _INDEX = Index.load()
    return _INDEX
