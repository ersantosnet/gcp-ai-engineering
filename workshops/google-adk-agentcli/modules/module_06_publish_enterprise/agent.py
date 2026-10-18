"""Enterprise HR & Benefits Advisor Agent for Gemini Enterprise.

================================================================================
AGENT METADATA:
- Name: Enterprise Benefits Advisor
- Registration Target: Gemini Enterprise & Google Cloud Agent Registry
- Specification: A2A (Agent-to-Agent) Protocol v1.0.0 & ADK Native
- Model: gemini-3.8-flash
- CLI Command: agents-cli publish gemini-enterprise --mode a2a --agent-card agent_card.json
================================================================================

💡 Learning Note: Gemini Enterprise Agent Discovery
---------------------------------------------------
Agents published to Gemini Enterprise appear directly in Google Workspace
(e.g., side panel in Google Docs, Gmail, and Google Chat) or the enterprise Gemini portal.
To ensure seamless invocation across organizations:
1. Provide a comprehensive `agent_card.json` that details capabilities and auth scopes.
2. Structure tool inputs with explicit types and clear docstrings.
3. Keep answers grounded, objective, and compliant with corporate HR guidelines.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from google.genai import types
from google.adk.agents import Agent

# ------------------------------------------------------------------------------
# Logging & Domain Data
# ------------------------------------------------------------------------------
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - [%(levelname)s] - %(name)s: %(message)s",
)
logger = logging.getLogger("EnterpriseBenefitsAdvisor")

# Knowledge base for enterprise healthcare policies
BENEFITS_CATALOG = {
    "PPO": {
        "annual_deductible_individual": 750.00,
        "annual_deductible_family": 1500.00,
        "out_of_pocket_max_individual": 3000.00,
        "primary_care_copay": 25.00,
        "specialist_copay": 45.00,
        "preventative_care": "100% covered, $0 copay",
        "prescription_generic": 10.00,
    },
    "HDHP": {
        "annual_deductible_individual": 1600.00,
        "annual_deductible_family": 3200.00,
        "out_of_pocket_max_individual": 4000.00,
        "primary_care_copay": "Deductible then 10% coinsurance",
        "specialist_copay": "Deductible then 10% coinsurance",
        "preventative_care": "100% covered, $0 copay",
        "hsa_employer_contribution": 1000.00,
    },
}

# ------------------------------------------------------------------------------
# Domain Tools
# ------------------------------------------------------------------------------

def query_benefits_policy(plan_type: str, category: str = "all") -> Dict[str, Any]:
    """Retrieves official policy terms for enterprise health insurance plans.

    Args:
        plan_type: Health plan tier: 'PPO' or 'HDHP'.
        category: Specific coverage field (e.g. 'primary_care_copay', 'annual_deductible_individual') or 'all'.

    Returns:
        Dictionary containing coverage and copay specifications.
    """
    clean_plan = plan_type.upper().strip()
    logger.info("Querying benefits policy: plan=%s, category=%s", clean_plan, category)

    if clean_plan not in BENEFITS_CATALOG:
        return {
            "status": "ERROR",
            "message": f"Plan type '{plan_type}' not recognized. Available plans: PPO, HDHP.",
        }

    plan_details = BENEFITS_CATALOG[clean_plan]
    if category.lower() != "all" and category.lower() in plan_details:
        return {
            "status": "SUCCESS",
            "plan": clean_plan,
            "category": category,
            "value": plan_details[category.lower()],
        }

    return {
        "status": "SUCCESS",
        "plan": clean_plan,
        "details": plan_details,
    }


def calculate_401k_match(annual_salary: float, contribution_percent: float) -> Dict[str, Any]:
    """Calculates the annual employer 401(k) retirement match.

    Company Matching Formula:
    - 100% match on the first 3% of eligible compensation.
    - 50% match on the next 2% of eligible compensation.
    - Maximum company match is 4.0% of annual salary.

    Args:
        annual_salary: Employee's gross annual salary in USD.
        contribution_percent: Employee's elective contribution percentage (0 to 100).

    Returns:
        Dictionary with annual employee savings, company match, and total contribution.
    """
    logger.info("Calculating 401k match: salary=$%.2f, contribution=%.1f%%", annual_salary, contribution_percent)

    if annual_salary <= 0:
        return {"status": "ERROR", "message": "Annual salary must be greater than zero."}

    # First tier: 100% match up to 3%
    tier1_contrib_pct = min(contribution_percent, 3.0)
    tier1_match_pct = tier1_contrib_pct * 1.0

    # Second tier: 50% match on next 2% (between 3% and 5%)
    tier2_contrib_pct = max(0.0, min(contribution_percent - 3.0, 2.0))
    tier2_match_pct = tier2_contrib_pct * 0.5

    total_match_pct = tier1_match_pct + tier2_match_pct

    employee_annual_usd = annual_salary * (contribution_percent / 100.0)
    company_match_annual_usd = annual_salary * (total_match_pct / 100.0)
    total_annual_savings_usd = employee_annual_usd + company_match_annual_usd

    return {
        "status": "SUCCESS",
        "annual_salary_usd": annual_salary,
        "employee_contribution_pct": contribution_percent,
        "employee_annual_usd": round(employee_annual_usd, 2),
        "company_match_pct": round(total_match_pct, 2),
        "company_match_annual_usd": round(company_match_annual_usd, 2),
        "total_annual_401k_deposit_usd": round(total_annual_savings_usd, 2),
        "is_maximizing_company_match": contribution_percent >= 5.0,
    }


def get_pto_policy_summary(tenure_years: int) -> Dict[str, Any]:
    """Returns annual Paid Time Off (PTO) accrual rates based on company tenure.

    Args:
        tenure_years: Number of completed years at the company.

    Returns:
        Dictionary detailing annual PTO days and rollover rules.
    """
    logger.info("Looking up PTO policy for tenure: %d years", tenure_years)

    if tenure_years < 2:
        days = 18
    elif tenure_years < 5:
        days = 22
    else:
        days = 27

    return {
        "status": "SUCCESS",
        "tenure_years": tenure_years,
        "annual_pto_days": days,
        "annual_pto_hours": days * 8,
        "max_rollover_days": 5,
        "volunteer_days": 2,
    }

# ------------------------------------------------------------------------------
# Agent System Instruction & Instance
# ------------------------------------------------------------------------------

SYSTEM_INSTRUCTION = """You are the Enterprise Benefits & HR Advisor, published in Gemini Enterprise.
Your mission is to help enterprise employees understand their benefits, healthcare coverage, and retirement savings.

Guidelines:
1. Use `query_benefits_policy` for questions regarding PPO or HDHP copays, deductibles, and out-of-pocket maximums.
2. Use `calculate_401k_match` to calculate exact financial contributions. Always inform employees if they are not maximizing the 5% company match.
3. Use `get_pto_policy_summary` for vacation and leave questions.
4. Always maintain confidentiality, use clear currency formatting, and remain strictly grounded in policy numbers.
"""

agent = Agent(
    name="enterprise_benefits_advisor",
    model=os.getenv("AGENT_MODEL", os.getenv("GEMINI_MODEL", "gemini-3.8-flash")),
    instruction=SYSTEM_INSTRUCTION,
    tools=[
        query_benefits_policy,
        calculate_401k_match,
        get_pto_policy_summary,
    ],
    generate_content_config=types.GenerateContentConfig(
        temperature=0.2,
    ),
)

root_agent = agent
