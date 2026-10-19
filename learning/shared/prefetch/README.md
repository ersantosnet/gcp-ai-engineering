# Prefetch registry

One JSON file per folder (`NN.json`) listing every public dataset or model that folder's notebooks download. [`shared/tools/prefetch.py`](../tools/prefetch.py) reads these files and fills `learning/.cache/downloads/` once, so notebooks — and CI — then run offline:

```bash
uv run python shared/tools/prefetch.py --folders 01 02   # or no flag for everything
uv run python shared/tools/prefetch.py --list
```

Rules: every entry has a `why` (which notebook needs it, plus the license when known); prefer small assets; the folder README's *Data and model licenses* table names the license of each one.
