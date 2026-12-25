"""Fetch pinned data files only. Never load remote model code."""
from hashlib import file_digest
from pathlib import Path
from subprocess import run
from tempfile import NamedTemporaryFile

MODELS = {
    "embed": ("sentence-transformers/all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
              "53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db"),
    "rank": ("cross-encoder/ms-marco-MiniLM-L6-v2", "233902d25c440f23af6f7d6e94d2946bac0bee0a",
             "821d1aa69520101d6e0737f78a042ae25b19e5cb9160701909d10434f4aeb0ae"),
    "generate": ("Qwen/Qwen2.5-0.5B-Instruct", "7ae557604adf67be50417f59c2c2f167def9a775",
                 "fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe"),
}
ROOT = Path(__file__).resolve().parent / "weights"


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def fetch():
    for task, (repo, revision, expected) in MODELS.items():
        folder = ROOT / task
        folder.mkdir(parents=True, exist_ok=True)
        for name in ("config.json", "tokenizer.json", "tokenizer_config.json", "model.safetensors"):
            target = folder / name
            check = expected if name.endswith("safetensors") else None
            if target.exists() and (not check or digest(target) == check):
                continue
            with NamedTemporaryFile(dir=folder, delete_on_close=False) as f:
                temp = Path(f.name)
                f.close()
                run(["curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
                     "--max-time", "600", "--retry", "2", "-o", temp,
                     f"https://huggingface.co/{repo}/resolve/{revision}/{name}"], check=True)
                if check and digest(temp) != check:
                    raise ValueError(f"Checksum mismatch for {repo}")
                temp.replace(target)
            print(task, name, target.stat().st_size, flush=True)


if __name__ == "__main__":
    fetch()
