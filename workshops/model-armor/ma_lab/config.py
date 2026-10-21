"""Environment & Configuration loader for the Model Armor Workshop (`ma_lab.config`)."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import sys
from typing import Optional

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = WORKSHOP_ROOT / "data"
DOCS_DIR = DATA_DIR / "docs"

SUPPORTED_REGIONAL_LOCATIONS = ("us-central1", "us-east4", "us-west1", "europe-west4", "asia-southeast1")
SUPPORTED_IMAGE_LOCATIONS = ("us", "eu")


def _load_dotenv_if_present() -> None:
    env_file = WORKSHOP_ROOT / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class WorkshopConfig:
    project_id: str
    location: str
    image_location: str
    gemini_model: str
    template_baseline: str
    template_strict: str
    template_sdp_advanced: str
    template_inspect_only: str
    sdp_inspect_template_id: str
    sdp_deidentify_template_id: str
    ci_mock: bool

    @property
    def regional_endpoint(self) -> str:
        return f"modelarmor.{self.location}.rep.googleapis.com"

    @property
    def image_regional_endpoint(self) -> str:
        return f"modelarmor.{self.image_location}.rep.googleapis.com"

    @property
    def global_endpoint(self) -> str:
        return "modelarmor.googleapis.com"

    def template_path(self, template_id: Optional[str] = None, *, location: Optional[str] = None) -> str:
        loc = location or self.location
        tid = template_id or self.template_baseline
        if tid.startswith("projects/"):
            return tid
        return f"projects/{self.project_id}/locations/{loc}/templates/{tid}"

    def parent_path(self, *, location: Optional[str] = None) -> str:
        loc = location or self.location
        return f"projects/{self.project_id}/locations/{loc}"

    def floor_setting_path(self, *, scope: str = "projects", scope_id: Optional[str] = None) -> str:
        sid = scope_id or self.project_id
        return f"{scope}/{sid}/locations/global/floorSetting"


def get_config(*, force_ci_mock: Optional[bool] = None) -> WorkshopConfig:
    _load_dotenv_if_present()
    is_mock = (
        force_ci_mock
        if force_ci_mock is not None
        else (
            os.getenv("MODEL_ARMOR_CI_MOCK", "0") == "1"
            or os.getenv("ADK_OFFLINE", "0") == "1"
            or "--dry-run" in sys.argv
        )
    )
    return WorkshopConfig(
        project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "my-gcp-project-id"),
        location=os.getenv("MODEL_ARMOR_LOCATION", "us-central1"),
        image_location=os.getenv("MODEL_ARMOR_IMAGE_LOCATION", "us"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        template_baseline=os.getenv("MODEL_ARMOR_TEMPLATE_BASELINE", "ma-ws-baseline"),
        template_strict=os.getenv("MODEL_ARMOR_TEMPLATE_STRICT", "ma-ws-strict"),
        template_sdp_advanced=os.getenv("MODEL_ARMOR_TEMPLATE_SDP_ADVANCED", "ma-ws-sdp-advanced"),
        template_inspect_only=os.getenv("MODEL_ARMOR_TEMPLATE_INSPECT_ONLY", "ma-ws-inspect-only"),
        sdp_inspect_template_id=os.getenv("SDP_INSPECT_TEMPLATE_ID", "ma-ws-sdp-inspect"),
        sdp_deidentify_template_id=os.getenv("SDP_DEIDENTIFY_TEMPLATE_ID", "ma-ws-sdp-deidentify"),
        ci_mock=is_mock,
    )
