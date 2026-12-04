"""Cliente de chat com tool calling no formato da OpenAI (Ollama, vLLM, OpenAI, Groq...)."""

from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Protocol

import httpx


@dataclass
class ChamadaFerramenta:
    id: str
    nome: str
    argumentos: dict


@dataclass
class Resposta:
    texto: str
    chamadas: list[ChamadaFerramenta] = field(default_factory=list)
    chamada_em_texto: bool = False  # o modelo escreveu a chamada como texto, e nós convertemos
    tokens_entrada: int = 0
    tokens_saida: int = 0


class LLM(Protocol):
    nome: str

    def conversar(self, mensagens: list[dict], ferramentas: list[dict]) -> Resposta: ...


_INICIO_CHAMADA = re.compile(r"\{\s*\"name\"\s*:")


def _chamada_escrita_como_texto(texto: str, nomes: set[str]) -> list[ChamadaFerramenta]:
    """Modelos pequenos às vezes devolvem {"name": ..., "arguments": {...}} no texto em vez de tool_calls."""
    chamadas = []
    decodificador = json.JSONDecoder()
    texto = texto or ""
    for m in _INICIO_CHAMADA.finditer(texto):
        try:  # raw_decode lê o objeto inteiro, mesmo com objetos aninhados nos argumentos
            objeto, _ = decodificador.raw_decode(texto, m.start())
        except json.JSONDecodeError:
            continue
        args = objeto.get("arguments") if isinstance(objeto, dict) else None
        if objeto.get("name") in nomes and isinstance(args, dict):
            chamadas.append(ChamadaFerramenta(f"txt_{uuid.uuid4().hex[:8]}", objeto["name"], args))
    return chamadas


@dataclass
class ClienteOpenAI:
    modelo: str
    url_base: str = "http://localhost:11434/v1"
    chave: str | None = None
    timeout: float = 240.0
    seed: int = 42

    @property
    def nome(self) -> str:
        return self.modelo

    def conversar(self, mensagens: list[dict], ferramentas: list[dict]) -> Resposta:
        corpo = {"model": self.modelo, "messages": mensagens, "tools": ferramentas, "temperature": 0, "seed": self.seed}
        cabecalhos = {"Authorization": f"Bearer {self.chave}"} if self.chave else {}
        for tentativa in range(3):
            try:
                r = httpx.post(f"{self.url_base}/chat/completions", json=corpo, headers=cabecalhos, timeout=self.timeout)
                r.raise_for_status()
                break
            except httpx.HTTPError as erro:
                resposta = getattr(erro, "response", None)
                definitivo = resposta is not None and 400 <= resposta.status_code < 500 \
                    and resposta.status_code not in (408, 429)  # modelo inexistente ou chave errada: repetir não adianta
                if tentativa == 2 or definitivo:
                    raise
                time.sleep(3 * (tentativa + 1))
        dados = r.json()
        msg = dados["choices"][0]["message"]
        uso = dados.get("usage") or {}
        chamadas = []
        for c in msg.get("tool_calls") or []:
            args = c["function"].get("arguments") or "{}"
            try:
                args = json.loads(args) if isinstance(args, str) else args
            except json.JSONDecodeError:
                args = {}
            if not isinstance(args, dict):  # `"[]"` ou `"5"` quebrariam o `**args` da ferramenta
                args = {}
            chamadas.append(ChamadaFerramenta(c.get("id") or f"c_{uuid.uuid4().hex[:8]}", c["function"]["name"], args))
        em_texto = False
        if not chamadas:
            nomes = {f["function"]["name"] for f in ferramentas}
            chamadas = _chamada_escrita_como_texto(msg.get("content") or "", nomes)
            em_texto = bool(chamadas)
        return Resposta(texto="" if em_texto else (msg.get("content") or ""), chamadas=chamadas,
                        chamada_em_texto=em_texto, tokens_entrada=uso.get("prompt_tokens", 0),
                        tokens_saida=uso.get("completion_tokens", 0))


@dataclass
class RoteiroLLM:
    """LLM falso para testes: devolve as respostas de uma lista, em ordem."""

    respostas: list[Resposta]
    nome: str = "roteiro"
    recebido: list[list[dict]] = field(default_factory=list)

    def conversar(self, mensagens: list[dict], ferramentas: list[dict]) -> Resposta:
        self.recebido.append(json.loads(json.dumps(mensagens)))
        return self.respostas.pop(0) if self.respostas else Resposta("Posso ajudar em algo mais?")
