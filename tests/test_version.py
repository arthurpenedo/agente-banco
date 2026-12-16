import pytest

from agente_banco.cli import main


def test_version_mostra_nome_e_versao_e_sai_com_0(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0
    saida = capsys.readouterr().out.strip()
    assert saida.startswith("agente-banco ")
    assert len(saida.split()) == 2
