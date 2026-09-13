-- ==============================================================================
-- BigQuery Agent Analytics Queries
-- Target Table: `your_project.adk_telemetry.agent_runs`
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1. Latency Percentiles (P50, P90, P99) by Agent Model & Version
-- Helps detect latency regressions between prompt iterations or model updates.
-- ------------------------------------------------------------------------------
SELECT
    agent_name,
    agent_version,
    model,
    COUNT(1) AS total_invocations,
    ROUND(AVG(latency_ms), 1) AS avg_latency_ms,
    ROUND(PERCENTILE_CONT(latency_ms, 0.50) OVER (PARTITION BY agent_version, model), 1) AS p50_latency_ms,
    ROUND(PERCENTILE_CONT(latency_ms, 0.90) OVER (PARTITION BY agent_version, model), 1) AS p90_latency_ms,
    ROUND(PERCENTILE_CONT(latency_ms, 0.99) OVER (PARTITION BY agent_version, model), 1) AS p99_latency_ms
FROM
    `your_project.adk_telemetry.agent_runs`
WHERE
    timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
GROUP BY
    agent_name,
    agent_version,
    model,
    latency_ms
ORDER BY
    total_invocations DESC;

-- ------------------------------------------------------------------------------
-- 2. Token Burn & Cost Attribution by Tenant / Customer Organization
-- Computes prompt and output tokens with estimated Gemini pricing tiers.
-- ------------------------------------------------------------------------------
SELECT
    tenant_id,
    COUNT(DISTINCT session_id) AS active_sessions,
    SUM(prompt_tokens) AS total_prompt_tokens,
    SUM(response_tokens) AS total_response_tokens,
    SUM(prompt_tokens + response_tokens) AS total_tokens,
    -- Gemini 2.5 Flash Approximate Pricing ($0.075 / 1M input, $0.30 / 1M output)
    ROUND(
        (SUM(prompt_tokens) / 1000000.0 * 0.075) +
        (SUM(response_tokens) / 1000000.0 * 0.30),
        4
    ) AS estimated_cost_usd
FROM
    `your_project.adk_telemetry.agent_runs`
WHERE
    timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
GROUP BY
    tenant_id
ORDER BY
    estimated_cost_usd DESC;

-- ------------------------------------------------------------------------------
-- 3. Tool Execution Reliability & Failure Rate Analysis
-- Unnests tool execution arrays to detect upstream API fragility or rate limits.
-- ------------------------------------------------------------------------------
SELECT
    tool.name AS tool_name,
    COUNT(1) AS total_invocations,
    COUNTIF(tool.status = 'SUCCESS') AS successful_calls,
    COUNTIF(tool.status != 'SUCCESS') AS failed_calls,
    ROUND(COUNTIF(tool.status != 'SUCCESS') / COUNT(1) * 100.0, 2) AS failure_rate_percentage,
    ROUND(AVG(tool.duration_ms), 1) AS avg_tool_latency_ms
FROM
    `your_project.adk_telemetry.agent_runs`,
    UNNEST(tool_calls) AS tool
WHERE
    timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 14 DAY)
GROUP BY
    tool_name
ORDER BY
    failure_rate_percentage DESC;

-- ------------------------------------------------------------------------------
-- 4. Session Multi-Turn Depth & Drop-Off Distribution
-- Analyzes how many conversation turns users take before completing tasks.
-- ------------------------------------------------------------------------------
WITH session_turns AS (
    SELECT
        session_id,
        MAX(turn_index) AS max_turns
    FROM
        `your_project.adk_telemetry.agent_runs`
    GROUP BY
        session_id
)
SELECT
    max_turns AS conversation_turn_depth,
    COUNT(session_id) AS total_sessions,
    ROUND(COUNT(session_id) / SUM(COUNT(session_id)) OVER () * 100.0, 2) AS session_percentage
FROM
    session_turns
GROUP BY
    max_turns
ORDER BY
    conversation_turn_depth ASC;
