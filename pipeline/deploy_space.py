"""Push the app code to a Hugging Face Space (Docker). The index itself comes
from the dataset repo at start-up (pipeline/artifacts.py).

  python -m pipeline.deploy_space <user>/KisanSaar <user>/kisansaar-index

Needs `huggingface-cli login` (write access). It sets the Space variable
KISANSAAR_ARTIFACTS_REPO. Add the secret HF_TOKEN (a *read-only* token) in the
Space settings yourself: this script never copies tokens.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = ["Dockerfile", "requirements.txt", "app/**", "web/**", "pipeline/**"]


def main(space: str, artifacts: str) -> None:
    from huggingface_hub import HfApi

    api = HfApi()
    api.create_repo(space, repo_type="space", space_sdk="docker", exist_ok=True)
    api.upload_file(path_or_fileobj=str(ROOT / "deploy" / "space_README.md"), path_in_repo="README.md", repo_id=space, repo_type="space")
    api.upload_folder(folder_path=str(ROOT), repo_id=space, repo_type="space", allow_patterns=CODE,
                      ignore_patterns=["**/__pycache__/**", "*.pyc"], commit_message="Deploy KisanSaar")
    api.add_space_variable(space, "KISANSAAR_ARTIFACTS_REPO", artifacts)
    print(f"Deployed: https://huggingface.co/spaces/{space}\n"
          "Now add the secret HF_TOKEN (read-only) in the Space settings, then restart the Space.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
