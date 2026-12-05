# 0001: Risk alerts come from rules, not AI

**Status:** accepted

## Context

Alerts influence emergency decisions. They must be predictable, explainable and testable, and traceable to an approved protocol.

## Decision

All alerts and medicine checks are deterministic rules (`app/services/rules.py`). Each one shows its evidence and protocol reference. AI is limited to rewording the overview sentence, and a fact guard checks that wording before it is shown.

## Consequences

- The same input always gives the same alerts, and every rule has a test.
- Clinicians can review the rule table in `docs/risk-rules.md` line by line.
- New rules need code and clinical sign-off. AI cannot add them.
