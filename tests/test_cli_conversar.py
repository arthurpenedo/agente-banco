import json

from agente_banco import cli
from agente_banco.cli import main


def _entradas(monkeypatch, linhas):
    it = iter(linhas)

    def fake(_prompt=""):
        try:
            return next(it)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", fake)


def test_conversar_mostra_resposta_e_ferramentas(capsys, monkeypatch):
    def responde(self, texto):
        self.ferramentas.chamadas.append({"ferramenta": "saldo", "argumentos": {"conta": "é"}})
        return f"eco: {texto}"

    monkeypatch.setattr(cli.Agente, "responder", responde)
    monkeypatch.setattr(cli, "ClienteOpenAI", lambda *a, **k: object())
    _entradas(monkeypatch, ["qual meu saldo?", ""])
    assert main(["conversar"]) == 0
    saida = capsys.readouterr().out
    assert "aura> eco: qual meu saldo?" in saida
    assert '[ferramenta] saldo({"conta": "é"})' in saida


def test_conversar_termina_em_eof_sem_erro(capsys, monkeypatch):
    monkeypatch.setattr(cli, "ClienteOpenAI", lambda *a, **k: object())
    _entradas(monkeypatch, [])
    assert main(["conversar"]) == 0
    assert "Linha vazia para sair" in capsys.readouterr().out


def test_relatorio_recusa_html_em_pasta(capsys, tmp_path):
    ok = tmp_path / "a.json"
    ok.write_text(json.dumps({"modelo": "m", "resumo": {}}), encoding="utf-8")
    assert main(["relatorio", str(ok), "--html", str(tmp_path)]) == 2
    assert "pasta" in capsys.readouterr().err


def test_relatorio_recusa_html_dentro_de_arquivo(capsys, tmp_path):
    ok = tmp_path / "a.json"
    ok.write_text("{}", encoding="utf-8")
    assert main(["relatorio", str(ok), "--html", str(ok / "x.html")]) == 2
    assert "passa por um arquivo" in capsys.readouterr().err


def test_relatorio_le_avaliacao_salva_com_bom(capsys, tmp_path):
    """Passa da leitura (BOM do PowerShell 5.1) e só então para na pasta do --html."""
    ok = tmp_path / "a.json"
    ok.write_bytes(b"\xef\xbb\xbf" + json.dumps({"modelo": "m", "resumo": {}}).encode())
    assert main(["relatorio", str(ok), "--html", str(tmp_path)]) == 2
    erro = capsys.readouterr().err
    assert "pasta" in erro and "não consegui ler" not in erro


def _avaliacao(**mudancas):
    resumo = {"taxa_sucesso": 1.0, "cenarios": 1, "violacoes_de_politica": 0, "passos_medios": 2.0,
              "segundos_medios": 0.1, "por_categoria": {"saldo": 1.0}}
    base = {"modelo": "m", "politica_no_codigo": True, "resumo": resumo, "resultados": []}
    return {**base, **mudancas}


def test_relatorio_aponta_o_campo_que_falta_ou_tem_tipo_errado(capsys, tmp_path):
    resumo = _avaliacao()["resumo"]
    casos = [
        (_avaliacao(resultados="x"), "`resultados` deve ser uma lista"),
        (_avaliacao(resumo={**resumo, "taxa_sucesso": "alta"}), "taxa_sucesso"),
        (_avaliacao(resumo={**resumo, "por_categoria": {"saldo": "x"}}), "por_categoria"),
    ]
    for dados, trecho in casos:
        arq = tmp_path / "a.json"
        arq.write_text(json.dumps(dados), encoding="utf-8")
        assert main(["relatorio", str(arq), "--html", str(tmp_path / "r.html")]) == 2
        assert trecho in capsys.readouterr().err
        assert not (tmp_path / "r.html").exists()


def test_relatorio_gera_html_de_avaliacao_valida(capsys, tmp_path):
    arq = tmp_path / "a.json"
    arq.write_text(json.dumps(_avaliacao()), encoding="utf-8")
    destino = tmp_path / "novo" / "r.html"
    assert main(["relatorio", str(arq), "--html", str(destino)]) == 0
    assert destino.is_file() and "Relatório salvo" in capsys.readouterr().out
