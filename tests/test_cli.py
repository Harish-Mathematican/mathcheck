from mathcheck.cli import main


def test_cli_equal(capsys):
    assert main(["180 minutes", "3 hours"]) == 0
    assert "equal" in capsys.readouterr().out


def test_cli_not_equal_json(capsys):
    assert main(["1 kg", "1 g", "--json"]) == 1
    assert '"equal": false' in capsys.readouterr().out


def test_cli_demo(capsys):
    assert main(["--demo"]) == 0
    assert "Math-Verify" in capsys.readouterr().out
