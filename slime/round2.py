"""Demonstração, diagnóstico por semente e reprodução da segunda rodada."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from importlib import import_module
import json
from multiprocessing import get_context
from pathlib import Path

from . import filtering, portfolio, sequential
from .router import Task, route

REPORTS = ("sequential", "periods", "filtering", "portfolio", "ranking",
           "identifiability", "audit_rule")


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("chave JSON duplicada")
    return dict(pairs)


def compare(name):
    if name not in REPORTS:
        raise ValueError(name)
    path = Path(__file__).resolve().parents[1] / "reports" / (name + ".json")
    saved = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    actual = import_module(f"slime.{name}").benchmark()
    if json.dumps(saved, sort_keys=True, allow_nan=False) != json.dumps(
            actual, sort_keys=True, allow_nan=False):
        raise ValueError(f"resultado divergente em {path.name}")
    return name


def replay(jobs):
    if jobs == 1:
        for name in REPORTS:
            print("OK", compare(name), flush=True)
    else:
        with ProcessPoolExecutor(max_workers=jobs, mp_context=get_context("spawn")) as pool:
            for name in pool.map(compare, REPORTS):
                print("OK", name, flush=True)


def demo(scenario, seed, trace=False):
    frames = sequential.world(seed, scenario)
    print(f"Ambiente {scenario} · semente {seed} · perda menor é melhor")
    print(f"{'Política':<14} {'Perda bruta':>12} {'Custo':>9} {'Perda total':>12} {'Disparos':>10}")
    for method in sequential.POLICIES:
        steps = [] if trace and method == "adaptive" else None
        r = sequential.simulate(frames, method, seed, trace=steps)
        print(f"{method:<14} {r.regret:12.3f} {r.loss()-r.regret:9.3f} {r.loss():12.3f}"
              f" {r.changes:10}")
        if steps is not None:
            print("Mudanças de memória da política adaptativa")
            for row in steps:
                if row["memory_start"] == row["t"] - 40 and row["memory_start"] > 0:
                    print(f"  passo {row['t']:3} · retém a partir de {row['memory_start']}")


def finite(seed, price, routed=False):
    problem = portfolio.instance(seed, "decoy")
    print(f"Paridade com distração · preço {price} · utilidade maior é melhor")
    print("Roteador com expansão adiada" if routed else "Implementação do ensaio original")
    print(f"{'Regra':<14} {'Método':<10} {'Trabalho':>9} {'Utilidade líquida':>18}")
    for method in (*portfolio.POLICIES, "exact_filter"):
        if routed:
            result = route(Task.SINGLE, goal_defined=True, evidence_valid=True,
                           model=problem, policy=method, price=price).outcome
        else:
            fn = filtering.run if method == "exact_filter" else portfolio.run
            result = fn(problem, price, method)
        work = result.selector_units + result.search_units
        print(f"{method:<14} {result.requested:<10} {work:>9} {float(result.net):18.4f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    example = commands.add_parser("demo", help="comparar uma trajetória")
    example.add_argument("--scenario", choices=sequential.SCENARIOS, default="pulse")
    example.add_argument("--seed", type=int, default=74014)
    example.add_argument("--trace", action="store_true")
    plan = commands.add_parser("finite", help="examinar o efeito de um sensor inútil")
    plan.add_argument("--price", type=Fraction, default=Fraction(1, 100))
    plan.add_argument("--seed", type=int, default=63000)
    plan.add_argument("--routed", action="store_true", help="usar o roteador com expansão adiada")
    check = commands.add_parser("verify", help="recalcular os relatórios sem sobrescrevê-los")
    check.add_argument("--jobs", choices=range(1, 5), type=int, default=2)
    args = parser.parse_args()
    if getattr(args, "seed", 0) < 0:
        parser.error("semente negativa")
    if args.action == "verify":
        replay(args.jobs)
    elif args.action == "finite":
        if args.price < 0:
            parser.error("preço negativo")
        finite(args.seed, args.price, args.routed)
    else:
        demo(args.scenario, args.seed, args.trace)


if __name__ == "__main__":
    main()
