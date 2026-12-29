import hashlib
from pathlib import Path

REVISION = "9217f5db79a29953eb74d5343926648285ec7e67"
SHA = "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
FILE = Path(__file__).resolve().parents[3]/".models"/"qwen2.5-0.5b-instruct-q4_k_m.gguf"


def valid(path):
    if not path.is_file():
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source,"sha256").hexdigest()==SHA


if __name__=="__main__" and not valid(FILE):
    import httpx
    FILE.parent.mkdir(exist_ok=True)
    temp = FILE.with_suffix(".part")
    url = f"https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/{REVISION}/{FILE.name}"
    with httpx.stream("GET",url,follow_redirects=True,timeout=120) as response:
        response.raise_for_status()
        with temp.open("wb") as out:
            for chunk in response.iter_bytes():
                out.write(chunk)
    if not valid(temp):
        raise SystemExit("Model checksum mismatch")
    temp.replace(FILE)
    print("Verified local Qwen file.")
