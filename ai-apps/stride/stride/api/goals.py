# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Goals and measured results routes: effort-linked Goal CRUD, directional Metrics, and Measurement check-ins."""

from __future__ import annotations

import email.message
import json
import math
import re
from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from stride.clock import Clock
from stride.config import AppConfig
from stride.deps import get_clock, get_config, get_repo, require_current_user
from stride.models import (
    ActivityResponse,
    ActivityUpsertRequest,
    AiDraftRequest,
    AiDraftResponse,
    BlueprintCustomizeRequest,
    BlueprintCustomizeResponse,
    BlueprintsListResponse,
    CheckpointCreateRequest,
    CheckpointCreateResponse,
    CheckpointPreviewResponse,
    EnrichedGoalView,
    GoalCheckpointsListResponse,
    GoalDraftPlan,
    GoalResponse,
    GoalsListResponse,
    GoalUpsertRequest,
    MeasurementCreateRequest,
    MeasurementCreateResponse,
    MetricCreateRequest,
    MetricResponse,
    MetricUpdateRequest,
    ObjectivePlanCommitResponse,
    PhaseExtendRequest,
    User,
    validate_safe_id,
)
from stride.security import build_security_headers
from stride.services.ai_planner_service import (
    AiPlannerRateLimitError,
    AiPlannerUnavailableError,
    AiPlannerUpstreamError,
    AiPlannerValidationError,
    draft_objective_plan_with_ai,
)
from stride.services.blueprints_service import (
    BlueprintNotFoundError,
    BlueprintValidationError,
    customize_blueprint,
    list_blueprints,
)
from stride.services.goals_service import (
    GoalsValidationError,
    ResourceNotFoundError,
    archive_or_pause_goal,
    create_metric,
    create_objective_plan,
    extend_goal_phase,
    get_enriched_goal,
    list_enriched_goals,
    prepare_checkpoint_preview,
    record_measurement,
    submit_checkpoint,
    update_metric,
    upsert_goal,
)
from stride.services.schedule_service import (
    ResourceNotFoundError as ScheduleResourceNotFoundError,
)
from stride.services.schedule_service import (
    ScheduleValidationError,
    compute_weekly_capacity_summary,
    resolve_week_monday,
    upsert_planned_activity,
)
from stride.storage.base import StrideRepository

__all__ = [
    "_SAFE_BYTES_ENCODER",
    "FiniteSafeAPIRoute",
    "_sanitize_nonfinite_json_data",
    "build_sanitized_validation_response",
    "router",
]

_LONE_SURROGATE_RE = re.compile(r"[\ud800-\udfff]")
_SAFE_BYTES_ENCODER: dict[Any, Callable[[Any], Any]] = {
    bytes: lambda raw: raw.decode("utf-8", errors="backslashreplace"),
    bytearray: lambda raw: bytes(raw).decode("utf-8", errors="backslashreplace"),
}


def _scrub_lone_surrogates(value: str) -> str:
    """Replaces unpaired UTF-16 surrogates (`U+D800..U+DFFF`) with `\\uXXXX` escapes."""
    if _LONE_SURROGATE_RE.search(value) is None:
        return value
    return value.encode("utf-8", "backslashreplace").decode("utf-8")


def _sanitize_nonfinite_json_data(obj: Any, *, _depth: int = 0) -> Any:
    """Recursively scrubs non-finite floats, lone UTF-16 surrogates, and raw bytes for RFC 8259 JSON."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else str(obj)
    if isinstance(obj, str):
        return _scrub_lone_surrogates(obj)
    if isinstance(obj, (bytes, bytearray)):
        return bytes(obj).decode("utf-8", errors="backslashreplace")
    if isinstance(obj, int) and not isinstance(obj, bool) and obj.bit_length() > 14_000:
        return f"<int:{obj.bit_length()}bits>"
    if _depth >= 128:
        if isinstance(obj, (dict, list, tuple, set, frozenset)):
            try:
                raw_repr = repr(obj)
            except RecursionError:
                raw_repr = f"<{type(obj).__name__}:max_depth>"
            return _scrub_lone_surrogates(raw_repr)
        return obj
    if isinstance(obj, dict):
        return {
            (
                _sanitize_nonfinite_json_data(k, _depth=_depth + 1)
                if isinstance(k, (float, str, bytes, bytearray))
                else k
            ): _sanitize_nonfinite_json_data(v, _depth=_depth + 1)
            for k, v in obj.items()
        }
    if isinstance(obj, (list, tuple, set, frozenset)):
        return [_sanitize_nonfinite_json_data(item, _depth=_depth + 1) for item in obj]
    return obj


def build_sanitized_validation_response(
    exc: RequestValidationError,
    *,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Serializes `RequestValidationError` into valid UTF-8 RFC 8259 `HTTP 422` JSON."""
    try:
        encoded_errors = jsonable_encoder(exc.errors(), custom_encoder=_SAFE_BYTES_ENCODER)
    except (RecursionError, UnicodeDecodeError):
        encoded_errors = [
            {
                "type": str(err.get("type", "validation_error")),
                "loc": [str(part) for part in list(err.get("loc", ()))[:64]],
                "msg": str(err.get("msg", "Invalid request payload.")),
            }
            for err in exc.errors()
        ]
    safe_detail = _sanitize_nonfinite_json_data(encoded_errors)
    return JSONResponse(status_code=422, content={"detail": safe_detail}, headers=headers)


def _is_json_content_type(content_type_value: str | None) -> bool:
    """Returns True when `Content-Type` denotes `application/json` or `application/*+json`."""
    if not content_type_value:
        return False
    media_type = content_type_value.split(";", 1)[0].strip().lower()
    if "/" in media_type:
        maintype, subtype = media_type.split("/", 1)
        maintype = maintype.strip()
        subtype = subtype.strip()
        if maintype == "application" and (subtype == "json" or subtype.endswith("+json")):
            return True
    msg = email.message.Message()
    msg["content-type"] = content_type_value
    msg_main = msg.get_content_maintype().strip().lower()
    msg_sub = msg.get_content_subtype().strip().lower()
    return msg_main == "application" and (msg_sub == "json" or msg_sub.endswith("+json"))


def _find_nonfinite_json_path(obj: Any) -> tuple[tuple[str | int, ...], float | str] | None:
    """Iteratively locates the first non-finite `float` or lone UTF-16 surrogate `str` in parsed JSON."""
    stack: list[tuple[tuple[str | int, ...], Any]] = [((), obj)]
    while stack:
        path, current = stack.pop()
        if isinstance(current, float) and not math.isfinite(current):
            return path, current
        if isinstance(current, str) and _LONE_SURROGATE_RE.search(current) is not None:
            return path, current
        if isinstance(current, dict):
            for key, val in reversed(list(current.items())):
                key_str = str(key)
                stack.append(((*path, key_str), val))
                stack.append(((*path, key_str), key_str))
        elif isinstance(current, list):
            for idx in range(len(current) - 1, -1, -1):
                stack.append(((*path, idx), current[idx]))
    return None


class FiniteSafeAPIRoute(APIRoute):
    """`APIRoute` turning non-finite JSON floats and lone UTF-16 surrogates into RFC 8259 `HTTP 422` responses."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original_route_handler = super().get_route_handler()
        expects_body = self.body_field is not None
        strict_ct = (
            self.strict_content_type.value
            if hasattr(self.strict_content_type, "value")
            else bool(getattr(self, "strict_content_type", True))
        )

        async def custom_route_handler(request: Request) -> Response:
            is_api = request.url.path.startswith("/api/") or request.url.path == "/api"
            try:
                content_type_hdr = request.headers.get("content-type")
                if expects_body and (
                    _is_json_content_type(content_type_hdr)
                    or (not content_type_hdr and not strict_ct)
                ):
                    raw_body = await request.body()
                    if raw_body:
                        try:
                            parsed_json = await request.json()
                        except RecursionError as exc:
                            raise RequestValidationError(
                                [
                                    {
                                        "type": "json_invalid",
                                        "loc": ("body",),
                                        "msg": "JSON nesting depth exceeds maximum limit.",
                                    }
                                ]
                            ) from exc
                        except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
                            parsed_json = None
                        else:
                            found = _find_nonfinite_json_path(parsed_json)
                            if found is not None:
                                loc_path, bad_value = found
                                if isinstance(bad_value, str):
                                    raise RequestValidationError(
                                        [
                                            {
                                                "type": "string_unicode",
                                                "loc": ("body", *loc_path[:64]),
                                                "msg": "String contains unpaired UTF-16 surrogate code point.",
                                                "input": bad_value,
                                            }
                                        ]
                                    )
                                raise RequestValidationError(
                                    [
                                        {
                                            "type": "finite_number",
                                            "loc": ("body", *loc_path[:64]),
                                            "msg": "Value must be finite (NaN and Infinity are not allowed).",
                                            "input": bad_value,
                                        }
                                    ]
                                )
                return await original_route_handler(request)
            except RequestValidationError as exc:
                return build_sanitized_validation_response(
                    exc,
                    headers=build_security_headers(is_api=is_api),
                )
            except RecursionError:
                return build_sanitized_validation_response(
                    RequestValidationError(
                        [
                            {
                                "type": "json_invalid",
                                "loc": ("body",),
                                "msg": "JSON nesting depth exceeds maximum limit.",
                            }
                        ]
                    ),
                    headers=build_security_headers(is_api=is_api),
                )
            except OverflowError as exc:
                return JSONResponse(
                    status_code=422,
                    content={
                        "detail": [
                            {
                                "type": "finite_number",
                                "loc": ["body"],
                                "msg": "Numeric value exceeds finite IEEE-754 float range.",
                                "input": str(exc),
                            }
                        ]
                    },
                    headers=build_security_headers(is_api=is_api),
                )

        return custom_route_handler


router = APIRouter(prefix="/api", tags=["goals"], route_class=FiniteSafeAPIRoute)


@router.get("/goals", response_model=GoalsListResponse)
def get_goals(
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    config: Annotated[AppConfig, Depends(get_config)],
    include_archived: bool = False,
) -> GoalsListResponse:
    """Returns v2 enriched goals with diagnostics, piecewise pace, weekly capacity, and AI planner availability."""
    listed = list_enriched_goals(
        repo,
        clock,
        user,
        include_archived=include_archived,
        config=config,
    )
    today_dt = clock.today_local_date(user.timezone)
    week_mon = resolve_week_monday(today_dt, None)
    weekly_capacity = compute_weekly_capacity_summary(repo, user, week_mon)
    return listed.model_copy(
        update={
            "weekly_capacity": weekly_capacity,
            "ai_planner_enabled": bool(config.enable_ai_planner),
        }
    )


@router.post("/goals/plan", response_model=ObjectivePlanCommitResponse)
def post_goal_plan(
    payload: GoalDraftPlan,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> ObjectivePlanCommitResponse:
    """Atomically creates a complete Objective with Phases, Metrics, Habits, and Milestone Tasks."""
    try:
        return create_objective_plan(repo, clock, user, payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (GoalsValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/goals/ai-draft", response_model=AiDraftResponse)
def post_goal_ai_draft(
    payload: AiDraftRequest,
    request: Request,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    config: Annotated[AppConfig, Depends(get_config)],
) -> AiDraftResponse | JSONResponse:
    """Drafts a single-shot AI objective plan (never auto-committed); returns `503` with fallback blueprints when off."""
    genai_client_factory = getattr(request.app.state, "genai_client_factory", None)
    model_armor_screener = getattr(request.app.state, "model_armor_screener", None)
    try:
        return draft_objective_plan_with_ai(
            repo,
            clock,
            user,
            user_goal=payload.user_goal,
            target_weeks=payload.target_weeks,
            availability_days_per_week=payload.availability_days_per_week,
            config=config,
            genai_client_factory=genai_client_factory,
            model_armor_screener=model_armor_screener,
        )
    except AiPlannerValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except AiPlannerUnavailableError as exc:
        return JSONResponse(
            status_code=503,
            content={
                "detail": str(exc),
                "reason": exc.reason,
                "fallback_blueprints": [bp.model_dump() for bp in exc.fallback_blueprints],
            },
            headers=build_security_headers(is_api=True),
        )
    except AiPlannerRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except AiPlannerUpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/goals/{goal_id}", response_model=EnrichedGoalView)
def get_goal_detail(
    goal_id: str,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    config: Annotated[AppConfig, Depends(get_config)],
) -> EnrichedGoalView:
    """Returns a single enriched goal object (`404` if missing or owned by another user)."""
    try:
        return get_enriched_goal(repo, clock, user, goal_id, config=config)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/goals", response_model=GoalResponse)
def post_goal(
    payload: GoalUpsertRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> GoalResponse:
    """Creates or updates a Goal, invoking pause/resume side-effects when transitioning to or from `'paused'`."""
    try:
        prior = repo.get_goal(user.user_id, payload.goal_id) if payload.goal_id is not None else None
        if (
            prior is not None
            and payload.status != prior.status
            and (payload.status == "paused" or prior.status == "paused")
        ):
            # Persist field edits first with prior.status, then trigger pause/resume habit side-effects cleanly.
            upsert_goal(repo, clock, user, payload.model_copy(update={"status": prior.status}))
            goal = archive_or_pause_goal(repo, clock, user, prior.goal_id, payload.status)
        else:
            goal = upsert_goal(repo, clock, user, payload)
            if prior is None and goal.status == "paused":
                goal = archive_or_pause_goal(repo, clock, user, goal.goal_id, "paused")
        return GoalResponse(goal=goal)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (GoalsValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/goals/{goal_id}/metrics", response_model=MetricResponse)
def post_goal_metric(
    goal_id: str,
    payload: MetricCreateRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> MetricResponse:
    """Attaches a directional Metric to an owned Goal (`404` on foreign/missing `goal_id`, `422` on invalid schema)."""
    try:
        metric = create_metric(repo, clock, user, goal_id, payload)
        return MetricResponse(metric=metric)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (GoalsValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/goals/{goal_id}/metrics/{metric_id}", response_model=MetricResponse)
def post_update_goal_metric(
    goal_id: str,
    metric_id: str,
    payload: MetricUpdateRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> MetricResponse:
    """Updates an existing Metric on an owned Goal (`404` on foreign/missing, `422` on invalid bounds/kind)."""
    try:
        metric = update_metric(repo, clock, user, goal_id, metric_id, payload)
        return MetricResponse(metric=metric)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (GoalsValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/metrics/{metric_id}/measurements", response_model=MeasurementCreateResponse)
def post_metric_measurement(
    metric_id: str,
    payload: MeasurementCreateRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> MeasurementCreateResponse:
    """Records a numeric Measurement (`404` on foreign/missing `metric_id`, `422` on out-of-bounds/non-finite/future date)."""
    try:
        return record_measurement(repo, clock, user, metric_id, payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (GoalsValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/goals/{goal_id}/phases/extend", response_model=GoalResponse)
def post_extend_goal_phase(
    goal_id: str,
    payload: PhaseExtendRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> GoalResponse:
    """Extends an active or upcoming GoalPhase while keeping completed historical phases immutable."""
    try:
        goal = extend_goal_phase(
            repo,
            clock,
            user,
            goal_id,
            payload.phase_id,
            int(payload.extra_days),
            shift_target_date=bool(payload.shift_target_date),
        )
        return GoalResponse(goal=goal)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (GoalsValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/goals/{goal_id}/checkpoint-preview", response_model=CheckpointPreviewResponse)
def get_goal_checkpoint_preview(
    goal_id: str,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    config: Annotated[AppConfig, Depends(get_config)],
) -> CheckpointPreviewResponse:
    """Builds the read-only 4-step Checkpoint review preview for an owned Goal."""
    try:
        return prepare_checkpoint_preview(repo, clock, user, goal_id, config=config)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (GoalsValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/goals/{goal_id}/checkpoints", response_model=CheckpointCreateResponse)
def post_goal_checkpoint(
    goal_id: str,
    payload: CheckpointCreateRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
    config: Annotated[AppConfig, Depends(get_config)],
) -> CheckpointCreateResponse:
    """Idempotently submits a guided Checkpoint with measurements, adjustments, and `+15` bonus points."""
    try:
        return submit_checkpoint(repo, clock, user, goal_id, payload, config=config)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (GoalsValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/goals/{goal_id}/checkpoints", response_model=GoalCheckpointsListResponse)
def get_goal_checkpoints(
    goal_id: str,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
) -> GoalCheckpointsListResponse:
    """Lists persisted Checkpoint history for an owned Goal (`404` on foreign/missing `goal_id`)."""
    try:
        safe_goal_id = validate_safe_id(goal_id, field_name="goal_id")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Goal not found.") from exc
    goal = repo.get_goal(user.user_id, safe_goal_id)
    if goal is None:
        raise HTTPException(status_code=404, detail=f"Goal '{safe_goal_id}' not found.")
    checkpoints = repo.list_checkpoints(user.user_id, goal_id=goal.goal_id)
    return GoalCheckpointsListResponse(goal_id=goal.goal_id, checkpoints=checkpoints)


@router.get("/blueprints", response_model=BlueprintsListResponse)
def get_blueprints(
    _user: Annotated[User, Depends(require_current_user)],
) -> BlueprintsListResponse:
    """Lists all 6 curated phased starter blueprints with disclaimers."""
    return BlueprintsListResponse(blueprints=list_blueprints())


@router.post("/blueprints/{blueprint_id}/customize", response_model=BlueprintCustomizeResponse)
def post_customize_blueprint(
    blueprint_id: str,
    payload: BlueprintCustomizeRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> BlueprintCustomizeResponse:
    """Deterministically customizes a phased blueprint to the user's horizon, weekly days, and baselines."""
    today_dt = clock.today_local_date(user.timezone)
    start_date = payload.start_date or today_dt.isoformat()
    week_mon = resolve_week_monday(today_dt, None)
    try:
        return customize_blueprint(
            blueprint_id,
            start_date=start_date,
            target_weeks=payload.target_weeks,
            availability_days_per_week=payload.availability_days_per_week,
            baseline_overrides=payload.baseline_overrides,
            user=user,
            repo=repo,
            week_monday=week_mon,
        )
    except BlueprintNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (BlueprintValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/activities", response_model=ActivityResponse)
def post_activity(
    payload: ActivityUpsertRequest,
    user: Annotated[User, Depends(require_current_user)],
    repo: Annotated[StrideRepository, Depends(get_repo)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> ActivityResponse:
    """Creates or updates a planned recurring habit (`404` on foreign IDs, `422` on cycles/invalid schedules)."""
    try:
        activity = upsert_planned_activity(repo, clock, user, payload)
        return ActivityResponse(activity=activity)
    except ScheduleResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ScheduleValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
