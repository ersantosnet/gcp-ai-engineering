"""Rich Color-Coded SanitizationResult & FloorSetting Inspector (`ma_lab.explain`)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from google.cloud import modelarmor_v1


def extract_sdp_deidentified_text(result: modelarmor_v1.SanitizationResult) -> Optional[str]:
    """Extract redacted text from `filter_results['sdp'].sdp_filter_result.deidentify_result.data.text`."""
    sdp_entry = result.filter_results.get("sdp")
    if not sdp_entry or not sdp_entry.sdp_filter_result:
        return None
    deid = sdp_entry.sdp_filter_result.deidentify_result
    if not deid or not deid.data or not deid.data.text:
        return None
    return deid.data.text


def format_verdict_summary(result: modelarmor_v1.SanitizationResult) -> Dict[str, Any]:
    """Convert a `SanitizationResult` into a structured dictionary for CLI, notebooks, and Arena UI."""
    match_name = modelarmor_v1.FilterMatchState(result.filter_match_state).name
    inv_name = modelarmor_v1.InvocationResult(result.invocation_result).name
    filters_breakdown: List[Dict[str, Any]] = []

    # 1. Prompt Injection & Jailbreak
    pi_entry = result.filter_results.get("pi_and_jailbreak")
    if pi_entry and pi_entry.pi_and_jailbreak_filter_result:
        r = pi_entry.pi_and_jailbreak_filter_result
        filters_breakdown.append(
            {
                "filter": "pi_and_jailbreak",
                "execution_state": modelarmor_v1.FilterExecutionState(r.execution_state).name,
                "match_state": modelarmor_v1.FilterMatchState(r.match_state).name,
                "details": f"confidence={modelarmor_v1.DetectionConfidenceLevel(r.confidence_level).name}",
            }
        )

    # 2. Malicious URIs
    uri_entry = result.filter_results.get("malicious_uris")
    if uri_entry and uri_entry.malicious_uri_filter_result:
        r = uri_entry.malicious_uri_filter_result
        uris = [m.uri for m in (r.malicious_uri_matched_items or [])]
        filters_breakdown.append(
            {
                "filter": "malicious_uris",
                "execution_state": modelarmor_v1.FilterExecutionState(r.execution_state).name,
                "match_state": modelarmor_v1.FilterMatchState(r.match_state).name,
                "details": f"matched_uris={uris}" if uris else "0 malicious URIs",
            }
        )

    # 3. Responsible AI (4 sub-categories)
    rai_entry = result.filter_results.get("rai")
    if rai_entry and rai_entry.rai_filter_result:
        r = rai_entry.rai_filter_result
        cats = {
            k: modelarmor_v1.FilterMatchState(v.match_state).name
            for k, v in (r.rai_filter_type_results or {}).items()
        }
        filters_breakdown.append(
            {
                "filter": "rai",
                "execution_state": modelarmor_v1.FilterExecutionState(r.execution_state).name,
                "match_state": modelarmor_v1.FilterMatchState(r.match_state).name,
                "details": f"categories={cats}",
            }
        )

    # 4. Sensitive Data Protection (SDP)
    sdp_entry = result.filter_results.get("sdp")
    if sdp_entry and sdp_entry.sdp_filter_result:
        r = sdp_entry.sdp_filter_result
        insp = r.inspect_result
        deid = r.deidentify_result
        findings = [f.info_type for f in (insp.findings if insp else [])]
        sdp_match = insp.match_state if insp else modelarmor_v1.FilterMatchState.NO_MATCH_FOUND
        sdp_exec = insp.execution_state if insp else modelarmor_v1.FilterExecutionState.EXECUTION_SKIPPED
        deid_preview = deid.data.text if (deid and deid.data and deid.data.text) else None
        filters_breakdown.append(
            {
                "filter": "sdp",
                "execution_state": modelarmor_v1.FilterExecutionState(sdp_exec).name,
                "match_state": modelarmor_v1.FilterMatchState(sdp_match).name,
                "details": f"info_types={findings}, deidentified={bool(deid_preview)}",
            }
        )

    # 5. CSAM (always active)
    csam_entry = result.filter_results.get("csam")
    if csam_entry and csam_entry.csam_filter_filter_result:
        r = csam_entry.csam_filter_filter_result
        filters_breakdown.append(
            {
                "filter": "csam",
                "execution_state": modelarmor_v1.FilterExecutionState(r.execution_state).name,
                "match_state": modelarmor_v1.FilterMatchState(r.match_state).name,
                "details": "Always-on platform safety filter",
            }
        )

    # 6. Virus Scan
    vs_entry = result.filter_results.get("virus_scan")
    if vs_entry and vs_entry.virus_scan_filter_result:
        r = vs_entry.virus_scan_filter_result
        vnames = [n for d in (r.virus_details or []) for n in d.names]
        filters_breakdown.append(
            {
                "filter": "virus_scan",
                "execution_state": modelarmor_v1.FilterExecutionState(r.execution_state).name,
                "match_state": modelarmor_v1.FilterMatchState(r.match_state).name,
                "details": f"size={r.scanned_size}B viruses={vnames}" if r.scanned_size else "Skipped (text-only input)",
            }
        )

    meta = result.sanitization_metadata
    return {
        "filter_match_state": match_name,
        "invocation_result": inv_name,
        "filters": filters_breakdown,
        "deidentified_text": extract_sdp_deidentified_text(result),
        "exclusion_overridden": list(meta.exclusion_rule_overridden_filters) if meta else [],
        "filter_version": meta.filter_version_config.filter_version if (meta and meta.filter_version_config) else "v3",
        "filter_version_alias": meta.filter_version_config.filter_version_alias if (meta and meta.filter_version_config) else "STABLE",
        "custom_error_code": meta.error_code if meta else 0,
        "custom_error_message": meta.error_message if meta else "",
    }


def explain_result(
    result: modelarmor_v1.SanitizationResult,
    *,
    label: str = "Model Armor Sanitization Verdict",
    print_table: bool = True,
) -> Dict[str, Any]:
    """Pretty-print a beginner-friendly table of the `SanitizationResult` and return its summary dict."""
    summary = format_verdict_summary(result)
    if print_table:
        badge = "🔴 MATCH_FOUND (BLOCKED/FLAGGED)" if summary["filter_match_state"] == "MATCH_FOUND" else "🟢 NO_MATCH_FOUND (CLEAN)"
        print(f"\n=== 🛡️ {label} ===")
        print(
            f"Overall Verdict: {badge} | Invocation: {summary['invocation_result']} "
            f"| Filter Version: {summary['filter_version']} ({summary['filter_version_alias']})"
        )
        print("-" * 92)
        print(f"{'Filter':<20} | {'Execution State':<20} | {'Match State':<18} | {'Details'}")
        print("-" * 92)
        for row in summary["filters"]:
            icon = "🔴" if row["match_state"] == "MATCH_FOUND" else "🟢"
            print(
                f"{row['filter']:<20} | {row['execution_state']:<20} | "
                f"{icon} {row['match_state']:<15} | {row['details']}"
            )
        print("-" * 92)
        if summary["deidentified_text"]:
            print(f"🔒 SDP De-identified Output: {summary['deidentified_text']}")
        if summary["exclusion_overridden"]:
            print(f"⚙️ Exclusion Rule Overrode Filters: {summary['exclusion_overridden']}")
        if summary["custom_error_code"]:
            print(
                f"🚨 Custom Safety Error [{summary['custom_error_code']}]: {summary['custom_error_message']}"
            )
    return summary
