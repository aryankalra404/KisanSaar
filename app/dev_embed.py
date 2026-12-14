"""DEVELOPMENT STAND-IN for Param 2, used only before the API exists.

A hashing vectoriser over character 3-5-grams: plain counting and hashing,
NOT a model, and NOT cross-lingual (Punjabi text will not match English).
It exists so the pipeline, API and UI can run end to end before
16 Dec, 6 pm IST. Enabled only with KISANSAAR_DEV_EMBED=1. The submission
runs with it OFF, and the README says so.
"""
from __future__ import annotations

import zlib

import numpy as np

DIM = 512


class DevHashEmbedder:
    dim = DIM

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), DIM), dtype=np.float32)
        for i, t in enumerate(texts):
            t = f" {' '.join((t or '').lower().split())} "
            for n in (3, 4, 5):
                for j in range(len(t) - n + 1):
                    h = zlib.crc32(t[j : j + n].encode())
                    out[i, h % DIM] += 1.0 if (h >> 16) & 1 else -1.0
        return out
