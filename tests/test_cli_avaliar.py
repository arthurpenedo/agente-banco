from agente_banco.cli import main


def test_saida_que_e_pasta_devolve_2_antes_de_rodar_o_modelo(capsys, tmp_path):
    assert main(["avaliar", "--saida", str(tmp_path)]) == 2
    assert "pasta" in capsys.readouterr().err
