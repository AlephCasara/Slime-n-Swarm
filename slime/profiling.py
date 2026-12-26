"""Custo de implementação do controle sequencial. Execute python3 -m slime.profiling."""

from itertools import permutations
from random import Random
from statistics import median, quantiles
from sys import getsizeof
from time import process_time_ns

from .controller import Controller


METHODS = ("base", "cut_only", "adaptive")
ORDERS = tuple(permutations(METHODS))
MASK = (True,) * 4
STEPS = 320


def tape(changing):
    """Um desfecho por origem, comum aos quatro braços, com atraso de um passo."""
    rng = Random(4401)
    return tuple(([(t, (t // 80) % 2 if changing else 1)],
                  tuple(rng.sample(range(4), 4)), MASK) for t in range(STEPS))


def measure(method, inputs):
    learner = Controller(4, method)
    learner.choose([], (0, 1, 2, 3), MASK)
    start = process_time_ns()
    for arrivals, order, allowed in inputs:
        learner.choose(arrivals, order, allowed)
    elapsed = process_time_ns() - start
    return elapsed / 1000, learner.inspections, len(learner.changes), learner.recovery_steps


def summarize(values):
    q1, _, q3 = quantiles(values, n=4, method="inclusive")
    return f"{median(values):.2f} [{q1:.2f}, {q3:.2f}]"


def profile(changing):
    inputs = tape(changing)
    durations = {m: [] for m in METHODS}
    events = {}
    # Uma volta de aquecimento. Cada volta usa as seis ordens possíveis.
    for cycle in range(11):
        for order in ORDERS:
            for method in order:
                elapsed, *counts = measure(method, inputs)
                if events.setdefault(method, counts) != counts:
                    raise RuntimeError("Trajetória inconsistente")
                if cycle:
                    durations[method].append(elapsed)

    print("Inversões" if changing else "Constante", "· CPU em µs por 320 chamadas")
    for method in METHODS:
        print(method, summarize(durations[method]), "inspeções/cortes/recuperação", events[method])
    for a, b in (("cut_only", "base"), ("adaptive", "base"), ("adaptive", "cut_only")):
        diff = [x-y for x, y in zip(durations[a], durations[b], strict=True)]
        print(a, "menos", b, summarize(diff))


def retention():
    """Capacidade rasa das listas, sem cronômetro e sem estimar RSS."""
    print("Método, passos, início da memória, cortes, bytes de choices + signals")
    for method in METHODS:
        learner = Controller(4, method)
        for t in range(100_000):
            arrivals = [(t-1, ((t-1)//80) % 2)] if t else []
            learner.choose(arrivals, (0, 1, 2, 3), MASK)
            if t+1 in (1000, 10_000, 100_000):
                if len(learner.choices) != t+1 or len(learner.signals) != t+1:
                    raise RuntimeError("A retenção do histórico mudou")
                print(method, t+1, learner.start, len(learner.changes),
                      getsizeof(learner.choices) + getsizeof(learner.signals))


if __name__ == "__main__":
    profile(False)
    profile(True)
    retention()
