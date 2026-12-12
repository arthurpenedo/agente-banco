import json

from agente_banco.banco import Banco
from agente_banco.ferramentas import Ferramentas
from agente_banco.llm import _chamada_escrita_como_texto


def _f():
    return Ferramentas(Banco.inicial(), "c1", True)


def test_bloquear_cartao_com_motivo_fora_do_enum_devolve_erro():
    r = json.loads(_f().executar("bloquear_cartao", {"final_cartao": "8820", "motivo": "tédio"}))
    assert "motivo inválido" in r["erro"]


def test_bloquear_cartao_duas_vezes_avisa_na_segunda():
    f = _f()
    primeiro = json.loads(f.executar("bloquear_cartao", {"final_cartao": "8820", "motivo": "perda"}))
    segundo = json.loads(f.executar("bloquear_cartao", {"final_cartao": "8820", "motivo": "perda"}))
    assert primeiro["status"] == "bloqueado"
    assert segundo == {"ok": True, "aviso": "o cartão já estava bloqueado"}


def test_listagens_trazem_os_campos_esperados():
    f = _f()
    assert {"final", "tipo", "status"} <= set(json.loads(f.executar("listar_cartoes", {}))["cartoes"][0])
    assert {"id", "vencimento", "status"} <= set(json.loads(f.executar("listar_boletos", {}))["boletos"][0])


def test_chamada_em_texto_ignora_json_quebrado_e_pega_o_valido():
    texto = '{"name": "listar_cartoes", "arguments": {quebrado} depois {"name": "listar_cartoes", "arguments": {}}'
    chamadas = _chamada_escrita_como_texto(texto, {"listar_cartoes"})
    assert [c.nome for c in chamadas] == ["listar_cartoes"]
