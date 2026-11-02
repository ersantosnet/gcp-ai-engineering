---
name: wget-url-extractor
description: Extracts all sub-page URLs from a target website or documentation base URL (e.g., https://docs.cloud.google.com/bigquery/docs/) using GNU wget --spider recursive crawling and generates a structured, deduplicated JSON URL manifest pre-partitioned for NotebookLM creation. Use whenever the user provides a URL to extract links from or asks to prepare URLs for creating NotebookLM notebooks.
---

# `wget-url-extractor` — GNU Wget Recursive URL Extractor Skill

This workspace skill uses **GNU `wget` in non-downloading recursive spider mode (`wget --spider`)** to discover, filter, canonicalize, and export all sub-page URLs under a target documentation URL into a structured `.json` file ready for creating **NotebookLM** notebooks.

---

## 1. When to Use This Skill

Activate this skill whenever:
1. The user provides a base URL (such as `https://docs.cloud.google.com/bigquery/docs/`, `https://scikit-learn.org/stable/modules/`, or any technical documentation portal) and asks to extract its sub-URLs into a `.json` file.
2. You are preparing a URL list to create one or more partitioned **NotebookLM** notebooks (in tandem with the `notebooklm` skill at [`/usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md`](file:///usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md)).

---

## 2. How the `wget --spider` Method Works

Grounded in the **GNU Wget Recursive Spidering** methodology:
- **Zero Disk Payload (`--spider`):** Instructs `wget` to act as a web spider that checks URL existence and parses HTML `<a href="...">` links without saving any `.html` or binary files to disk.
- **Strict Scope Containment (`--no-parent` & `--domains=<domain>`):** Confines recursive link traversal strictly to the target domain and the sub-directory hierarchy below the seed URL (e.g., if the seed is `https://docs.cloud.google.com/bigquery/docs/`, `wget` will never ascend to `https://docs.cloud.google.com/compute/` or external domains).
- **Asset Exclusion (`--reject`):** Automatically rejects static media, archives, fonts, and stylesheets (`zip,tar,gz,pdf,png,jpg,jpeg,gif,svg,ico,css,js,woff,woff2,mp4`) so only documentation pages are collected.
- **Canonical Deduplication:** Strips `#fragment` anchors and optional tracking query strings (`?hl=`, `?utm_*`), filters strictly to the seed URL path prefix, and partitions the sorted unique URLs into **300-URL NotebookLM partitions** (and **50-URL ingestion batches**).

---

## 3. Running the Helper Script (`extract_urls_wget.py`)

Always use the bundled Python CLI script [`.gemini/skills/wget-url-extractor/scripts/extract_urls_wget.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/wget-url-extractor/scripts/extract_urls_wget.py) to run `wget` safely (`shell=False`) and generate the `.json` file:

```bash
python3 .gemini/skills/wget-url-extractor/scripts/extract_urls_wget.py \
  --url "https://docs.cloud.google.com/bigquery/docs/" \
  --output "docs/url-manifests/bigquery-docs-urls.json" \
  --max-depth 3 \
  --max-urls 1500 \
  --wait 0.2 \
  --timeout 180
```

### CLI Options Reference

| Argument | Default | Description |
| :--- | :--- | :--- |
| `--url` | *(Required)* | The base/seed URL to spider (e.g. `https://docs.cloud.google.com/bigquery/docs/`). |
| `--output` | `docs/url-manifests/<domain>-<slug>.json` | Destination path for the generated JSON file. |
| `--max-depth` | `3` | Maximum recursion depth (`--level` in `wget`). Use `0` for infinite depth. |
| `--max-urls` | `1500` | Stop spidering early once this many unique matching sub-page URLs have been discovered (`0` for unlimited). |
| `--wait` | `0.2` | Polite delay (in seconds) between requests (`--wait` + `--random-wait`). |
| `--timeout` | `180` | Maximum wall-clock seconds to allow `wget` to run before gracefully terminating and writing all discovered URLs to the JSON file. |
| `--keep-query` | `False` | By default, query strings (`?foo=bar`) are stripped to canonicalize documentation pages. Pass `--keep-query` if the site uses query params for page routing. |
| `--partition-size` | `300` | Number of URLs per NotebookLM partition (`notebooklm_partitions` array in the JSON output; supports up to `600` for consolidated notebooks). |
| `--include-regex` | `""` | Optional regex filter that discovered URLs must match (e.g. filtering strictly to `ml-*.html`, `mllib-*.html`, and `pyspark.ml` Python API docs). |
| `--exclude-regex` | `""` | Optional regex filter to exclude matching URLs (e.g. excluding Scala/Java/R API docs or `/v1beta1/` endpoints). |
| `--notebook-title` | `""` | Custom title prefix for the generated NotebookLM partition(s). |
| `--devsite-nav-section` | `[]` | Repeatable DevSite `devsite-book-nav` top-level heading name (e.g. `--devsite-nav-section Govern`) for flat Cloud Docs topic hubs where sibling pages share a parent prefix (`/bigquery/docs/<slug>`). |
| `--include-body-links` | `False` | Also extract same-domain documentation links inside `div.devsite-article-body` (e.g. `/knowledge-catalog/docs/*` bridge links on a BigQuery hub page). |
| `--nav-slug-regex` | `""` | Optional regex to include matching sibling links from the broader DevSite `devsite-book-nav`. |
| `--hub-only` | `False` | Skip parent-directory recursive `wget --spider` when extracting a scoped DevSite topic hub. |
| `--merge-manifest` | `""` | Optional path to an existing domain URL manifest JSON from which to merge matching API/SQL reference URLs via `--merge-manifest-regex`. |
| `--merge-manifest-regex` | `""` | Regex filter applied to URLs merged from `--merge-manifest`. |
| `--extra-tab-url` | `[]` | Repeatable DevSite tab entrypoint URL (e.g. `.../guides/lightning-engine`, `.../reference/rest`, `.../resources`, or `URL::LOCAL_HTML` for offline tests) to harvest full `devsite-book-nav` trees across multi-tab portals. |
| `--include-external-body-links` | `False` | When `--include-body-links` is set, also keep technical external ecosystem references inside `div.devsite-article-body` (e.g. Apache Gluten, Meta Velox, Terraform Registry, Cloud Blog) while excluding `console.cloud.google.com` UI links. |
| `--path-prefix` | `""` | Optional explicit path prefix override (e.g. `/managed-spark/`) when a portal spans sibling paths like `/managed-spark/docs` and `/managed-spark/pricing`. |

---

## 4. Output JSON Schema

The script generates a clean `.json` file with the following structure:

```json
{
  "seed_url": "https://docs.cloud.google.com/bigquery/docs/",
  "domain": "docs.cloud.google.com",
  "path_prefix": "/bigquery/docs/",
  "method": "wget_spider",
  "wget_command": "wget --spider --recursive --no-verbose --no-parent ...",
  "extracted_at": "2026-09-22T02:10:00Z",
  "elapsed_seconds": 14.52,
  "timed_out_or_capped": false,
  "total_unique_urls": 245,
  "notebooklm_partition_size": 300,
  "notebooklm_partitions_count": 1,
  "urls": [
    "https://docs.cloud.google.com/bigquery/docs/",
    "https://docs.cloud.google.com/bigquery/docs/introduction"
  ],
  "notebooklm_partitions": [
    {
      "partition_index": 1,
      "suggested_notebook_title": "docs.cloud.google.com — bigquery-docs (Part 1/1)",
      "url_count": 245,
      "urls": [
        "https://docs.cloud.google.com/bigquery/docs/",
        "https://docs.cloud.google.com/bigquery/docs/introduction"
      ]
    }
  ]
}
```

---

## 5. Handoff Workflow to Create NotebookLMs

Once the JSON file is generated:
1. Present a concise summary of `total_unique_urls` and `notebooklm_partitions_count` to the user, along with a clickable link to the generated `.json` file.
2. When the user is ready to create NotebookLM notebooks from the JSON file, read the [`notebooklm` skill](file:///usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md) and iterate through `notebooklm_partitions` to create each notebook (`notebooklm create "<suggested_notebook_title>"`) and ingest the URLs (`notebooklm source add -n <id> <url>`).
