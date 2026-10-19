#!/usr/bin/env python3
"""Download every public dataset / model the notebooks need, once, into ``learning/.cache/downloads``.

Run it once with network access; afterwards notebooks (and CI) run offline from the cache::

    uv run python shared/tools/prefetch.py                 # everything registered
    uv run python shared/tools/prefetch.py --folders 01 02 # only what folders 01 and 02 need
    uv run python shared/tools/prefetch.py --list          # show the registry without downloading

The registry is one JSON file per folder in ``shared/prefetch/NN.json`` (a list of entries)::

    {"kind": "openml", "data_id": 42165, "why": "Ames Housing (01/01)"}
    {"kind": "openml", "name": "titanic", "version": 1}
    {"kind": "sklearn", "fetch": "fetch_20newsgroups", "kwargs": {"subset": "all"}}
    {"kind": "tiktoken", "encodings": ["cl100k_base", "o200k_base"]}
    {"kind": "url", "url": "https://...", "filename": "x.jsonl", "subdir": "text", "sha256": null}
    {"kind": "hf_model", "repo_id": "sentence-transformers/all-MiniLM-L6-v2"}
    {"kind": "hf_dataset", "path": "openai/gsm8k", "name": "main", "split": "test"}
    {"kind": "torchvision", "dataset": "FashionMNIST"}
    {"kind": "torchvision_weights", "weights": "MobileNet_V3_Small_Weights.DEFAULT"}

Every entry needs a ``why`` (which notebook uses it) and should name its license in the folder README.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REGISTRY_DIR = Path(__file__).resolve().parents[1] / "prefetch"
# Weight formats we never need on CPU (keeps downloads small); entries can override.
DEFAULT_HF_IGNORE = ["*.bin", "*.h5", "*.msgpack", "*.ot", "*.onnx", "onnx/*", "openvino/*", "*.tflite",
                     "coreml/*", "*.mlmodel", "*.gguf", "rust_model*", "flax_model*", "tf_model*"]


def load_registry(folders: list[str] | None) -> list[tuple[str, dict]]:
    entries: list[tuple[str, dict]] = []
    for path in sorted(REGISTRY_DIR.glob("*.json")):
        folder = path.stem
        if folders and folder not in folders:
            continue
        for entry in json.loads(path.read_text(encoding="utf-8")):
            entries.append((folder, entry))
    return entries


def describe(entry: dict) -> str:
    kind = entry["kind"]
    key = {"openml": entry.get("data_id") or f"{entry.get('name')} v{entry.get('version', 'active')}",
           "sklearn": entry.get("fetch"), "tiktoken": ",".join(entry.get("encodings", [])),
           "url": entry.get("filename") or entry.get("url"), "hf_model": entry.get("repo_id"),
           "hf_dataset": f"{entry.get('path')}{'/' + entry['name'] if entry.get('name') else ''}",
           "torchvision": entry.get("dataset"), "torchvision_weights": entry.get("weights")}.get(kind, "?")
    return f"{kind}:{key}"


def fetch(entry: dict) -> str:
    """Download one entry; returns a short detail string. Raises on failure."""
    import learnkit  # noqa: F401 - sets every cache directory before the libraries are imported

    kind = entry["kind"]
    if kind == "openml":
        from sklearn.datasets import fetch_openml

        kwargs = {"as_frame": True, "parser": "auto"}
        if "data_id" in entry:
            bunch = fetch_openml(data_id=entry["data_id"], **kwargs)
        else:
            bunch = fetch_openml(name=entry["name"], version=entry.get("version", "active"), **kwargs)
        return f"{bunch.frame.shape if bunch.frame is not None else bunch.data.shape}"
    if kind == "sklearn":
        import sklearn.datasets as skd

        result = getattr(skd, entry["fetch"])(**entry.get("kwargs", {}))
        data = getattr(result, "data", result)
        return f"{getattr(data, 'shape', len(data) if hasattr(data, '__len__') else '')}"
    if kind == "tiktoken":
        import tiktoken

        sizes = [f"{name}={tiktoken.get_encoding(name).n_vocab}" for name in entry["encodings"]]
        return ", ".join(sizes)
    if kind == "url":
        from learnkit.data import download

        path = download(entry["url"], entry.get("filename"), sha256=entry.get("sha256"), subdir=entry.get("subdir", "files"))
        return f"{path.stat().st_size / 1e6:.1f} MB"
    if kind == "hf_model":
        from huggingface_hub import snapshot_download

        path = snapshot_download(entry["repo_id"], revision=entry.get("revision"),
                                 allow_patterns=entry.get("allow_patterns"),
                                 ignore_patterns=entry.get("ignore_patterns", DEFAULT_HF_IGNORE))
        size = sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file())
        return f"{size / 1e6:.1f} MB"
    if kind == "hf_dataset":
        import datasets

        ds = datasets.load_dataset(entry["path"], entry.get("name"), split=entry.get("split"))
        return f"{len(ds)} rows" if hasattr(ds, "__len__") else str(ds)
    if kind == "torchvision":
        import torchvision.datasets as tvd
        from learnkit.paths import DOWNLOADS_DIR

        cls = getattr(tvd, entry["dataset"])
        for train in (True, False):
            cls(root=str(DOWNLOADS_DIR / "torchvision"), train=train, download=True)
        return "train + test"
    if kind == "torchvision_weights":
        import torchvision.models as tvm

        weights = tvm.get_weight(entry["weights"])  # e.g. "MobileNet_V3_Small_Weights.DEFAULT"
        state = weights.get_state_dict(progress=False)  # cached under $TORCH_HOME/hub/checkpoints
        return f"{sum(v.numel() for v in state.values()) / 1e6:.1f}M parameters"
    raise ValueError(f"unknown kind {kind!r}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folders", nargs="*", help="only these folder numbers (e.g. 01 02)")
    ap.add_argument("--list", action="store_true", help="list the registry and exit")
    args = ap.parse_args(argv)
    entries = load_registry(args.folders)
    if args.list:
        for folder, entry in entries:
            print(f"{folder}  {describe(entry):60s} {entry.get('why', '')}")
        return 0
    failures = 0
    for folder, entry in entries:
        start = time.perf_counter()
        try:
            detail = fetch(entry)
            print(f"✅ {folder} {describe(entry):55s} {time.perf_counter() - start:6.1f}s  {detail}", flush=True)
        except Exception as err:  # noqa: BLE001 - report and continue with the next asset
            failures += 1
            print(f"❌ {folder} {describe(entry):55s} {type(err).__name__}: {err}"[:400], flush=True)
    print(f"\n{len(entries) - failures} fetched, {failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
