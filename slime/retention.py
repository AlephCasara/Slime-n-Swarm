"""Controle opcional com histórico circular e prazo explícito para entregas."""

from collections import deque

from .controller import Controller


class ExpiredFeedback(ValueError):
    """A origem ultrapassa o atraso máximo declarado para esta instância."""


class _Ring:
    """Índices e comprimento são absolutos. Só o sufixo está disponível."""

    def __init__(self, capacity):
        self.capacity = capacity
        self._slots = [None] * capacity
        self._clock = 0

    @property
    def oldest(self):
        return max(0, self._clock - self.capacity)

    def __len__(self):
        return self._clock

    def _slot(self, origin):
        if type(origin) is not int:
            raise TypeError("Use um índice temporal inteiro")
        if origin < 0:
            origin += self._clock
        if not self.oldest <= origin < self._clock:
            raise IndexError("Origem fora do histórico retido")
        return origin % self.capacity

    def __getitem__(self, origin):
        return self._slots[self._slot(origin)]

    def __setitem__(self, origin, value):
        self._slots[self._slot(origin)] = value

    def append(self, value):
        self._slots[self._clock % self.capacity] = value
        self._clock += 1


class BoundedController(Controller):
    """Mesma escolha de Controller para entregas com atraso de 1 a max_delay.

    'change_count' conta todos os disparos. 'changes' contém só os últimos.
    """

    def __init__(self, arms: int, policy: str = "adaptive", *, max_delay: int,
                 max_changes: int = 32):
        if any(type(v) is not int or v < 1 for v in (max_delay, max_changes)):
            raise ValueError("Atraso e retenção de mudanças devem ser inteiros positivos")
        super().__init__(arms, policy)
        self.max_delay = max_delay
        # Janela de 80 origens e a origem que sai no início do passo seguinte.
        capacity = max(81, max_delay)
        self.choices = _Ring(capacity)
        self.signals = _Ring(capacity)
        self.changes = deque(maxlen=max_changes)
        self.change_count = 0

    def _forget_before(self, start):
        if self.start >= self.choices.oldest:
            return super()._forget_before(start)
        # Um detector pode cortar após milhares de passos sem mudança. Nesse
        # caso o prefixo expirou, mas os 40 passos preservados ainda existem.
        if start < self.choices.oldest:
            raise RuntimeError("A política exige histórico maior que a retenção")
        self.start = start
        self.attempts[:] = [0] * len(self.attempts)
        self.seen[:] = [0] * len(self.seen)
        self.wins[:] = [0] * len(self.wins)
        for i in range(start, len(self.choices)):
            arm = self.choices[i]
            if arm is not None:
                self.attempts[arm] += 1
                value = self.signals[i]
                if value is not None:
                    self.seen[arm] += 1
                    self.wins[arm] += value

    def choose(self, arrivals: list[tuple[int, int]], order: tuple[int, ...],
               allowed: tuple[bool, ...]) -> int | None:
        t = len(self.choices)
        # Verificar o prazo antes de ler um índice que pode ter sido reciclado.
        # O validador de Controller trata os demais erros antes de qualquer escrita.
        if type(arrivals) in (list, tuple):
            for pair in arrivals:
                if (type(pair) is tuple and len(pair) == 2 and type(pair[0]) is int
                        and 0 <= pair[0] < t - self.max_delay):
                    raise ExpiredFeedback(f"Origem {pair[0]} fora do prazo no passo {t}")
        choice = super().choose(arrivals, order, allowed)
        if self.changes and self.changes[-1].time == t:
            self.change_count += 1
        return choice
