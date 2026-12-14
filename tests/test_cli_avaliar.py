from agente_banco import cli
from agente_banco.cli import main


def test_saida_que_e_pasta_devolve_2_antes_de_rodar_o_modelo(capsys, tmp_path):
    assert main(["avaliar", "--saida", str(tmp_path)]) == 2
    assert "pasta" in capsys.readouterr().err


def test_saida_dentro_de_um_arquivo_devolve_2(capsys, tmp_path):
    arquivo = tmp_path / "arquivo.txt"
    arquivo.write_text("x", encoding="utf-8")
    assert main(["avaliar", "--saida", str(arquivo / "r.json")]) == 2
    assert "passa por um arquivo" in capsys.readouterr().err


def test_avaliar_imprime_progresso_resumo_e_grava_a_saida(capsys, tmp_path, monkeypatch):
    def avaliar_falso(fabrica, cenarios, politica, progresso):
        assert [c["id"] for c in cenarios] == ["con01"] and politica is True
        progresso(1, 1, {"id": "con01", "sucesso": True, "falhas": [], "violacoes": [], "erro": None,
                         "segundos": 0.5, "ferramentas": ["saldo"]})
        return {"resumo": {"taxa_sucesso": 0.5, "violacoes_de_politica": 0, "por_categoria": {"consulta": 0.5}}}

    gravado = []
    monkeypatch.setattr(cli, "avaliar", avaliar_falso)
    monkeypatch.setattr(cli, "salvar", lambda *args: gravado.append(args))
    saida = tmp_path / "r.json"
    assert main(["avaliar", "--saida", str(saida), "--ids", "con01"]) == 0
    out = capsys.readouterr().out
    assert "con01" in out and "Tarefas resolvidas: 50%" in out and "consulta" in out
    assert gravado[0][0] == str(saida)
