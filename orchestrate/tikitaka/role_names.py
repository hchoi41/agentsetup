"""Role names shared by job validation, preset resolution and review scheduling."""
from __future__ import annotations

import re

PRIMARY = ("accuracy_reviewer", "cold_reviewer")
PAIR = ("accuracy_reviewer_2", "cold_reviewer_2")
MANDATORY = ("orchestrator", "builder", *PRIMARY, "judge", "auditor")
OPTIONAL = ("researcher", *PAIR, "qa_qc", "source_checker")
STAGES = ("before_plan", "build", "review", "verdict", "after_loop", "final")
DEFAULT_STAGE = {
    "orchestrator": None,
    "researcher": "before_plan",
    "builder": "build",
    **dict.fromkeys((*PRIMARY, *PAIR), "review"),
    "judge": "verdict",
    "qa_qc": "after_loop",
    "auditor": "final",
    "source_checker": None,
}

_REPEAT = re.compile(r"(accuracy_reviewer|cold_reviewer)_n([2-9]|[1-9][0-9]+)")


def is_repeated_reviewer(name: str) -> bool:
    return _REPEAT.fullmatch(name) is not None


def is_builtin(name: str) -> bool:
    return name in DEFAULT_STAGE or is_repeated_reviewer(name)


def primary_reviewers(names) -> list[str]:
    """Accuracy then cold, in slot order. The separately activated pair is excluded."""
    result = []
    for base in PRIMARY:
        family = [n for n in names if n == base or (n.startswith(base) and is_repeated_reviewer(n))]
        result.extend(sorted(family, key=lambda n: (len(n), n)))
    return result
