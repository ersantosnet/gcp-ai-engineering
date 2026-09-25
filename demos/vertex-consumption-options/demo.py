#!/usr/bin/env python3
"""Vertex AI & Gemini Enterprise Consumption Options Interactive CLI Benchmark (`demo.py`).

Demonstrates all 5 consumption options side-by-side:
1. Provisioned Throughput (Dedicated GSU SLA)
2. Standard PayGo (1.0x Baseline)
3. Priority PayGo (1.8x Premium, High Precedence, 429 Protection)
4. Flex PayGo (0.5x / 50% Discount, Latency-Tolerant)
5. Batch Inference (0.5x / 50% Discount, Bulk Asynchronous)

Usage:
  uv run python demo.py          # Runs in realistic mock simulation mode
  uv run python demo.py --live   # Executes against live Vertex AI API
  uv run python demo.py --model gemini-2.5-pro
"""

from __future__ import annotations

import argparse
import sys
import time

from consumption_client import (
    ConsumptionRequest,
    ConsumptionTier,
    VertexConsumptionClient,
)
from consumption_router import (
    EnterpriseConsumptionRouter,
    LatencyTolerance,
    WorkloadCriticality,
    WorkloadMetadata,
)
from finops_calculator import (
    calculate_monthly_finops,
    calculate_pt_break_even,
    compare_all_tiers_for_request,
)

# ANSI Colors for terminal output
BOLD = "\033[1m"
GREEN = "\033[32m"
BLUE = "\033[34m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
MAGENTA = "\033[35m"
RED = "\033[31m"
RESET = "\033[0m"


def print_banner():
    print(f"\n{BOLD}{CYAN}========================================================================================{RESET}")
    print(f"{BOLD}{CYAN}   🚀 Vertex AI & Gemini Enterprise Consumption Options Demo (`demos/vertex-consumption-options`) {RESET}")
    print(f"{BOLD}{CYAN}========================================================================================{RESET}")
    print(f"{CYAN}Grounded in NotebookLM (P1: 52c2b8dc-d9f0-430a-8db2-00cf11c6a825) & Official Google Architecture{RESET}\n")


def run_scenario_1_pt(client: VertexConsumptionClient, model: str):
    print(f"{BOLD}{BLUE}[SCENARIO 1] Provisioned Throughput (PT) — Mission-Critical Always-On Baseload{RESET}")
    print("Workload: Enterprise Core Banking Assistant requiring strict latency SLA & zero 429 throttling.")
    print("Mechanism: Fixed GSU subscription; dedicated isolated queue.")
    
    req = ConsumptionRequest(
        prompt="Authenticate user session 84920 and verify compliance policies.",
        tier=ConsumptionTier.PROVISIONED_THROUGHPUT,
        model=model,
    )
    res = client.generate(req)
    
    print(f"  • Header:        {CYAN}{res.headers_sent}{RESET}")
    print(f"  • Endpoint:      {res.endpoint_used}")
    print(f"  • Traffic Type:  {BOLD}{GREEN}{res.traffic_type}{RESET}")
    print(f"  • Latency:       {BOLD}{res.latency_ms:.1f} ms{RESET}")
    print(f"  • Marginal Cost: {GREEN}$0.0000000 (Covered by GSU term subscription){RESET}")
    print(f"  • Response:      {res.text[:80]}...\n")


def run_scenario_2_standard(client: VertexConsumptionClient, model: str):
    print(f"{BOLD}[SCENARIO 2] Standard PayGo — Everyday Operations & Variable Demand{RESET}")
    print("Workload: General public FAQ inquiry and conversational support.")
    print("Mechanism: Standard on-demand per-token pricing (1.0x rate) with Dynamic Shared Quota (DSQ).")
    
    req = ConsumptionRequest(
        prompt="Explain the difference between synchronous and asynchronous cloud microservices.",
        tier=ConsumptionTier.STANDARD_PAYGO,
        model=model,
    )
    res = client.generate(req)
    
    print(f"  • Header:        {CYAN}{res.headers_sent}{RESET}")
    print(f"  • Traffic Type:  {BOLD}{res.traffic_type}{RESET}")
    print(f"  • Latency:       {res.latency_ms:.1f} ms")
    print(f"  • Token Pricing: 1.0x (Standard rate)")
    print(f"  • Estimated Cost:{GREEN} ${res.estimated_cost_usd:.6f}{RESET}")
    print(f"  • Response:      {res.text[:80]}...\n")


def run_scenario_3_priority(router: EnterpriseConsumptionRouter, model: str):
    print(f"{BOLD}{YELLOW}[SCENARIO 3] Priority PayGo — Spike Protection & Throttling Resilience{RESET}")
    print("Workload: Black Friday checkout order validation experiencing high system-wide contention.")
    print("Mechanism: Priority header X-Vertex-AI-LLM-Shared-Request-Type: priority routes to priority queue.")
    
    workload = WorkloadMetadata(
        task_name="Checkout High Spiking Traffic",
        criticality=WorkloadCriticality.CRITICAL,
        latency_tolerance=LatencyTolerance.INTERACTIVE,
    )
    
    print("  ⚠️ Simulating unexpected traffic burst on Standard PayGo...")
    time.sleep(0.2)
    print(f"  {RED}↳ Standard PayGo encounters 429 RESOURCE_EXCEEDED!{RESET}")
    print(f"  {BOLD}{GREEN}↳ Router automatically escalates request to Priority PayGo...{RESET}")
    
    res = router.execute(
        prompt="Validate customer cart #991024 for immediate high-value checkout authorization.",
        workload=workload,
        model=model,
        simulate_rate_limit=True,
    )
    
    print(f"  • Escalated Tier:{BOLD}{YELLOW} {res.tier_requested.value.upper()}{RESET}")
    print(f"  • Header:        {CYAN}{res.headers_sent}{RESET}")
    print(f"  • Traffic Type:  {BOLD}{YELLOW}{res.traffic_type}{RESET}")
    print(f"  • Latency:       {BOLD}{res.latency_ms:.1f} ms (High Precedence Queue){RESET}")
    print(f"  • Premium Rate:  1.8x Standard (~80% premium for SLA protection)")
    print(f"  • Estimated Cost:{GREEN} ${res.estimated_cost_usd:.6f}{RESET}")
    print(f"  • Response:      {res.text[:80]}...\n")


def run_scenario_4_flex(client: VertexConsumptionClient, model: str):
    print(f"{BOLD}{GREEN}[SCENARIO 4] Flex PayGo (Deferred) — Latency-Tolerant 50% Cost-Cutting{RESET}")
    print("Workload: Nightly product catalog auto-tagging & multi-language translation.")
    print("Mechanism: Header X-Vertex-AI-LLM-Shared-Request-Type: flex trades immediate speed for 50% discount.")
    
    req = ConsumptionRequest(
        prompt="Translate and extract structured SEO metadata from the product description catalog.",
        tier=ConsumptionTier.FLEX_PAYGO,
        model=model,
    )
    res = client.generate(req)
    
    print(f"  • Header:        {CYAN}{res.headers_sent}{RESET}")
    print(f"  • Traffic Type:  {BOLD}{GREEN}{res.traffic_type}{RESET}")
    print(f"  • Latency:       {res.latency_ms:.1f} ms (Queued / Deferred Execution)")
    print(f"  • Discount Rate: {BOLD}{GREEN}50% Discount (0.5x standard price){RESET}")
    print(f"  • Estimated Cost:{GREEN} ${res.estimated_cost_usd:.6f}{RESET}")
    print(f"  • Response:      {res.text[:80]}...\n")


def run_scenario_5_batch(client: VertexConsumptionClient, model: str):
    print(f"{BOLD}{MAGENTA}[SCENARIO 5] Batch Inference — Massive Asynchronous Offline Corpora{RESET}")
    print("Workload: Batch sentiment extraction across thousands of customer survey records.")
    print("Mechanism: Asynchronous batchPredictionJobs API with Cloud Storage / BigQuery integration.")
    
    prompts = [
        "Analyze sentiment for customer review #001",
        "Analyze sentiment for customer review #002",
        "Analyze sentiment for customer review #003",
        "Analyze sentiment for customer review #004",
        "Analyze sentiment for customer review #005",
    ]
    job = client.submit_batch_job(prompts, model=model)
    
    print(f"  • Job ID:        {CYAN}{job.job_id}{RESET}")
    print(f"  • Status:        {BOLD}{GREEN}{job.status}{RESET}")
    print(f"  • Requests:      {job.total_requests} items processed asynchronously")
    print(f"  • Discount Rate: {BOLD}{GREEN}50% Discount (0.5x standard price) + 0 online quota impact{RESET}")
    print(f"  • Estimated Cost:{GREEN} ${job.estimated_cost_usd:.6f}{RESET}\n")


def print_comparison_table(model: str):
    print(f"{BOLD}{CYAN}----------------------------------------------------------------------------------------{RESET}")
    print(f"{BOLD}📊 Side-by-Side Consumption Options Comparison Matrix ({model}){RESET}")
    print(f"{BOLD}{CYAN}----------------------------------------------------------------------------------------{RESET}")
    
    comp = compare_all_tiers_for_request(model, prompt_tokens=100_000, candidate_tokens=25_000)
    
    header = f"{'Option':<24} | {'Multiplier':<10} | {'Cost (125k Tok)':<15} | {'Delta vs Std':<12} | {'SLA & Latency Profile'}"
    print(f"{BOLD}{header}{RESET}")
    print("-" * 92)
    
    rows = [
        ("Provisioned Throughput", "Fixed GSU", "$0.0000 (GSU)", "-100%", "Dedicated Capacity, 0 Contention, <350ms"),
        ("Priority PayGo", "1.8x", f"${comp['priority_paygo']['cost_usd']:.5f}", "+80%", "High Precedence Queue, Low 429s, ~400ms"),
        ("Standard PayGo", "1.0x", f"${comp['standard_paygo']['cost_usd']:.5f}", "Baseline (0%)", "Dynamic Shared Quota, Best-effort, ~650ms"),
        ("Flex PayGo", "0.5x", f"${comp['flex_paygo']['cost_usd']:.5f}", "-50%", "Sheddable Queue, Tolerates Latency, ~1200ms+"),
        ("Batch Inference", "0.5x", f"${comp['batch_inference']['cost_usd']:.5f}", "-50%", "Out-of-band Asynchronous (~24h turnaround)"),
    ]
    
    for opt, mult, cost, delta, profile in rows:
        color = GREEN if "-" in delta else (YELLOW if "+" in delta else BLUE)
        print(f"{opt:<24} | {mult:<10} | {cost:<15} | {color}{delta:<12}{RESET} | {profile}")
    print(f"{BOLD}{CYAN}----------------------------------------------------------------------------------------{RESET}\n")


def print_finops_roi(model: str):
    print(f"{BOLD}💰 Enterprise FinOps Monthly ROI Analysis (50M Tokens/Month Volume){RESET}")
    finops = calculate_monthly_finops(
        model=model,
        monthly_tokens_millions=50.0,
        offline_ratio=0.35,  # 35% routed to Flex/Batch
        priority_ratio=0.15, # 15% routed to Priority for VIP
    )
    print(f"  • Standard PayGo Baseline:  ${finops['baseline_monthly_spend_usd']:,.2f} / month")
    print(f"  • Tiered Strategy Spend:    ${finops['optimized_monthly_spend_usd']:,.2f} / month")
    print(f"  • {BOLD}{GREEN}Net Monthly Savings:        ${finops['monthly_savings_usd']:,.2f} / month ({finops['savings_percentage']}% Net Savings){RESET}")
    
    pt_analysis = calculate_pt_break_even(model=model, term="1-year", gsus_needed=1)
    print(f"\n{BOLD}🎯 Provisioned Throughput Break-Even Point:{RESET}")
    print(f"  • 1 GSU (1-Year Term) Cost: ${pt_analysis['monthly_fixed_commitment_usd']:,.2f} / month")
    print(f"  • Volume Break-Even:        {pt_analysis['break_even_monthly_tokens_millions']:.1f}M tokens / month")
    print(f"  • {CYAN}{pt_analysis['recommendation']}{RESET}\n")


def main():
    parser = argparse.ArgumentParser(description="Vertex AI Consumption Options Benchmark CLI")
    parser.add_argument("--live", action="store_true", help="Run live calls against Vertex AI (requires GCP credentials)")
    parser.add_argument("--model", type=str, default="gemini-2.5-flash", help="Target Gemini model ID")
    args = parser.parse_args()

    mock_mode = not args.live

    print_banner()
    mode_label = f"{RED}LIVE VERTEX AI API{RESET}" if args.live else f"{GREEN}MOCK SIMULATION ENGINE{RESET}"
    print(f"Execution Mode: {mode_label} | Model: {BOLD}{args.model}{RESET}\n")

    client = VertexConsumptionClient(mock_mode=mock_mode)
    router = EnterpriseConsumptionRouter(client=client)

    run_scenario_1_pt(client, args.model)
    run_scenario_2_standard(client, args.model)
    run_scenario_3_priority(router, args.model)
    run_scenario_4_flex(client, args.model)
    run_scenario_5_batch(client, args.model)

    print_comparison_table(args.model)
    print_finops_roi(args.model)

    print(f"{BOLD}{GREEN}✔ All 5 Consumption Options Demonstrated Successfully!{RESET}")
    print(f"To launch the interactive visual dashboard, run: {CYAN}uv run python web_ui.py{RESET}\n")


if __name__ == "__main__":
    main()
