# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Deterministic reverse-dependency cleanup CLI for Open Knowledge Format (OKF v0.3) resources."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.config import load_config  # noqa: E402
from okf_lab.preflight import verify_gcp_preflight  # noqa: E402
from okf_lab.teardown import teardown_owner  # noqa: E402


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Tear down tracked Open Knowledge Format (OKF v0.3) workshop resources."
    )
    parser.add_argument(
        "--owner",
        default="infra_bootstrap",
        help="Owner tag to tear down (default: infra_bootstrap).",
    )
    parser.add_argument(
        "--all",
        dest="all_owners",
        action="store_true",
        help="Tear down active resources across all owner tags in the ledger.",
    )
    parser.add_argument(
        "--include-shared-aspect",
        action="store_true",
        help="Also tear down the shared okf-concept-v03 AspectType (preserved by default).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List tracked resources in reverse-dependency order without calling GCP delete APIs.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    cfg = load_config() if args.dry_run else verify_gcp_preflight(check_live_apis=True)
    report = teardown_owner(
        args.owner,
        cfg,
        dry_run=args.dry_run,
        all_owners=args.all_owners,
        include_shared_aspect=args.include_shared_aspect,
    )
    print(
        f"[teardown] owner={report.owner_tag} dry_run={report.dry_run} "
        f"deleted={len(report.deleted)} skipped={len(report.skipped)} "
        f"preserved_shared={len(report.preserved_shared)} "
        f"failed={len(report.failed)} remaining_active: {report.remaining_active}"
    )
    for err in report.failed:
        print(f"  FAILED {err['resource']}: {err['error']}")
    return 1 if report.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
