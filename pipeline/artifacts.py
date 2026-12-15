"""Move the built index between this machine and a Hugging Face dataset repo,
so the deployed Space can serve it (vectors are far too big for git).

  python -m pipeline.artifacts publish <user>/kisansaar-index   # after the Param 2 build
  python -m pipeline.artifacts fetch                            # on the Space, at start-up

`publish` uploads the cleaned corpus, the Param 2 vectors and the query cache
to a *private* dataset repo (needs `huggingface-cli login` or HF_TOKEN with
write access). It refuses dev stand-in vectors and vectors that don't match
the current corpus. `fetch` downloads them into place (needs HF_TOKEN with
read access, set as a Space secret) and skips files already there.
No model is called by either.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [
    *(f"data/{n}.parquet" for n in ("questions", "answers", "answer_texts", "calls", "totals")),
    *(f"vectors/param2/{t}{s}" for t in ("questions", "answers") for s in (".f16.npy", ".done.npy", ".json", ".keys.parquet")),
    "cache/queries-param2.sqlite",
]


def publish(repo: str) -> None:
    from huggingface_hub import HfApi

    if os.getenv("KISANSAAR_DEV_EMBED"):
        raise SystemExit("Refusing: KISANSAAR_DEV_EMBED is set. Only Param 2 vectors are published.")
    missing = [f for f in FILES if not (ROOT / f).exists()]
    if missing:
        raise SystemExit("Missing (build them first): " + ", ".join(missing))
    from app.index import Index

    idx = Index.load()  # raises if the vectors don't match the corpus
    print(f"index OK: {int(idx.qdone.sum()):,}/{len(idx.questions):,} questions, {int(idx.adone.sum()):,} answers embedded")
    api = HfApi()
    api.create_repo(repo, repo_type="dataset", private=True, exist_ok=True)
    api.upload_folder(folder_path=str(ROOT), repo_id=repo, repo_type="dataset", allow_patterns=FILES,
                      commit_message="KisanSaar index (Param 2)")
    print(f"published {len(FILES)} files to https://huggingface.co/datasets/{repo} (private)")


def fetch(repo: str | None = None) -> None:
    repo = repo or os.getenv("KISANSAAR_ARTIFACTS_REPO")
    todo = [f for f in FILES if not (ROOT / f).exists()]
    if not todo:
        print("artifacts already in place")
        return
    if not repo:
        raise SystemExit("Set KISANSAAR_ARTIFACTS_REPO (the dataset repo with the built index).")
    from huggingface_hub import snapshot_download

    snapshot_download(repo_id=repo, repo_type="dataset", local_dir=str(ROOT), allow_patterns=todo, token=os.getenv("HF_TOKEN"))
    still = [f for f in FILES if not (ROOT / f).exists()]
    if still:
        raise SystemExit("Download incomplete: " + ", ".join(still))
    print(f"fetched {len(todo)} files from {repo}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "publish" and len(sys.argv) == 3:
        publish(sys.argv[2])
    elif cmd == "fetch":
        fetch(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        raise SystemExit(__doc__)
