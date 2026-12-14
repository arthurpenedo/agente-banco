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
