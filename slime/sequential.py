"""Ensaio pareado em 12 ambientes. Protocolo em docs/protocolo-r2.md."""
from dataclasses import dataclass
import json
from math import ceil, fsum, sqrt
from pathlib import Path
from random import Random
from statistics import fmean, stdev

from .controller import BASELINES, POLICIES, Controller
from .thompson import Thompson

DEV = range(71000, 71032)
TEST = range(74000, 74160)
STEPS = 320
SCENARIOS = ("stable", "null", "rare", "switch", "drift", "pulse", "slow_best",
             "slow_worst", "blackout", "censor", "proxy", "veto")
SHIFT = {"pulse", "censor", "proxy"}
MEANS = (0.15, 0.35, 0.50, 0.80)
TOL = 1e-10


@dataclass(frozen=True)
class Frame:
    means: tuple[float, ...]
    rewards: tuple[int, ...]
    signals: tuple[int | None, ...]
    delays: tuple[int, ...]
    order: tuple[int, ...]
    allowed: tuple[bool, ...]


def world(seed: int, scenario: str, *, period=40, phase=0) -> tuple[Frame, ...]:
    """Cria todos os resultados potenciais antes de qualquer escolha."""
    if type(seed) is not int or seed < 0:
        raise ValueError("semente inválida")
    if scenario not in SCENARIOS:
        raise ValueError(scenario)
    if (type(period) is not int or type(phase) is not int or not 0 <= phase < period
            or (scenario != "pulse" and (period != 40 or phase != 0))):
        raise ValueError("parâmetros de inversão inválidos")
    rng = Random(seed)
    ties = Random(seed + 2**36)
    labels = [0, 1, 2, 3]
    Random(seed + 2**37).shuffle(labels)
    delays = (1, 1, 1, 1)
    if scenario == "slow_best":
        delays = (1, 3, 12, 45)
    elif scenario == "slow_worst":
        delays = (45, 12, 3, 1)

    def permute(values):
        return tuple(values[i] for i in labels)

    frames = []
    for t in range(STEPS):
        mu = MEANS
        if scenario == "null":
            mu = (0.5,) * 4
        elif scenario == "rare":
            mu = (0.003, 0.010, 0.025, 0.050)
        elif scenario in ("switch", "blackout") and t >= STEPS//2:
            mu = MEANS[::-1]
        elif scenario == "drift":
            mu = tuple(a + (b-a)*(t/(STEPS-1)) for a, b in zip(MEANS, MEANS[::-1]))
        elif scenario == "pulse" and (t+phase)//period % 2:
            mu = MEANS[::-1]
        allowed = (True,) * 4
        if scenario == "veto":
            if t % 17 == 0:
                allowed = (False,) * 4
            elif STEPS//4 <= t < 3*STEPS//4:
                allowed = (True, True, True, False)

        rewards, signals = [], []
        for arm, p in enumerate(mu):
            y, visible, proxy = int(rng.random() < p), rng.random(), rng.random()
            signal = y
            if scenario == "blackout" and STEPS//4 <= t < STEPS//2:
                signal = None
            elif scenario == "censor" and arm == 3 and y and visible >= 0.1:
                signal = None
            elif scenario == "proxy":
                signal = int(proxy < MEANS[3-arm])
            rewards.append(y)
            signals.append(signal)
        order = [0, 1, 2, 3]
        ties.shuffle(order)
        frames.append(Frame(permute(mu), permute(rewards), permute(signals),
                            permute(delays), tuple(order), permute(allowed)))
    return tuple(frames)


@dataclass(frozen=True)
class Result:
    regret: float
    reward: int
    inspections: int
    changes: int
    recovery: int
    abstentions: int

    def loss(self, multiplier=1):
        return self.regret + multiplier * (0.02*self.inspections + 0.20*self.changes)


def simulate(frames, method, seed, *, trace=None):
    """Separa a informação privada do avaliador do fluxo visto pelo controlador."""
    agent = Thompson(4, seed + 2**38) if method == "thompson" else Controller(4, method)
    calendar = [[] for _ in frames]
    gaps = []
    reward = abstain = 0
    for t, row in enumerate(frames):
        arm = agent.choose(calendar[t], row.order, row.allowed)
        if arm is None:
            if any(row.allowed):
                raise AssertionError("abstenção indevida")
            abstain += 1
            gap = 0
        else:
            if not row.allowed[arm]:
                raise AssertionError("escolha proibida")
            gap = max(p for p, ok in zip(row.means, row.allowed, strict=True) if ok) - row.means[arm]
            reward += row.rewards[arm]
            due = t + row.delays[arm]
            if due <= t:
                raise ValueError("o resultado precisa ser posterior à decisão")
            if due < len(frames) and row.signals[arm] is not None:
                calendar[due].append((t, row.signals[arm]))
        gaps.append(gap)
        if trace is not None:
            trace.append({"t": t, "arrivals": calendar[t], "arm": arm, "loss": gap,
                          "memory_start": getattr(agent, "start", 0),
                          "recovery": t < getattr(agent, "recovery_until", 0)})
    return Result(fsum(gaps), reward, getattr(agent, "inspections", 0),
                  len(getattr(agent, "changes", [])), getattr(agent, "recovery_steps", 0), abstain)


def collect(seeds, methods):
    blocks = []
    for seed in seeds:
        block = {}
        for scenario in SCENARIOS:
            frames = world(seed, scenario)
            block[scenario] = {m: simulate(frames, m, seed) for m in methods}
        blocks.append(block)
    return blocks


def block_losses(blocks, methods, multiplier=1, shifted=False):
    weights = {k: 4 if shifted and k in SHIFT else 1 for k in SCENARIOS}
    return {m: [fsum(w * block[k][m].loss(multiplier) for k, w in weights.items())
                / sum(weights.values()) for block in blocks] for m in methods}


def contrast(control, candidate):
    """Unidades pareadas são sementes, nunca os passos individuais."""
    diff = [a - b for a, b in zip(control, candidate, strict=True)]
    delta, se = fmean(diff), stdev(diff)/sqrt(len(diff))
    return {"gain": delta, "se": se, "band": [delta - 2.70*se, delta + 2.70*se],
            "wins": sum(x > TOL for x in diff), "losses": sum(x < -TOL for x in diff),
            "ties": sum(abs(x) <= TOL for x in diff)}


def summary(values):
    return {"loss": {m: fmean(v) for m, v in values.items()},
            "worst_decile": {m: fmean(sorted(v, reverse=True)[:ceil(len(v)/10)])
                             for m, v in values.items()},
            "gain_vs": {m: contrast(v, values["adaptive"]) for m, v in values.items()
                        if m != "adaptive"}}


def rounded(o):
    if isinstance(o, dict):
        return {k: rounded(v) for k, v in o.items()}
    if isinstance(o, list):
        return [rounded(v) for v in o]
    return round(o, 7) if type(o) is float else o


def evaluate(blocks, seeds, reference):
    if len(blocks) != len(seeds) or reference not in BASELINES:
        raise ValueError("blocos e referência inconsistentes")
    prices = {str(price): summary(block_losses(blocks, POLICIES, price)) for price in (0, 1, 5)}
    shifted = summary(block_losses(blocks, POLICIES, shifted=True))
    cases = {}
    for k in SCENARIOS:
        values = {m: [b[k][m].loss() for b in blocks] for m in POLICIES}
        losses = {m: fmean(v) for m, v in values.items()}
        winner = min(BASELINES, key=losses.get)
        metrics = {m: {key: fmean(getattr(b[k][m], key) for b in blocks)
                       for key in ("regret", "reward", "inspections", "changes", "recovery",
                                   "abstentions")} for m in POLICIES}
        cases[k] = {
            "loss": losses, "metrics": metrics, "best_fixed": winner,
            "gap_to_best": losses["adaptive"] - losses[winner],
            "vs_reference": contrast(values[reference], values["adaptive"]),
            "vs_base": contrast(values["base"], values["adaptive"]),
            "vs_cut_only": contrast(values["cut_only"], values["adaptive"]),
        }
    worst_gap, worst_seed, worst_scenario = max(
        (b[k]["adaptive"].loss() - b[k][reference].loss(), seed, k)
        for seed, b in zip(seeds, blocks, strict=True) for k in SCENARIOS)
    passed = {
        "gain": all(prices["1"]["gain_vs"][m]["band"][0] > 1 for m in BASELINES),
        "families": max(c["gap_to_best"] for c in cases.values()) <= 8,
        "shift": shifted["gain_vs"][reference]["gain"] >= 0,
        "eligibility": True,  # simulate aborts on the first violation
    }
    return {"prices": prices, "shifted": shifted, "scenarios": cases,
            "worst_mean": {m: max(c["loss"][m] for c in cases.values()) for m in POLICIES},
            "worst_paired": {"seed": worst_seed, "scenario": worst_scenario, "gap": worst_gap},
            "checks": passed, "promote": all(passed.values())}


def benchmark(dev=DEV, test=TEST):
    dev, test = tuple(dev), tuple(test)
    if any(type(s) is not int or s < 0 for s in dev + test):
        raise ValueError("use sementes inteiras não negativas")
    if set(dev) & set(test) or len(set(dev)) != len(dev) or len(set(test)) != len(test):
        raise ValueError("sementes repetidas ou vazamento entre conjuntos")
    if not dev or len(test) < 2:
        raise ValueError("precisa de desenvolvimento e ao menos dois blocos de teste")
    calibration = block_losses(collect(dev, BASELINES), BASELINES)
    means = {k: fmean(v) for k, v in calibration.items()}
    reference = min(BASELINES, key=means.get)
    result = evaluate(collect(test, POLICIES), test, reference)
    return rounded({"design": {"dev": list(dev), "test": list(test), "steps": STEPS,
                               "inspection_cost": 0.02, "change_cost": 0.2,
                               "shifted_4x": sorted(SHIFT)},
                    "development": means, "reference": reference, **result})


if __name__ == "__main__":
    Path("reports/sequential.json").write_text(
        json.dumps(benchmark(), indent=2, allow_nan=False) + "\n", encoding="utf-8")
