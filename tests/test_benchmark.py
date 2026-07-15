from repomedic.benchmark import run_benchmark


def test_builtin_benchmark():
    result = run_benchmark()
    assert result["solved"] == result["total"] == 5
    assert result["unrelated_change_rate"] == 0

