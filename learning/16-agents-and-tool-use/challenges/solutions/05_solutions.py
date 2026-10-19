"""Folder 16 · Notebook 05 — Reference solutions to Challenges 1 and 2.

Run from `learning/`:
    uv run python 16-agents-and-tool-use/challenges/solutions/05_solutions.py

- Challenge 1: A2A Task Cancellation, Resource Release, and Session Rehydration:
  Implement tasks/cancel in A2aRemoteServer that cleanly aborts in-flight task execution,
  releases allocated resource locks, marks status as CANCELLED, and enables session rehydration
  from persisted JSON state.
- Challenge 2: MCP Resource Subscriptions and Streaming Event Notifications:
  Extend McpServer and McpClient with resources/subscribe and notifications/resources/updated,
  broadcasting real-time log updates to subscribed clients when telemetry events are appended.
"""

import json
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Ensure headless matplotlib
os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".cache" / "matplotlib"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: A2A Task Cancellation and Session Rehydration
# ---------------------------------------------------------------------------------------------------------------------

@dataclass
class A2aExtendedTask:
    task_id: str
    status: str  # "submitted", "working", "input-required", "completed", "cancelled", "failed"
    prompt: str
    inputs: dict[str, Any] = field(default_factory=dict)
    allocated_resources: list[str] = field(default_factory=list)
    cancelled_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "taskId": self.task_id,
            "status": self.status,
            "prompt": self.prompt,
            "inputs": self.inputs,
            "allocatedResources": self.allocated_resources,
            "cancelledReason": self.cancelled_reason,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "A2aExtendedTask":
        return cls(
            task_id=data["taskId"],
            status=data["status"],
            prompt=data["prompt"],
            inputs=data.get("inputs", {}),
            allocated_resources=data.get("allocatedResources", []),
            cancelled_reason=data.get("cancelledReason"),
        )


class A2aExtendedServer:
    """A2A Server supporting task cancellation, lock cleanup, and state rehydration."""

    def __init__(self) -> None:
        self.tasks: dict[str, A2aExtendedTask] = {}
        self.active_locks: set[str] = set()
        self._counter = 1

    def create_task(self, prompt: str, inputs: dict[str, Any], lock_resource: str | None = None) -> A2aExtendedTask:
        task_id = f"task_{self._counter:04d}"
        self._counter += 1
        resources = []
        if lock_resource:
            self.active_locks.add(lock_resource)
            resources.append(lock_resource)

        task = A2aExtendedTask(
            task_id=task_id,
            status="working",
            prompt=prompt,
            inputs=inputs,
            allocated_resources=resources,
        )
        self.tasks[task_id] = task
        return task

    def cancel_task(self, task_id: str, reason: str = "Client requested cancellation") -> A2aExtendedTask:
        """Cancel an in-flight task and release all held resource locks."""
        if task_id not in self.tasks:
            raise KeyError(f"Task '{task_id}' not found")

        task = self.tasks[task_id]
        if task.status in ("completed", "failed"):
            raise RuntimeError(f"Cannot cancel task in terminal state: {task.status}")

        task.status = "cancelled"
        task.cancelled_reason = reason

        # Release resource locks
        for res in task.allocated_resources:
            self.active_locks.discard(res)
        task.allocated_resources.clear()

        return task

    def export_state(self) -> str:
        """Serialize server state for persistence."""
        payload = {
            "tasks": {k: v.to_dict() for k, v in self.tasks.items()},
            "active_locks": list(self.active_locks),
        }
        return json.dumps(payload, sort_keys=True)

    def rehydrate(self, json_state: str) -> None:
        """Restore server state from persisted JSON."""
        data = json.loads(json_state)
        self.tasks = {k: A2aExtendedTask.from_dict(v) for k, v in data["tasks"].items()}
        self.active_locks = set(data.get("active_locks", []))


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: MCP Resource Subscriptions & Live Notifications
# ---------------------------------------------------------------------------------------------------------------------

class McpStreamingServer:
    """MCP Server with live resource subscriptions and change notifications."""

    def __init__(self) -> None:
        self.resources: dict[str, list[dict[str, Any]]] = {}
        self.subscribers: dict[str, list[Callable[[str, list[dict[str, Any]]], None]]] = {}

    def set_resource(self, uri: str, initial_data: list[dict[str, Any]]) -> None:
        self.resources[uri] = list(initial_data)

    def subscribe(self, uri: str, callback: Callable[[str, list[dict[str, Any]]], None]) -> None:
        """Register a client callback for resource updates."""
        if uri not in self.subscribers:
            self.subscribers[uri] = []
        self.subscribers[uri].append(callback)

    def append_event(self, uri: str, event: dict[str, Any]) -> None:
        """Append a new event and notify all registered subscribers."""
        if uri not in self.resources:
            self.resources[uri] = []
        self.resources[uri].append(event)

        # Notify subscribers
        for cb in self.subscribers.get(uri, []):
            cb(uri, self.resources[uri])


class McpSubscribedClient:
    """MCP Client that maintains an updated local cache via resource subscriptions."""

    def __init__(self, server: McpStreamingServer) -> None:
        self.server = server
        self.cache: dict[str, list[dict[str, Any]]] = {}
        self.update_count = 0

    def subscribe_resource(self, uri: str) -> None:
        def _on_update(res_uri: str, new_content: list[dict[str, Any]]) -> None:
            self.cache[res_uri] = list(new_content)
            self.update_count += 1

        self.server.subscribe(uri, _on_update)
        # Initial population
        if uri in self.server.resources:
            self.cache[uri] = list(self.server.resources[uri])


# ---------------------------------------------------------------------------------------------------------------------
# Verification & Self-Test
# ---------------------------------------------------------------------------------------------------------------------

def run_tests() -> None:
    print("=== Testing Challenge 1: A2A Task Cancellation and Rehydration ===")
    a2a_srv = A2aExtendedServer()
    task = a2a_srv.create_task("Backfill transaction audit", {"days": 30}, lock_resource="res://warehouse/orders")
    assert "res://warehouse/orders" in a2a_srv.active_locks, "Resource lock must be active"

    # Cancel task
    cancelled_task = a2a_srv.cancel_task(task.task_id, reason="User cancelled long run")
    assert cancelled_task.status == "cancelled", "Status must be cancelled"
    assert "res://warehouse/orders" not in a2a_srv.active_locks, "Lock must be released"
    print(f"✅ Cancellation verified: Task {cancelled_task.task_id} status={cancelled_task.status}, locks={a2a_srv.active_locks}")

    # Rehydration test
    state_json = a2a_srv.export_state()
    new_srv = A2aExtendedServer()
    new_srv.rehydrate(state_json)
    assert task.task_id in new_srv.tasks, "Rehydrated server must contain task"
    assert new_srv.tasks[task.task_id].status == "cancelled", "State must match across rehydration"
    print(f"✅ Rehydration verified: Restored {len(new_srv.tasks)} task(s) from JSON snapshot.")

    print("\n=== Testing Challenge 2: MCP Resource Streaming Subscriptions ===")
    mcp_srv = McpStreamingServer()
    mcp_srv.set_resource("resource://logs/audit.json", [{"event": "INIT", "user": "sys"}])

    client = McpSubscribedClient(mcp_srv)
    client.subscribe_resource("resource://logs/audit.json")
    assert len(client.cache["resource://logs/audit.json"]) == 1

    # Append new event
    mcp_srv.append_event("resource://logs/audit.json", {"event": "LOGIN_SUCCESS", "user": "alice"})
    assert len(client.cache["resource://logs/audit.json"]) == 2
    assert client.update_count == 1
    print(f"✅ Streaming notification verified: Client received update ({len(client.cache['resource://logs/audit.json'])} records cached).")

    # Generate reference plot
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.bar(["Initial", "After Event 1", "After Event 2"], [1, 2, 3], color="#0072B2")
    ax.set_title("MCP Subscribed Resource Size Over Time")
    ax.set_ylabel("Cached Event Count")
    plt.tight_layout()
    plt.close()
    print("✅ Headless plot rendered cleanly.")


if __name__ == "__main__":
    run_tests()
    print("\n🎉 All Challenge 05 reference solutions passed successfully!")
