#!/usr/bin/env python3
"""Package and upload a relocatable Python 3.12 `venv-pack` archive for Managed Spark."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from spark_ml_lab.config import LabConfig  # noqa: E402
from spark_ml_lab.ledger import record_resource  # noqa: E402
from spark_ml_lab.preflight import GcpPreflightError, verify_gcp_preflight  # noqa: E402

DEFAULT_OBJECT_NAME = "envs/spark_ml_venv.tar.gz"


def upsert_env_key(env_file: Path, key: str, value: str) -> None:
    """Idempotently set `key=value` inside gitignored `workshops/apache-spark-ml/.env`."""
    if env_file.name == ".env.example":
        raise ValueError("Refusing to mutate committed `.env.example` template.")
    env_file.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    if env_file.is_file():
        lines = env_file.read_text(encoding="utf-8").splitlines()
    replaced = False
    updated: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith((f"{key}=", f"export {key}=")):
            updated.append(f"{key}={value}")
            replaced = True
        else:
            updated.append(line)
    if not replaced:
        updated.append(f"{key}={value}")
    env_file.write_text("\n".join(updated).rstrip() + "\n", encoding="utf-8")


def build_and_upload_venv_archive(
    config: LabConfig | None = None,
    *,
    venv_dir: Path | None = None,
    gcs_object: str = DEFAULT_OBJECT_NAME,
    update_dotenv: bool = True,
    dry_run: bool = False,
) -> str:
    """Pack the Python 3.12 workshop `.venv` via `venv-pack` and upload it to GCS staging."""
    dotenv_override = os.environ.get("DOTENV_PATH", "").strip()
    dotenv_target = (
        Path(dotenv_override).expanduser() if dotenv_override else (WORKSHOP_DIR / ".env")
    )
    cfg = (
        config
        if config is not None
        else (LabConfig.from_env() if dry_run else verify_gcp_preflight())
    )
    if not dry_run and not cfg.is_valid_project:
        raise GcpPreflightError(
            "GOOGLE_CLOUD_PROJECT is missing, invalid, or set to a template placeholder "
            f"({cfg.project_id!r}). Configure a valid GCP project ID first."
        )
    target_gcs_uri = f"gs://{cfg.gcs_staging_bucket}/{gcs_object.lstrip('/')}"

    if dry_run:
        print(
            f"[DRY-RUN] Planned venv-pack upload -> "
            f"gs://{cfg.masked_project_id}-spark-staging/{gcs_object.lstrip('/')}"
        )
        return target_gcs_uri

    source_venv = (venv_dir or (WORKSHOP_DIR / ".venv")).expanduser().resolve()
    if not source_venv.is_dir():
        raise FileNotFoundError(f"Workshop virtual environment not found: {source_venv}")

    import venv_pack
    from google.cloud import storage

    with tempfile.TemporaryDirectory(prefix="spark_ml_venv_pack_") as tmp_dir:
        archive_path = Path(tmp_dir) / "spark_ml_venv.tar.gz"
        venv_pack.pack(
            prefix=str(source_venv),
            output=str(archive_path),
            force=True,
            exclude=[
                "*.pyc",
                "__pycache__",
                "share/jupyter/*",
                "share/man/*",
                "include/*",
            ],
        )

        storage_client = storage.Client(project=cfg.project_id)
        bucket = storage_client.bucket(cfg.gcs_staging_bucket)
        blob = bucket.blob(gcs_object.lstrip("/"))
        blob.upload_from_filename(str(archive_path), timeout=600)

    record_resource(
        kind="gcs_prefix",
        resource_id=target_gcs_uri,
        owner_tag="bootstrap",
        metadata={"project_id": cfg.project_id, "bucket": cfg.gcs_staging_bucket},
    )

    if update_dotenv:
        upsert_env_key(dotenv_target, "VENV_ARCHIVE_GCS_URI", target_gcs_uri)

    print(
        f"Uploaded venv-pack archive for project={cfg.masked_project_id} -> "
        f"gs://{cfg.masked_project_id}-spark-staging/{gcs_object.lstrip('/')}"
    )
    return target_gcs_uri


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build and upload a relocatable Python 3.12 venv-pack archive to GCS."
    )
    parser.add_argument(
        "--gcs-object",
        default=DEFAULT_OBJECT_NAME,
        help="Destination object key inside GCS_STAGING_BUCKET.",
    )
    parser.add_argument(
        "--no-dotenv",
        action="store_true",
        help="Do not write VENV_ARCHIVE_GCS_URI back to local .env.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate configuration and print planned target URI without cloud writes.",
    )
    args = parser.parse_args(argv)
    build_and_upload_venv_archive(
        gcs_object=args.gcs_object,
        update_dotenv=not args.no_dotenv,
        dry_run=args.dry_run,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
