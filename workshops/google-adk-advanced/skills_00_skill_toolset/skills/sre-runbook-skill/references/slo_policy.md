# Enterprise SLO & Error Budget Policy (`slo_policy.md`)

- **Tier-0 Payment Services:** 99.99% monthly availability target (4.32 minutes monthly error budget).
- **Fast Burn Alert:** 14.4x burn rate over 1 hour -> Page on-call SRE immediately and trigger automated canary rollback.
- **Slow Burn Alert:** 3.0x burn rate over 6 hours -> Open Jira ticket and freeze non-emergency releases.
