"""Termination reasons offered by the Core HR form, split by who decided the exit.

People Analytics reads this list to tell "Chose to leave" exits from "Company decision" exits
(HR dashboard, 3.2.1) and to train the attrition model on voluntary leavers only (3.2.3).
Keep it in step with SEPARATION_REASONS in frontend/src/modules/core-hr/pages/EmployeeProfilePage.tsx.
"""

import re

VOLUNTARY_REASONS: tuple[str, ...] = (
    "Career Growth Opportunity",
    "Compensation & Market Offer",
    "Workload & Burnout",
    "Relocation",
    "Personal Reasons",
    "Retirement",
)

INVOLUNTARY_REASONS: tuple[str, ...] = (
    "Performance Separation",
    "Misconduct Dismissal",
    "Layoff / Redundancy",
    "Position Eliminated",
    "End of Fixed-Term Contract",
)


def _key(reason: str) -> str:
    # "PerformanceSeparation", "performance separation" -> "performanceseparation"
    return re.sub(r"[^a-z0-9]", "", reason.lower())


_CATEGORY = {_key(r): "voluntary" for r in VOLUNTARY_REASONS} | {
    _key(r): "involuntary" for r in INVOLUNTARY_REASONS
}


def separation_category(reason: str) -> str | None:
    """'voluntary' / 'involuntary' for a listed reason, None for free text."""
    return _CATEGORY.get(_key(reason))
