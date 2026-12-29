import hashlib
from pathlib import Path

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
DIM = 384
ROOT = Path(__file__).resolve().parents[3] / ".models" / REVISION
FILES = {"onnx/model.onnx": "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
         "tokenizer.json": "cb202bfe2e3c98645018a6d12f182a434c9d3e02"}


def valid(path, name):
    if not path.is_file():
        return False
    if name == "tokenizer.json":
        data = path.read_bytes()
        return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == FILES[name]
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == FILES[name]


def install():
    import httpx
    import time
    for name in FILES:
        dest = ROOT / Path(name).name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if valid(dest, name):
            continue
        tmp = dest.with_suffix(".part")
        for attempt in range(3):
            try:
                with httpx.stream("GET", f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}",
                                  follow_redirects=True, timeout=90) as response:
                    response.raise_for_status()
                    with tmp.open("wb") as stream:
                        for chunk in response.iter_bytes():
                            stream.write(chunk)
                if not valid(tmp, name):
                    raise SystemExit("Model file did not match the pinned revision.")
                tmp.replace(dest)
                break
            except httpx.HTTPError as error:
                if attempt == 2:
                    raise SystemExit(f"Download failed for {name}: {type(error).__name__}") from None
                time.sleep(2**attempt)
    print("Verified MiniLM model and tokenizer.")


if __name__ == "__main__":
    install()
