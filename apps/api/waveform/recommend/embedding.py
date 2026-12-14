"""Embedding port with a pinned local MiniLM ONNX adapter. No network at inference."""
import json
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import numpy as np

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
VERSION = "minilm-1110a243-quint8-avx2-mean-v1"


class EmbeddingProvider(Protocol):
    def encode(self, texts: list[str]) -> np.ndarray: ...


class MiniLMEmbedding:
    def __init__(self, directory: str):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        directory = Path(directory)
        if not (directory / "model.onnx").is_file():
            raise RuntimeError("Local MiniLM artifacts are missing; rebuild the image with internet access once")
        manifest = json.loads((directory / "manifest.json").read_text())
        if manifest["embedding_version"] != VERSION:
            raise RuntimeError("Embedding model version mismatch; rebuild and re-ingest explicitly")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(directory / "model.onnx"), options, providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, 384), dtype=np.float32)
        encoded = self.tokenizer.encode_batch(texts)
        feed = {
            "input_ids": np.asarray([item.ids for item in encoded], dtype=np.int64),
            "attention_mask": np.asarray([item.attention_mask for item in encoded], dtype=np.int64),
            "token_type_ids": np.asarray([item.type_ids for item in encoded], dtype=np.int64),
        }
        hidden = self.session.run(None, {item.name: feed[item.name] for item in self.session.get_inputs()})[0]
        mask = feed["attention_mask"][..., None].astype(np.float32)
        pooled = (hidden * mask).sum(axis=1) / mask.sum(axis=1).clip(min=1e-9)
        normalized = pooled / np.linalg.norm(pooled, axis=1, keepdims=True).clip(min=1e-9)
        if normalized.shape != (len(texts), 384) or not np.isfinite(normalized).all():
            raise RuntimeError("MiniLM returned invalid embeddings")
        return normalized.astype(np.float32)


@lru_cache(maxsize=1)
def get_embedding_provider(directory: str) -> EmbeddingProvider:
    return MiniLMEmbedding(directory)
