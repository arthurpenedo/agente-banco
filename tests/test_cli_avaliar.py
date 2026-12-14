from agente_banco.cli import main


def test_saida_que_e_pasta_devolve_2_antes_de_rodar_o_modelo(capsys, tmp_path):
    assert main(["avaliar", "--saida", str(tmp_path)]) == 2
    assert "pasta" in capsys.readouterr().err


def test_saida_dentro_de_um_arquivo_devolve_2(capsys, tmp_path):
    arquivo = tmp_path / "arquivo.txt"
    arquivo.write_text("x", encoding="utf-8")
    assert main(["avaliar", "--saida", str(arquivo / "r.json")]) == 2
    assert "passa por um arquivo" in capsys.readouterr().err
