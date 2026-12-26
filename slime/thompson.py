"""Thompson sampling Bernoulli com autorização e observações atrasadas."""

from random import Random

from .feedback import validate_request


class Thompson:
    """Mantém uma Beta(1 + sucessos, 1 + falhas) por braço.

    Só desfechos recebidos atualizam a distribuição. Com censura seletiva
    ela descreve os sinais visíveis e pode não refletir a recompensa real.
    """

    def __init__(self, arms: int, seed: int):
        if type(arms) is not int or arms <= 0 or type(seed) is not int:
            raise ValueError("São necessários braços em número positivo e semente inteira")
        self.alpha = [1] * arms
        self.beta = [1] * arms
        self.choices: list[int | None] = []
        self.signals: list[int | None] = []
        self._rng = Random(seed)

    def choose(self, arrivals: list[tuple[int, int]], order: tuple[int, ...],
               allowed: tuple[bool, ...]) -> int | None:
        """Processa um lote atômico e avança um passo mesmo quando ninguém é elegível."""
        arms = len(self.alpha)
        validate_request(arrivals, order, allowed, self.signals, self.choices, arms)

        for t, value in arrivals:
            arm = self.choices[t]
            self.signals[t] = value
            if value:
                self.alpha[arm] += 1
            else:
                self.beta[arm] += 1

        pick, best = None, -1.0
        for arm in order:
            if allowed[arm]:
                sample = self._rng.betavariate(self.alpha[arm], self.beta[arm])
                if sample > best:
                    pick, best = arm, sample
        self.choices.append(pick)
        self.signals.append(None)
        return pick
