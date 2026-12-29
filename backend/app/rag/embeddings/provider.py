"""Local CPU inference. Loading never downloads files or sends text."""
from functools import lru_cache
import os
import re
import time
from threading import Lock
from typing import Protocol

import numpy as np
import httpx

from .model import DIM, FILES, MODEL, REVISION, ROOT, valid

LOCK = Lock()


class Provider(Protocol):
    name: str
    revision: str

    def encode(self, texts: list[str]) -> np.ndarray: ...


def normalize(values, count):
    array = np.asarray(values, dtype=np.float32)
    if array.shape != (count, DIM) or not np.isfinite(array).all():
        raise ValueError("Invalid embedding output")
    lengths = np.linalg.norm(array, axis=1, keepdims=True)
    if not np.isfinite(lengths).all() or (lengths < 1e-8).any():
        raise ValueError("Invalid embedding norm")
    return array / lengths


class MiniLM:
    name = MODEL
    revision = REVISION + "-mean-v1"

    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for name in FILES:
            if not valid(ROOT / name.split("/")[-1], name):
                raise RuntimeError("Install the pinned MiniLM files")
        self.tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.log_severity_level = 4
        self.session = ort.InferenceSession(str(ROOT / "model.onnx"), opts,
                                            providers=["CPUExecutionProvider"])

    def encode(self, texts):
        # Preserve long complaints with non-overlapping windows and length-weighted pooling.
        chunks = []
        for i, text in enumerate(texts):
            ids = self.tokenizer.encode(text, add_special_tokens=False).ids
            if not ids:
                raise ValueError("Empty embedding input")
            for start in range(0, len(ids), 254):
                chunks.append((i, [101, *ids[start:start+254], 102]))
        sums = np.zeros((len(texts), DIM), dtype=np.float32)
        for start in range(0, len(chunks), 16):
            batch = chunks[start:start+16]
            ids = np.zeros((len(batch), max(len(c) for _, c in batch)), dtype=np.int64)
            mask = np.zeros_like(ids)
            for j, (_, chunk) in enumerate(batch):
                ids[j, :len(chunk)] = chunk
                mask[j, :len(chunk)] = 1
            output = self.session.run(None, {"input_ids": ids, "attention_mask": mask,
                                             "token_type_ids": np.zeros_like(ids)})[0]
            for j, (i, chunk) in enumerate(batch):
                sums[i] += output[j, :len(chunk)].sum(axis=0)
        return normalize(sums, len(texts))


@lru_cache(maxsize=1)
def local():
    return MiniLM()


class Loopback:
    """Optional OpenAI-compatible server on this computer. Never follow redirects."""
    def __init__(self):
        self.url = os.getenv("EMBEDDING_URL", "")
        self.name = os.getenv("EMBEDDING_MODEL", "")
        self.revision = "api-" + os.getenv("EMBEDDING_REVISION", "")
        if not (re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}/v1/embeddings", self.url)
                and self.name and self.revision != "api-"):
            raise ValueError("Missing local API configuration")

    def encode(self, texts):
        with httpx.Client(timeout=20, trust_env=False) as client:
            for attempt in range(3):
                response = client.post(self.url, json={"model":self.name,"input":texts})
                if response.status_code not in (429,502,503,504) or attempt == 2:
                    response.raise_for_status()
                    break
                delay = response.headers.get("retry-after", "")
                if delay and (not delay.isdecimal() or int(delay)>5):
                    response.raise_for_status()
                time.sleep(int(delay) if delay else 2**attempt)
        data = response.json()
        if data.get("model") != self.name:
            raise ValueError("Model mismatch")
        rows = sorted(data["data"], key=lambda row: row["index"])
        if [r["index"] for r in rows] != list(range(len(texts))):
            raise ValueError("Embedding order mismatch")
        return normalize([r["embedding"] for r in rows], len(texts))


def configured():
    mode = os.getenv("EMBEDDING_PROVIDER", "local")
    if mode == "local":
        return MiniLM
    if mode == "loopback":
        return Loopback()
    raise ValueError("Unknown embedding provider")


def embed(texts, provider: Provider | None = None):
    with LOCK:
        selected = provider or configured()
        model = local() if selected is MiniLM else selected
        return normalize(model.encode(texts), len(texts))


def preview():
    texts = ["My application closes suddenly after launching.",
             "The app crashes immediately after startup.",
             "I was charged twice for a subscription."]
    vectors = embed(texts)
    return {"examples": texts, "similarity": (vectors[1:] @ vectors[0]).tolist()}
