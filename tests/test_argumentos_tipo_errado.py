import json

from agente_banco.banco import Banco
from agente_banco.ferramentas import Ferramentas


def ferramentas() -> Ferramentas:
    return Ferramentas(Banco.inicial(), "c1")


def test_protocolo_guarda_texto_mesmo_com_tipo_errado():
    f = ferramentas()
    r = json.loads(f.executar("abrir_protocolo", {"assunto": 5, "detalhes": None}))
    assert r["ok"]
    protocolo = f.banco.protocolos[-1]
    assert protocolo.assunto == "5" and protocolo.detalhes == ""


def test_transferencia_guarda_motivo_como_texto():
    f = ferramentas()
    f.executar("transferir_para_humano", {"motivo": {"a": 1}})
    assert isinstance(f.banco.transferencias_humano[-1]["motivo"], str)


def test_argumentos_que_nao_sao_objeto_viram_erro_json():
    f = ferramentas()
    for args in ([1], 5, "[1]"):
        assert "argumentos inválidos" in json.loads(f.executar("consultar_saldo", args))["erro"]
