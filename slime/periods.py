"""Diagnóstico de instabilidade quando a mudança compete com a memória."""
import json
from pathlib import Path
from random import Random
from statistics import fmean

from .controller import DIAGNOSTICS
from .sequential import STEPS, contrast, rounded, simulate, world

SEEDS = range(81000, 81096)
PERIODS = (10, 20, 30, 40, 50, 60, 80, 120, 160)
METHODS = ("base", "ucb", "periodic", "adaptive", "cut_only", *DIAGNOSTICS)


def cases(seed):
    yield "stable", world(seed, "stable")
    yield "null", world(seed, "null")
    phases = Random(seed + 2**39)
    for period in PERIODS:
        yield f"zero_{period}", world(seed, "pulse", period=period)
        yield f"offset_{period}", world(seed, "pulse", period=period, phase=phases.randrange(period))


def analyze(runs):
    base = [row["base"].loss() for row in runs]
    summary = {}
    for method in METHODS:
        losses = [row[method].loss() for row in runs]
        changes = [row[method].changes for row in runs]
        summary[method] = {"loss": fmean(losses), "changes": fmean(changes),
                           "any_change": fmean(x > 0 for x in changes),
                           "gain_vs_base": contrast(base, losses)}
    return summary


def benchmark(seeds=SEEDS):
    seeds = tuple(seeds)
    if (len(seeds) < 2 or any(type(s) is not int or s < 0 for s in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError("pelo menos dois blocos distintos")
    runs = {}
    overall = {m: [] for m in METHODS}
    for seed in seeds:
        block = {m: [] for m in METHODS}
        for name, frames in cases(seed):
            row = {m: simulate(frames, m, seed) for m in METHODS}
            runs.setdefault(name, []).append(row)
            for m in METHODS:
                block[m].append(row[m].loss())
        for m in METHODS:
            overall[m].append(fmean(block[m]))
    detail = {key: analyze(rows) for key, rows in runs.items()}
    summary = {}
    for m in METHODS:
        diff = contrast(overall["base"], overall[m])
        worst = min(detail, key=lambda k: detail[k][m]["gain_vs_base"]["gain"])
        gain = detail[worst][m]["gain_vs_base"]["gain"]
        summary[m] = {"loss": fmean(overall[m]), "gain_vs_base": diff,
                      "worst_vs_base": worst, "worst_gain": gain}
        if m in DIAGNOSTICS:
            summary[m]["retest"] = diff["gain"] > 1 and diff["band"][0] > 0 and gain >= -8
    return rounded({"seeds": list(seeds), "steps": STEPS, "summary": summary, "cases": detail})


if __name__ == "__main__":
    Path("reports/periods.json").write_text(
        json.dumps(benchmark(), indent=2, allow_nan=False) + "\n", encoding="utf-8")
