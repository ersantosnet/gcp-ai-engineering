"""Folder 16 · Notebook 06 — Reference solutions to Challenges 1 and 2.

Run from `learning/`:
    uv run python 16-agents-and-tool-use/challenges/solutions/06_solutions.py

- Challenge 1: Multi-Party Quorum Approval Engine:
  Extend the confirmation governance architecture so high-exposure transactions (> $1,000.00)
  require M-of-N distinct cryptographic approvals from distinct authorized approvers
  before state transitions to APPROVED.
- Challenge 2: Time-To-Live (TTL) Expiration & Explicit Checkpoint Revocation:
  Implement automated TTL expiration on pending confirmation checkpoints with cryptographic
  staleness detection, alongside an explicit revoke_checkpoint() administrative command.
"""

import hashlib
import hmac
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Ensure headless matplotlib
os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".cache" / "matplotlib"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HMAC_SECRET = b"enterprise-agent-governance-secret-key-2026"


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Multi-Party Quorum Approval Engine
# ---------------------------------------------------------------------------------------------------------------------

@dataclass
class QuorumApprovalCheckpoint:
    confirmation_id: str
    tool_name: str
    arguments: dict[str, Any]
    required_approvals: int = 2
    approvers: set[str] = field(default_factory=set)
    status: str = "PENDING"  # "PENDING", "APPROVED", "REJECTED"

    def is_approved(self) -> bool:
        return len(self.approvers) >= self.required_approvals


class QuorumConfirmationManager:
    """Manages multi-party approval quorums for high-exposure transactions."""

    def __init__(self, authorized_reviewers: set[str]) -> None:
        self.authorized_reviewers = authorized_reviewers
        self.checkpoints: dict[str, QuorumApprovalCheckpoint] = {}
        self._counter = 1

    def create_quorum_checkpoint(self, tool_name: str, args: dict[str, Any], required_approvals: int = 2) -> QuorumApprovalCheckpoint:
        conf_id = f"quorum_{self._counter:04d}"
        self._counter += 1
        chk = QuorumApprovalCheckpoint(
            confirmation_id=conf_id,
            tool_name=tool_name,
            arguments=args,
            required_approvals=required_approvals,
        )
        self.checkpoints[conf_id] = chk
        return chk

    def submit_approval(self, confirmation_id: str, approver_email: str, signature: str) -> QuorumApprovalCheckpoint:
        if confirmation_id not in self.checkpoints:
            raise KeyError(f"Checkpoint '{confirmation_id}' not found")

        chk = self.checkpoints[confirmation_id]
        if chk.status == "APPROVED":
            return chk

        if approver_email not in self.authorized_reviewers:
            raise PermissionError(f"User '{approver_email}' is not an authorized reviewer")

        # Verify signature
        payload = f"{confirmation_id}:{chk.tool_name}:{approver_email}"
        expected_sig = hmac.new(HMAC_SECRET, payload.encode("utf-8"), hashlib.sha256).hexdigest()

        if not hmac.compare_digest(signature, expected_sig):
            raise PermissionError("Cryptographic signature mismatch for approver")

        chk.approvers.add(approver_email)
        if chk.is_approved():
            chk.status = "APPROVED"

        return chk


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: TTL Expiration and Explicit Checkpoint Revocation
# ---------------------------------------------------------------------------------------------------------------------

@dataclass
class TtlCheckpoint:
    confirmation_id: str
    tool_name: str
    arguments: dict[str, Any]
    created_at: float
    ttl_seconds: float = 900.0  # 15 minutes default
    status: str = "PENDING"     # "PENDING", "APPROVED", "EXPIRED", "REVOKED"


class TtlConfirmationManager:
    """Manages time-bounded checkpoints with automated staleness checks and revocation."""

    def __init__(self) -> None:
        self.checkpoints: dict[str, TtlCheckpoint] = {}
        self._counter = 1

    def create_checkpoint(self, tool_name: str, args: dict[str, Any], ttl_seconds: float = 900.0) -> TtlCheckpoint:
        conf_id = f"ttl_{self._counter:04d}"
        self._counter += 1
        chk = TtlCheckpoint(
            confirmation_id=conf_id,
            tool_name=tool_name,
            arguments=args,
            created_at=time.time(),
            ttl_seconds=ttl_seconds,
        )
        self.checkpoints[conf_id] = chk
        return chk

    def is_expired(self, checkpoint: TtlCheckpoint, current_time: float | None = None) -> bool:
        now = current_time if current_time is not None else time.time()
        return (now - checkpoint.created_at) > checkpoint.ttl_seconds

    def approve(self, confirmation_id: str, current_time: float | None = None) -> TtlCheckpoint:
        if confirmation_id not in self.checkpoints:
            raise KeyError(f"Checkpoint '{confirmation_id}' not found")

        chk = self.checkpoints[confirmation_id]
        if chk.status == "REVOKED":
            raise PermissionError(f"Checkpoint '{confirmation_id}' has been explicitly revoked by an administrator")

        if self.is_expired(chk, current_time=current_time):
            chk.status = "EXPIRED"
            raise TimeoutError(f"Checkpoint '{confirmation_id}' has expired (TTL={chk.ttl_seconds}s exceeded)")

        chk.status = "APPROVED"
        return chk

    def revoke_checkpoint(self, confirmation_id: str, reason: str = "Administrative security override") -> TtlCheckpoint:
        if confirmation_id not in self.checkpoints:
            raise KeyError(f"Checkpoint '{confirmation_id}' not found")
        chk = self.checkpoints[confirmation_id]
        chk.status = "REVOKED"
        return chk


# ---------------------------------------------------------------------------------------------------------------------
# Verification & Self-Test
# ---------------------------------------------------------------------------------------------------------------------

def run_tests() -> None:
    print("=== Testing Challenge 1: Multi-Party Quorum Approval ===")
    reviewers = {"alice@secops.corp", "bob@finops.corp", "carol@ciso.corp"}
    quorum_mgr = QuorumConfirmationManager(authorized_reviewers=reviewers)

    chk = quorum_mgr.create_quorum_checkpoint("issue_wire_transfer", {"amount": 5000.0}, required_approvals=2)
    assert chk.status == "PENDING"

    # Approver 1 approves
    sig1 = hmac.new(HMAC_SECRET, f"{chk.confirmation_id}:{chk.tool_name}:alice@secops.corp".encode(), hashlib.sha256).hexdigest()
    quorum_mgr.submit_approval(chk.confirmation_id, "alice@secops.corp", sig1)
    assert chk.status == "PENDING", "Should remain pending with only 1 approval"

    # Approver 2 approves
    sig2 = hmac.new(HMAC_SECRET, f"{chk.confirmation_id}:{chk.tool_name}:bob@finops.corp".encode(), hashlib.sha256).hexdigest()
    quorum_mgr.submit_approval(chk.confirmation_id, "bob@finops.corp", sig2)
    assert chk.status == "APPROVED", "Should transition to APPROVED after 2 distinct approvals"
    print(f"✅ Quorum verified: Checkpoint {chk.confirmation_id} reached quorum ({chk.approvers}) -> status={chk.status}")

    print("\n=== Testing Challenge 2: TTL Expiration and Revocation ===")
    ttl_mgr = TtlConfirmationManager()
    ttl_chk = ttl_mgr.create_checkpoint("update_root_dns", {"record": "gcp.corp"}, ttl_seconds=60.0)

    # Approve within TTL
    now = time.time()
    ttl_mgr.approve(ttl_chk.confirmation_id, current_time=now + 30.0)
    assert ttl_chk.status == "APPROVED"
    print("✅ TTL check passed: Approved at T+30s within TTL 60s.")

    # Expired approval
    expired_chk = ttl_mgr.create_checkpoint("delete_bucket", {"bucket": "prod-logs"}, ttl_seconds=60.0)
    try:
        ttl_mgr.approve(expired_chk.confirmation_id, current_time=now + 120.0)
        raise AssertionError("Should have failed with TimeoutError!")
    except TimeoutError as e:
        print(f"✅ Expiration caught: {e}")

    # Revocation test
    revoked_chk = ttl_mgr.create_checkpoint("emergency_drain", {"cluster": "gke-prod"}, ttl_seconds=300.0)
    ttl_mgr.revoke_checkpoint(revoked_chk.confirmation_id)
    try:
        ttl_mgr.approve(revoked_chk.confirmation_id)
        raise AssertionError("Should have failed with PermissionError!")
    except PermissionError as e:
        print(f"✅ Revocation caught: {e}")

    # Headless plot
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.bar(["Required (2)", "Received (2)"], [2, 2], color="#009E73")
    ax.set_title("Quorum Threshold vs Approvals")
    plt.tight_layout()
    plt.close()
    print("✅ Headless plot rendered cleanly.")


if __name__ == "__main__":
    run_tests()
    print("\n🎉 All Challenge 06 reference solutions passed successfully!")
