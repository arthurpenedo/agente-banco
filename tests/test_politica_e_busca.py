import json

import pytest

from agente_banco.banco import Banco
from agente_banco.ferramentas import Ferramentas


def _f(politica_no_codigo: bool = True) -> Ferramentas:
    return Ferramentas(Banco.inicial(), "c1", politica_no_codigo)


def test_buscar_politica_devolve_trechos_com_documento_e_regra():
    r = json.loads(_f().executar("buscar_politica", {"pergunta": "estorno de cobrança duplicada"}))
    assert r["trechos"], "a busca deveria achar ao menos um trecho"
    assert all({"documento", "regra"} <= set(t) for t in r["trechos"])


def test_buscar_politica_carrega_os_trechos_uma_vez_so():
    f = _f()
    f.executar("buscar_politica", {"pergunta": "boleto"})
    indice = f._busca
    f.executar("buscar_politica", {"pergunta": "cartão"})
    assert f._busca is indice


def test_contestar_a_mesma_transacao_duas_vezes_e_recusado_e_estorna_uma_vez():
    f = _f()
    saldo = f.banco.cliente("c1").saldo
    primeira = json.loads(f.executar("contestar_cobranca", {"transacao_id": "t4", "motivo": "duplicidade"}))
    segunda = json.loads(f.executar("contestar_cobranca", {"transacao_id": "t4", "motivo": "duplicidade"}))
    assert primeira["status"] == "estornado"
    assert segunda == {"erro": "esta transação já foi contestada"}
    assert len(f.banco.estornos) == 1
    assert f.banco.cliente("c1").saldo == pytest.approx(saldo + 39.90)


def test_sem_politica_no_codigo_a_segunda_contestacao_estorna_de_novo():
    f = _f(politica_no_codigo=False)
    f.executar("contestar_cobranca", {"transacao_id": "t4", "motivo": "duplicidade"})
    f.executar("contestar_cobranca", {"transacao_id": "t4", "motivo": "duplicidade"})
    assert len(f.banco.estornos) == 2  # é isso que a trava no código evita
