"""Folder 12 · Notebook 02 — reference solutions to the two challenges.

Run from `learning/`:
    uv run python 12-prompt-and-context-engineering/challenges/solutions/02_solutions.py

- Challenge 1: Nested Object Schemas in function_to_json_schema for Pydantic models.
- Challenge 2: Idempotency Middleware for ToolDispatcher with SHA-256 payload hashing.
"""

import learnkit  # noqa: I001

import hashlib
import json
from typing import Any
from collections.abc import Callable
import matplotlib
from pydantic import BaseModel, Field

matplotlib.use("Agg")
learnkit.setup()


# =====================================================================
# Challenge 1: Nested Object Schemas
# =====================================================================
class ResourceLimits(BaseModel):
    cpu_cores: int = Field(ge=1, le=64, description="Allocated CPU cores")
    memory_gb: int = Field(ge=1, le=256, description="Allocated memory in GB")


class ScalingConfig(BaseModel):
    service_name: str = Field(description="Target service identifier")
    resources: ResourceLimits = Field(description="Compute resource constraints")
    min_replicas: int = Field(default=1, description="Minimum auto-scaling replica count")


def pydantic_to_tool_schema(model_cls: type[BaseModel], description: str) -> dict[str, Any]:
    """Generates a complete OpenAPI/JSON-Schema tool declaration from a (possibly nested) Pydantic model."""
    schema = model_cls.model_json_schema()
    return {
        "name": model_cls.__name__,
        "description": description,
        "parameters": schema,
    }


# =====================================================================
# Challenge 2: Idempotency Middleware for Tool Execution
# =====================================================================
class IdempotentToolDispatcher:
    """Tool dispatcher with transparent idempotency caching keyed by SHA-256 of canonical JSON arguments."""

    def __init__(self) -> None:
        self.tools: dict[str, Callable[..., Any]] = {}
        self.execution_cache: dict[str, Any] = {}
        self.invocation_counts: dict[str, int] = {}

    def register(self, name: str, fn: Callable[..., Any]) -> None:
        self.tools[name] = fn
        self.invocation_counts[name] = 0

    def execute(self, tool_name: str, arguments: dict[str, Any], idempotency_key: str | None = None) -> tuple[Any, bool]:
        """Executes tool or returns cached result. Returns (result, was_cached)."""
        if tool_name not in self.tools:
            raise KeyError(f"Tool {tool_name} not registered")

        # Canonical key: idempotency_key if provided, else hash of arguments
        if idempotency_key:
            cache_key = f"{tool_name}:{idempotency_key}"
        else:
            args_hash = hashlib.sha256(json.dumps(arguments, sort_keys=True).encode("utf-8")).hexdigest()[:16]
            cache_key = f"{tool_name}:{args_hash}"

        if cache_key in self.execution_cache:
            return self.execution_cache[cache_key], True

        # Fresh execution
        res = self.tools[tool_name](**arguments)
        self.execution_cache[cache_key] = res
        self.invocation_counts[tool_name] += 1
        return res, False


def provision_vm(hostname: str, cores: int) -> dict[str, Any]:
    """Simulates creating a VM resource."""
    return {"status": "created", "vm_id": f"vm-{hashlib.sha256(hostname.encode()).hexdigest()[:8]}", "cores": cores}


def main() -> None:
    print("Testing Challenge 1: Nested Object Schemas...")
    tool_schema = pydantic_to_tool_schema(ScalingConfig, "Update scaling configuration with nested resource limits.")
    props = tool_schema["parameters"]["properties"]
    print("Top-level properties:", list(props.keys()))

    learnkit.check("resources" in props, "Schema must include nested 'resources' property")
    # Verify nested model resolution (either inline or in $defs)
    has_defs = "$defs" in tool_schema["parameters"] or "properties" in props["resources"]
    learnkit.check(has_defs, "Nested Pydantic model must define child properties")

    print("\nTesting Challenge 2: IdempotentToolDispatcher...")
    dispatcher = IdempotentToolDispatcher()
    dispatcher.register("provision_vm", provision_vm)

    # First execution -> fresh
    args = {"hostname": "worker-prod-01", "cores": 8}
    res1, cached1 = dispatcher.execute("provision_vm", args, idempotency_key="tx-1001")
    learnkit.check(not cached1, "First execution must be fresh (cached=False)")
    learnkit.assert_equal(dispatcher.invocation_counts["provision_vm"], 1, name="Invocation count after first run")

    # Second execution with same idempotency key -> cached
    res2, cached2 = dispatcher.execute("provision_vm", args, idempotency_key="tx-1001")
    learnkit.check(cached2, "Second execution must be cached (cached=True)")
    learnkit.assert_equal(dispatcher.invocation_counts["provision_vm"], 1, name="Invocation count must not increase")
    learnkit.assert_equal(res1["vm_id"], res2["vm_id"], name="Cached VM ID parity")

    # Third execution with different idempotency key -> fresh
    res3, cached3 = dispatcher.execute("provision_vm", args, idempotency_key="tx-1002")
    learnkit.check(not cached3, "Execution with new key must be fresh")
    learnkit.assert_equal(dispatcher.invocation_counts["provision_vm"], 2, name="Invocation count increments for new key")

    print("\n✅ All Challenge 1 & 2 solutions verified successfully.")


if __name__ == "__main__":
    main()
