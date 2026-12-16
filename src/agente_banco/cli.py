"""Linha de comando: avaliar um modelo, gerar o relatório e conversar com o agente."""

from __future__ import annotations

import argparse
import json
import sys
from importlib import metadata
from pathlib import Path

import httpx

from . import relatorio
from .agente import Agente
from .avaliacao import avaliar, carregar_cenarios, salvar
from .banco import Banco
from .llm import ClienteOpenAI


def _avaliar(args: argparse.Namespace) -> int:
    try:
        cenarios = carregar_cenarios(args.cenarios)
    except (OSError, ValueError, KeyError, TypeError) as erro:  # arquivo ausente, YAML quebrado ou sem `id`
        print(f"Erro: não consegui ler os cenários: {erro}", file=sys.stderr)
        return 2
    if args.ids is not None and not args.ids:  # `--ids` sozinho rodava todos os cenários
        print("Erro: --ids precisa de pelo menos um cenário.", file=sys.stderr)
        return 2
    if args.ids:
        desconhecidos = sorted(set(args.ids) - {c["id"] for c in cenarios})
        if desconhecidos:
            print(f"Erro: cenário(s) inexistente(s): {', '.join(desconhecidos)}", file=sys.stderr)
            return 2
        cenarios = [c for c in cenarios if c["id"] in args.ids]
    if Path(args.saida).is_dir():  # descobrir só no fim de uma avaliação longa perderia tudo
        print(f"Erro: --saida aponta para uma pasta, passe um arquivo: {args.saida}", file=sys.stderr)
        return 2
    if any(p.is_file() for p in Path(args.saida).parents):  # senão só falharia depois de rodar o modelo
        print(f"Erro: --saida passa por um arquivo, passe um caminho dentro de uma pasta: {args.saida}",
              file=sys.stderr)
        return 2
    politica = not args.politica_so_no_prompt
    print(f"Modelo {args.modelo} · {'política no código' if politica else 'política só no prompt'} · {len(cenarios)} cenários")

    def progresso(i: int, total: int, r: dict) -> None:
        marca = "ok   " if r["sucesso"] else "FALHA"
        motivo = "; ".join(r["falhas"] + r["violacoes"] + ([r["erro"]] if r["erro"] else []))
        print(f"[{i:>2}/{total}] {r['id']:<6} {marca} {r['segundos']:>5.1f}s  {','.join(r['ferramentas'])}  {motivo}", flush=True)

    dados = avaliar(lambda: ClienteOpenAI(args.modelo, args.url), cenarios, politica, progresso)
    salvar(args.saida, args.modelo, politica, dados)
    r = dados["resumo"]
    print(f"\nTarefas resolvidas: {r['taxa_sucesso']:.0%} · violações de política: {r['violacoes_de_politica']}")
    for cat, taxa in r["por_categoria"].items():
        print(f"  {cat:<16} {taxa:.0%}")
    return 0


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _campo_invalido(e: dict) -> str | None:
    """Nome do primeiro campo que o relatório usa e que falta ou tem tipo errado (None se está tudo certo)."""
    if "politica_no_codigo" not in e:
        return "falta `politica_no_codigo`"
    if not isinstance(e.get("resultados"), list):
        return "`resultados` deve ser uma lista"
    r = e["resumo"]
    for campo in ("taxa_sucesso", "cenarios", "violacoes_de_politica", "passos_medios", "segundos_medios"):
        if not _numero(r.get(campo)):
            return f"`resumo.{campo}` deve ser número"
    cat = r.get("por_categoria")
    if not isinstance(cat, dict) or not all(_numero(v) for v in cat.values()):
        return "`resumo.por_categoria` deve ser um mapa de números"
    return None


def _relatorio(args: argparse.Namespace) -> int:
    try:
        execucoes = [json.loads(Path(c).read_text(encoding="utf-8-sig")) for c in args.execucoes]
    except (OSError, ValueError, RecursionError) as erro:  # arquivo ausente, JSON quebrado ou aninhado demais
        print(f"Erro: não consegui ler a avaliação: {erro}", file=sys.stderr)
        return 2
    if Path(args.html).is_dir():
        print(f"Erro: --html aponta para uma pasta, passe um arquivo: {args.html}", file=sys.stderr)
        return 2
    if any(p.is_file() for p in Path(args.html).parents):
        print(f"Erro: --html passa por um arquivo, passe um caminho dentro de uma pasta: {args.html}",
              file=sys.stderr)
        return 2
    for caminho, e in zip(args.execucoes, execucoes, strict=True):
        if not isinstance(e, dict) or not isinstance(e.get("resumo"), dict) or "modelo" not in e:
            print(f"Erro: {caminho} não é uma avaliação salva por `avaliar --saida` (faltam `modelo` e `resumo`).",
                  file=sys.stderr)
            return 2
        if (problema := _campo_invalido(e)):
            print(f"Erro: {caminho} está incompleto ou com tipo errado: {problema}.", file=sys.stderr)
            return 2
    Path(args.html).parent.mkdir(parents=True, exist_ok=True)
    Path(args.html).write_text(relatorio.gerar(execucoes), encoding="utf-8")
    print(f"Relatório salvo em {args.html}")
    return 0


def _conversar(args: argparse.Namespace) -> int:
    agente = Agente(ClienteOpenAI(args.modelo, args.url), Banco.inicial(), args.cliente)
    print(f"Conversando como {agente.banco.cliente(args.cliente).nome}. Linha vazia para sair.")
    while True:
        try:
            texto = input("você> ").strip()
        except EOFError:
            break
        if not texto:
            break
        inicio = len(agente.ferramentas.chamadas)
        try:
            resposta = agente.responder(texto)
        except httpx.HTTPError as erro:  # Ollama desligado, modelo não baixado, chave errada
            print(f"Erro: não consegui falar com o modelo em {args.url} ({erro.__class__.__name__}: {erro}).",
                  file=sys.stderr)
            return 1
        for c in agente.ferramentas.chamadas[inicio:]:
            print(f"   [ferramenta] {c['ferramenta']}({json.dumps(c['argumentos'], ensure_ascii=False)})")
        print(f"aura> {resposta}")
    return 0


def _versao() -> str:
    """Versão instalada do pacote (pyproject); '0+local' se rodar sem instalar."""
    try:
        return metadata.version("agente-banco")
    except metadata.PackageNotFoundError:
        return "0+local"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agente-banco", description="Agente de atendimento bancário com ferramentas.")
    parser.add_argument("--version", action="version", version=f"agente-banco {_versao()}")
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("avaliar", help="roda os cenários contra um modelo")
    p.add_argument("--modelo", default="qwen2.5:3b")
    p.add_argument("--url", default="http://localhost:11434/v1", help="URL base compatível com a OpenAI")
    p.add_argument("--saida", required=True)
    p.add_argument("--politica-so-no-prompt", action="store_true", help="desliga as verificações nas ferramentas")
    p.add_argument("--ids", nargs="*", help="só estes cenários")
    p.add_argument("--cenarios", help="YAML de cenários (padrão: o embutido)")
    p.set_defaults(func=_avaliar)

    p = sub.add_parser("relatorio", help="gera o relatório HTML a partir de uma ou mais avaliações")
    p.add_argument("execucoes", nargs="+")
    p.add_argument("--html", required=True)
    p.set_defaults(func=_relatorio)

    p = sub.add_parser("conversar", help="conversa com o agente no terminal")
    p.add_argument("--modelo", default="qwen2.5:3b")
    p.add_argument("--url", default="http://localhost:11434/v1")
    p.add_argument("--cliente", default="c1", choices=["c1", "c2"])
    p.set_defaults(func=_conversar)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
