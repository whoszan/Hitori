import sys

import pytest

from hitori import BLACK, WHITE, HitoriSolver, main, parse_grid


def test_parse_grid_accepts_rectangular_field_and_blank_lines():
    assert parse_grid("\n1 2\n\n3 4\n") == [[1, 2], [3, 4]]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "поле пустое"),
        ("1 2\n3", "прямоугольным"),
        ("1 x", "не целое число"),
        ("1 0", "положительными"),
    ],
)
def test_parse_grid_rejects_invalid_input(text, message):
    with pytest.raises(ValueError, match=message):
        parse_grid(text)


def test_solver_finds_all_solutions_for_duplicate_pair():
    solver = HitoriSolver([[1, 1]], max_components=1, limit=None)

    solutions = solver.solve()

    assert {tuple(solution) for solution in solutions} == {
        (WHITE, BLACK),
        (BLACK, WHITE),
    }


@pytest.mark.parametrize(
    ("limit", "expected_count", "stopped"),
    [
        (1, 1, True),
        (10, 2, False),
    ],
)
def test_solver_respects_solution_limit(limit, expected_count, stopped):
    solver = HitoriSolver([[1, 1]], max_components=1, limit=limit)

    solutions = solver.solve()

    assert len(solutions) == expected_count
    assert solver.stopped_by_limit is stopped


def test_solver_reports_no_solution_when_whites_must_be_connected():
    grid = [[1, 1], [1, 1]]

    solver = HitoriSolver(grid, max_components=1, limit=None)

    assert solver.solve() == []


def test_solver_accepts_two_components_when_allowed():
    grid = [[1, 1], [1, 1]]
    solver = HitoriSolver(grid, max_components=2, limit=None)

    solutions = solver.solve()

    assert len(solutions) == 2


def run_cli(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["hitori.py", *map(str, args)])
    code = main()
    return code, capsys.readouterr()


def test_cli_all_prints_both_solutions(tmp_path, monkeypatch, capsys):
    puzzle = tmp_path / "puzzle.txt"
    puzzle.write_text("1 1\n", encoding="utf-8")

    code, output = run_cli(monkeypatch, capsys, puzzle, "--all")

    assert code == 0
    assert "Всего решений: 2." in output.out
    assert output.out.count("Решение ") == 2
    assert "1 X" in output.out
    assert "X 1" in output.out


def test_cli_limit_prints_only_one_solution(tmp_path, monkeypatch, capsys):
    puzzle = tmp_path / "puzzle.txt"
    puzzle.write_text("1 1\n", encoding="utf-8")

    code, output = run_cli(monkeypatch, capsys, puzzle, "-n", "1")

    assert code == 0
    assert "достигнут лимит 1" in output.out
    assert output.out.count("Решение ") == 1


def test_cli_components_option(tmp_path, monkeypatch, capsys):
    puzzle = tmp_path / "puzzle.txt"
    puzzle.write_text("1 1\n1 1\n", encoding="utf-8")

    code, output = run_cli(
        monkeypatch, capsys, puzzle, "--all", "--components", "2"
    )

    assert code == 0
    assert "Всего решений: 2." in output.out


def test_cli_reports_no_solutions(tmp_path, monkeypatch, capsys):
    puzzle = tmp_path / "puzzle.txt"
    puzzle.write_text("1 1\n1 1\n", encoding="utf-8")

    code, output = run_cli(monkeypatch, capsys, puzzle, "--all")

    assert code == 0
    assert "Решений не найдено." in output.out


def test_cli_returns_error_for_invalid_field(tmp_path, monkeypatch, capsys):
    puzzle = tmp_path / "puzzle.txt"
    puzzle.write_text("1 2\n3\n", encoding="utf-8")

    code, output = run_cli(monkeypatch, capsys, puzzle)

    assert code == 2
    assert "Ошибка входных данных:" in output.err