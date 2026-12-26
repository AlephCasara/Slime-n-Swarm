"""Conservative dispatch over an explicitly classified task, never an executor."""
from dataclasses import dataclass, replace
from enum import StrEnum
from fractions import Fraction

from .controller import Controller
from .decision import Plan, Problem, SearchLimit, solve
from . import filtering, portfolio, ranking


class Task(StrEnum):
    DIRECT = "direct"
    EXACT = "exact"
    CREATIVE = "creative"
    OPEN = "open"
    SINGLE = "single"
    SEQUENTIAL = "sequential"


@dataclass(frozen=True)
class Recommendation:
    method: str
    plan: Plan | None = None
    controller: Controller | None = None
    outcome: portfolio.Outcome | None = None


def route(task: Task, *, goal_defined: bool, evidence_valid: bool = False,
          model: Problem | None = None, max_states: int | None = None,
          arms: int | None = None, price: int | Fraction | None = None,
          policy: str | None = None) -> Recommendation:
    """Route known task types. Eligibility of each act lives in the model.

    No ranking with absent/invalid evidence or unquantified preferences.
    A new information source or a changed objective warrants a new call.
    """
    if (type(task) is not Task or type(goal_defined) is not bool
            or type(evidence_valid) is not bool):
        raise ValueError("expected explicit task, objective and evidence flags")
    if not goal_defined:
        return Recommendation("clarify")
    if task in (Task.DIRECT, Task.EXACT, Task.CREATIVE):
        return Recommendation(task.value)
    if not evidence_valid:
        return Recommendation("audit")
    if task == Task.OPEN:
        return Recommendation("compare_without_ranking")
    if task == Task.SEQUENTIAL:
        if price is not None:
            raise ValueError("planning price applies to single decisions")
        if arms is None:
            return Recommendation("evaluate_sequential_policies")
        method = "base" if policy is None else policy
        return Recommendation(method, controller=Controller(arms, method))
    if arms is not None:
        raise ValueError("arms require a sequential task")
    if model is None:
        return Recommendation("specify_model")
    if type(model) is not Problem:
        raise ValueError("invalid finite model")
    if price is not None:
        method = "size" if policy is None else policy
        limit = portfolio.LIMIT if max_states is None else max_states
        if method in filtering.THRESHOLDS:
            selected = filtering.screen(model, method)
            result = ranking.run(selected.model, price, "size", max_states=limit)
            outcome = replace(result, selector_units=result.selector_units + selected.units)
        else:
            outcome = ranking.run(model, price, method, max_states=limit)
        return Recommendation(method, outcome.plan, outcome=outcome)
    if policy is not None:
        raise ValueError("supply a planning price for policy selection")
    try:
        limit = 10000 if max_states is None else max_states
        return Recommendation("finite", solve(model, "pruned", max_states=limit))
    except SearchLimit:
        return Recommendation("suspend")
