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
"""Lesson 05.2 [LIVE-OPT-IN] — Exercise Stub (Break-It #9 Streaming & CDC Auditor)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag  # noqa: E402

LESSON_ID = "05.2"
EXEC_TAG: ExecTag = "LIVE-OPT-IN"


def audit_streaming_pipeline_spec(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Audit a combined Datastream + Dataflow + Kafka Connect config for Break-It #9 traps.

    TODO:
    1. Reject Datastream `blmtConfig` when `datastream_mode != "append_only"` or when
       `connection_region`, `dataset_region`, and `bucket_region` do not all match.
    2. Reject Dataflow Iceberg writes when `autosharding` is True or `"bucket(id, 64)"` is absent.
    3. Reject Kafka Connect `StorageWrite` batches when `max_poll_records * max_record_bytes > 10_485_760`,
       and compute `recommended_max_poll_records` with a 20% headroom factor (`0.80`).
    4. Reject Kafka Schema Registry formats other than `"AVRO"` or `"PROTOBUF"`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement audit_streaming_pipeline_spec() in 05.2/exercise.py "
        "(compare against 05.2/solution.py)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO scaffold under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan (Break-It #9) ===")
        print("  1. Enforce Datastream blmtConfig append_only + same-region co-location.")
        print("  2. Enforce Dataflow autosharding=False + bucket(id, 64) partitioning.")
        print("  3. Enforce Kafka Connect AppendRows <= 10 MiB & compute safe max.poll.records.")
        print("  4. Enforce Managed Schema Registry AVRO/PROTOBUF-only check.")
        return 0

    audit_streaming_pipeline_spec({})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
