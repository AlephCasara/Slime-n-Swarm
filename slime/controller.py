"""Controlador sequencial online para retornos binários com atraso.

Apenas choose observa dados do mundo, sempre por índice temporal de origem.
As contagens podem esquecer um evento sem apagar seu registro de auditoria.
"""
from dataclasses import dataclass
from math import inf, log, sqrt

from .feedback import validate_request

BASELINES = ("uniform", "greedy", "ucb", "thompson", "base", "window", "periodic")
POLICIES = (*BASELINES, "cut_only", "adaptive")
DIAGNOSTICS = ("fresh", "strict")


@dataclass(frozen=True)
class Change:
    time: int
    arm: int
    older: tuple[int, int]  # sucessos, observações
    recent: tuple[int, int]
    threshold: float


class Controller:
    """Retorna o índice recomendado ou None sem opções autorizadas.

    Uma chamada representa um passo. O chamador simula a recomendação
    escolhida e só depois pode enviar o desfecho dessa escolha. Sem I/O.
    """

    def __init__(self, arms: int, policy: str = "adaptive"):
        if type(arms) is not int or arms <= 0:
            raise ValueError("Número de braços inválido")
        if policy not in POLICIES + DIAGNOSTICS or policy == "thompson":
            raise ValueError("Política inválida ou requer construtor Thompson")
        self.policy = policy
        self.choices: list[int | None] = []
        self.signals: list[int | None] = []
        self.attempts = [0] * arms
        self.seen = [0] * arms
        self.wins = [0] * arms
        self.start = 0
        self.inspections = 0
        self.changes: list[Change] = []
        self.recovery_until = 0
        self.recovery_steps = 0

    def _forget_before(self, start):
        for i in range(self.start, start):
            arm = self.choices[i]
            if arm is None:
                continue
            self.attempts[arm] -= 1
            if self.signals[i] is not None:
                self.seen[arm] -= 1
                self.wins[arm] -= self.signals[i]
        self.start = start

    def _monitor(self, t, order):
        if t % 8 or t - self.start < 56:
            return
        self.inspections += 1
        recent, hits = [0] * len(order), [0] * len(order)
        for i in range(t - 40, t):
            if self.signals[i] is not None:
                arm = self.choices[i]
                recent[arm] += 1
                hits[arm] += self.signals[i]
        for arm in order:
            n, k = recent[arm], hits[arm]
            m, h = self.seen[arm] - n, self.wins[arm] - k
            if n < 8 or m < 12:
                continue
            # Comparações estritas exatas contra 1/5 e 4/5 * sqrt(1/n + 1/m).
            # O arredondamento de 32/40 - 24/40 dava um falso alarme.
            delta = abs(k*m - h*n)
            if self.policy == "strict":
                crossed = 10*delta > 3*n*m and 25*delta*delta > 49*n*m*(n+m)
                limit = max(0.30, 2.8 * sqrt(0.25 * (1/n + 1/m)))
            else:
                crossed = 5*delta > n*m and 25*delta*delta > 16*n*m*(n+m)
                limit = max(0.20, 1.6 * sqrt(0.25 * (1/n + 1/m)))
            if crossed:
                self.changes.append(Change(t, arm, (h, m), (k, n), limit))
                self._forget_before(t if self.policy in DIAGNOSTICS else t - 40)
                if self.policy == "adaptive":
                    self.recovery_until = t + 32
                return

    def choose(self, arrivals: list[tuple[int, int]], order: tuple[int, ...],
               allowed: tuple[bool, ...]) -> int | None:
        """Aplica um lote atômico e filtra elegibilidade antes de pontuar."""
        validate_request(arrivals, order, allowed, self.signals, self.choices, len(self.wins))
        t = len(self.choices)
        if self.policy == "window" and t > 80:
            self._forget_before(t - 80)
        if self.policy == "periodic" and t % 80 == 0:
            self._forget_before(t)
        for i, value in arrivals:
            self.signals[i] = value
            if i >= self.start:
                arm = self.choices[i]
                self.seen[arm] += 1
                self.wins[arm] += value
        if self.policy in ("adaptive", "cut_only") + DIAGNOSTICS:
            self._monitor(t, order)
        recovery = t < self.recovery_until
        self.recovery_steps += recovery
        scale = log(1 + t - self.start)
        pick, best = None, -inf
        for arm in order:
            if not allowed[arm]:
                continue
            n = self.seen[arm]
            if self.policy == "uniform":
                pick = arm
                break
            if self.policy in ("greedy", "ucb"):
                if not n:
                    pick = arm
                    break
                score = self.wins[arm] / n
                if self.policy == "ucb":
                    score += sqrt(2 * scale / n)
            else:
                attempts = self.attempts[arm]
                if not attempts:
                    pick = arm
                    break
                mean = self.wins[arm] / n if n else 0.5
                score = mean + sqrt((0.5 if recovery else 0.25) * scale / attempts)
            if score > best:
                pick, best = arm, score
        self.choices.append(pick)
        self.signals.append(None)
        if pick is not None:
            self.attempts[pick] += 1
        return pick
