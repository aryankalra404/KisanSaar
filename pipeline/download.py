"""Download the KCC transcripts parquet from Hugging Face into data/raw/.

Source: Omegaindebt/Kisan_Call_Centre_Transcripts (a copy of the Kisan Call
Centre data published by MoA&FW on data.gov.in / AIKosh). No model is used.
"""
from pathlib import Path

from huggingface_hub import hf_hub_download

REPO = "Omegaindebt/Kisan_Call_Centre_Transcripts"
FILE = "data/train-00000-of-00001.parquet"
OUT = Path(__file__).resolve().parent.parent / "data" / "raw"


def main() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = hf_hub_download(REPO, FILE, repo_type="dataset", local_dir=OUT)
    print(path)
    return Path(path)


if __name__ == "__main__":
    main()
