"""One-time download of the GGUF weights from Hugging Face.

Run:  python -m src.llm.download

Reads MODEL_REPO and MODEL_FILE from the environment (.env). Large quants
are split into shards (name-00001-of-00002.gguf); all shards are fetched
and llama.cpp loads the rest from the first one.
"""
import re
import sys

from src.llm import client

SHARD = re.compile(r"^(?P<stem>.+)-(?P<index>\d{5})-of-(?P<total>\d{5})\.gguf$")


def files_to_fetch(name: str) -> list[str]:
    """The file itself, or every shard when it is one part of a split model."""
    match = SHARD.match(name)

    if not match:
        return [name]

    total = int(match["total"])
    return [f"{match['stem']}-{i:05d}-of-{match['total']}.gguf"
            for i in range(1, total + 1)]


def main() -> int:
    name = client.model_file()

    if name is None:
        print("Set MODEL_FILE in .env to the Q4_K_M .gguf file name from "
              f"{client.model_repo()} first.")
        print(f"Reason: {client.env_diagnosis()}")
        return 1

    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        print("Install huggingface_hub first: pip install huggingface_hub")
        return 1

    client.MODELS_DIR.mkdir(parents=True, exist_ok=True)

    for filename in files_to_fetch(name):
        print(f"Downloading {filename} from {client.model_repo()} ...")
        hf_hub_download(repo_id=client.model_repo(), filename=filename,
                        local_dir=client.MODELS_DIR)

    print(f"Model saved in {client.MODELS_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
