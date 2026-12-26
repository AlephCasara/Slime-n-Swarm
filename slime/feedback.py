"""Validação anterior a qualquer atualização de memória."""


def validate_step(arrivals, order, signals, arms):
    """Rejeita todo o passo antes de expirar a janela ou registrar sinais."""
    if (type(order) is not tuple or len(order) != arms
            or any(type(i) is not int for i in order)
            or sorted(order) != list(range(arms))):
        raise ValueError("Ordem de desempate inválida")
    if type(arrivals) not in (tuple, list):
        raise ValueError("Entregas devem formar um lote")
    batch = set()
    for pair in arrivals:
        if type(pair) is not tuple or len(pair) != 2:
            raise ValueError("Entrega inválida")
        origin, value = pair
        if (type(origin) is not int or not 0 <= origin < len(signals)
                or signals[origin] is not None or origin in batch):
            raise ValueError("Sinal antecipado ou duplicado")
        if type(value) is not int or value not in (0, 1):
            raise ValueError("O sinal precisa ser binário")
        batch.add(origin)


def validate_request(arrivals, order, allowed, signals, choices, arms):
    validate_step(arrivals, order, signals, arms)
    if (type(allowed) is not tuple or len(allowed) != arms
            or any(type(flag) is not bool for flag in allowed)):
        raise ValueError("Permissões inválidas")
    if any(choices[t] is None for t, _ in arrivals):
        raise ValueError("Desfecho atribuído a um passo sem escolha")
