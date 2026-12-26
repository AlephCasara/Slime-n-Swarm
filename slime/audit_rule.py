"""Diagnóstico posterior de uma regra de auditoria sem programação dinâmica."""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path

from .identifiability import BUDGETS, FEES, FLIPS, HIGH, HORIZONS, Trial, evaluate, plan

VOTE_GAIN = F(9, 100)
DISAGREE = F(8, 25)
EXTRA_HORIZONS = (1, 3, 4, 5, 6, 9, 15)
EXTRA_FEES = (0, F(1, 1000), F(1, 100), F(9, 725), F(1, 50), F(9, 100), F(11, 40))


def _next_vote(rounds, fee):
    """Ganho após voltar ao empate, esperando a primeira ausência com valor positivo."""
    # j passos até a próxima ausência, com probabilidade 2**(-j).
    # n conta os j >= 1 com (rounds - 1 - j) * VOTE_GAIN > fee.
    n = rounds - 2 - fee // VOTE_GAIN
    if n <= 0:
        return F(0)
    # Soma geométrica finita de 2**(-j) * ((rounds - 1 - j) * VOTE_GAIN - fee).
    base = (rounds - 3) * VOTE_GAIN - fee
    return base + (n * VOTE_GAIN - base) / 2**n


@dataclass(frozen=True)
class AuditRule:
    """Decisão após uma ausência, sem consultar a tabela do planejador."""

    fee: F | int

    def __post_init__(self):
        if type(self.fee) not in (int, F) or self.fee < 0:
            raise ValueError("taxa exata não negativa necessária")

    def buy(self, rounds: int, left: int, balance: int) -> bool:
        """Rodadas incluindo a atual, cota remanescente e votos líquidos."""
        if (type(rounds) is not int or rounds < 1 or type(left) is not int or left < 0
                or type(balance) is not int):
            raise ValueError("estado inválido")
        if rounds == 1 or left == 0:
            return False
        if balance == 0:
            return VOTE_GAIN * (rounds - 1) > self.fee
        if abs(balance) == 1 and left >= 2:
            return DISAGREE * _next_vote(rounds, self.fee) > self.fee
        return False

    def __contains__(self, state):
        # O avaliador original consulta "state in planned" após uma ausência.
        return self.buy(*state)


def _first_difference(trial, rule, planned):
    """Percorre os estados acessíveis até o primeiro desacordo de compra."""
    reachable = {(trial.budget, 0)}
    for rounds in range(trial.horizon, 0, -1):
        future = reachable.copy()  # sempre pode haver um resultado visível
        for left, balance in sorted(reachable):
            state = rounds, left, balance
            buy = state in rule
            if buy != (state in planned):
                return {"rounds": rounds, "left": left, "balance": balance,
                        "rule_buys": buy, "dp_buys": not buy}
            if buy:
                future.update(((left - 1, balance - 1), (left - 1, balance + 1)))
        reachable = future
    return None


def _results(trial, flip, strategy):
    outcomes = [evaluate(trial, world, flip, "adaptive", strategy) for world in (0, 1)]
    if outcomes[0] != outcomes[1]:
        raise AssertionError((trial, flip, "quebra de simetria"))
    return outcomes[0]


def _grid(horizons, budgets, fees):
    stats = {str(f): dict(rule_wins=0, ties=0, rule_losses=0, same_audits=0,
                          same_regret_and_audits=0) for f in FLIPS}
    differences = []
    for horizon, budget, fee in product(horizons, budgets, fees):
        trial = Trial(horizon, budget, fee)
        rule = AuditRule(fee)
        value, planned, _ = plan(trial)
        first = _first_difference(trial, rule, planned)
        outcomes = {}
        for flip in FLIPS:
            loss, used = _results(trial, flip, rule)
            dp_loss, dp_used = _results(trial, flip, planned)
            gap = loss - dp_loss
            if flip == 0 and (dp_loss != horizon * HIGH - value or gap < 0):
                raise AssertionError((trial, "inconsistência no ótimo nominal"))
            if first is None and (gap or used != dp_used):
                raise AssertionError((trial, flip, "decisões iguais com resultados distintos"))
            row = stats[str(flip)]
            row["rule_wins" if gap < 0 else "rule_losses" if gap > 0 else "ties"] += 1
            row["same_audits"] += used == dp_used
            row["same_regret_and_audits"] += gap == 0 and used == dp_used
            if first is not None:
                outcomes[str(flip)] = dict(rule_regret=str(loss), dp_regret=str(dp_loss),
                                           rule_minus_dp=str(gap), rule_audits=str(used),
                                           dp_audits=str(dp_used))
        if first is not None:
            differences.append(dict(horizon=horizon, budget=budget, fee=str(fee),
                                    first_difference=first, by_flip=outcomes))
    trials = len(horizons) * len(budgets) * len(fees)
    return {
        "horizons": list(horizons), "budgets": list(budgets), "fees": list(map(str, fees)),
        "trials": trials, "cells": trials * len(FLIPS),
        "trials_with_identical_decisions": trials - len(differences),
        "by_flip": stats, "divergent_trials": differences,
    }


def benchmark():
    """Compara decisões, arrependimento líquido de taxas e uso de auditorias."""
    return {
        "analysis": "post_hoc", "worlds": [0, 1], "flips": list(map(str, FLIPS)),
        "original": _grid(HORIZONS, BUDGETS, FEES),
        "extra_k_le_4": _grid(EXTRA_HORIZONS, (0, 1, 2, 3, 4), EXTRA_FEES),
        "extra_k_gt_4": _grid(EXTRA_HORIZONS, (5, 6, 8), EXTRA_FEES),
    }


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "reports" / "audit_rule.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(benchmark(), indent=2, allow_nan=False) + "\n", encoding="utf-8")
