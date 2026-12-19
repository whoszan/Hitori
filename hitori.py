#!/usr/bin/env python3

import argparse
import sys
from collections import defaultdict
from pathlib import Path


UNKNOWN = -1
WHITE = 0
BLACK = 1


def parse_grid(text):
    """Разбирает поле и проверяет формат входных данных."""
    rows_with_numbers = []

    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue

        row = []
        for token in line.split():
            try:
                value = int(token)
            except ValueError:
                raise ValueError(
                    f"строка {line_number}: {token!r} — не целое число"
                ) from None

            if value <= 0:
                raise ValueError(
                    f"строка {line_number}: числа должны быть положительными"
                )

            row.append(value)

        rows_with_numbers.append((line_number, row))

    if not rows_with_numbers:
        raise ValueError("поле пустое")

    expected_width = len(rows_with_numbers[0][1])
    for line_number, row in rows_with_numbers:
        if len(row) != expected_width:
            raise ValueError(
                f"строка {line_number}: найдено {len(row)} чисел, "
                f"ожидалось {expected_width}; поле должно быть прямоугольным"
            )

    return [row for _, row in rows_with_numbers]


def positive_int(text):
    """Тип аргумента командной строки: положительное целое число."""
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("ожидалось целое число") from None

    if value <= 0:
        raise argparse.ArgumentTypeError("число должно быть положительным")

    return value


class HitoriSolver:
    def __init__(self, grid, max_components=1, limit=1):
        self.grid = grid
        self.height = len(grid)
        self.width = len(grid[0])
        self.size = self.height * self.width

        self.max_components = max_components
        self.limit = limit

        self.solutions = []
        self.stopped_by_limit = False

        # Список ортогональных соседей каждой клетки.
        self.neighbors = [[] for _ in range(self.size)]
        directions = ((1, 0), (-1, 0), (0, 1), (0, -1))

        for r in range(self.height):
            for c in range(self.width):
                cell = r * self.width + c

                for dr, dc in directions:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < self.height and 0 <= nc < self.width:
                        self.neighbors[cell].append(nr * self.width + nc)

        # Группы одинаковых чисел в каждой строке и каждом столбце.
        # В каждой такой группе может быть не более одной белой клетки.
        self.groups = []

        def add_duplicate_groups(indexed_values):
            by_value = defaultdict(list)
            for cell, value in indexed_values:
                by_value[value].append(cell)

            for cells in by_value.values():
                if len(cells) > 1:
                    self.groups.append(tuple(cells))

        for r in range(self.height):
            add_duplicate_groups(
                (r * self.width + c, grid[r][c])
                for c in range(self.width)
            )

        for c in range(self.width):
            add_duplicate_groups(
                (r * self.width + c, grid[r][c])
                for r in range(self.height)
            )

        # Для выбора следующей клетки при поиске.
        self.groups_by_cell = [[] for _ in range(self.size)]
        for group_id, group in enumerate(self.groups):
            for cell in group:
                self.groups_by_cell[cell].append(group_id)

    def possible_white_components(self, state):
        """
        Считает компоненты, содержащие уже назначенные белые клетки,
        в графе клеток, которые ещё могут стать белыми.
        """
        seen = [False] * self.size
        component_count = 0

        for start in range(self.size):
            if state[start] != WHITE or seen[start]:
                continue

            component_count += 1
            seen[start] = True
            stack = [start]

            while stack:
                cell = stack.pop()

                for neighbor in self.neighbors[cell]:
                    if not seen[neighbor] and state[neighbor] != BLACK:
                        seen[neighbor] = True
                        stack.append(neighbor)

        return component_count

    def propagate(self, state):
        """Применяет очевидные следствия правил до стабилизации."""
        while True:
            changed = False

            # Если в группе есть белая клетка, остальные должны быть чёрными.
            for group in self.groups:
                white_cells = [
                    cell for cell in group if state[cell] == WHITE
                ]

                if len(white_cells) > 1:
                    return False

                if white_cells:
                    for cell in group:
                        if state[cell] == UNKNOWN:
                            state[cell] = BLACK
                            changed = True

            # Чёрные клетки не могут соседствовать ортогонально.
            # Поэтому их неизвестные соседи становятся белыми.
            for cell, value in enumerate(state):
                if value != BLACK:
                    continue

                for neighbor in self.neighbors[cell]:
                    if state[neighbor] == BLACK:
                        return False

                    if state[neighbor] == UNKNOWN:
                        state[neighbor] = WHITE
                        changed = True

            # Уже известные белые клетки не должны оказаться
            # в слишком большом числе несоединяемых областей.
            if self.possible_white_components(state) > self.max_components:
                return False

            if not changed:
                return True

    def choose_cell(self, state):
        """Выбирает неизвестную клетку, наиболее связанную с ограничениями."""
        best_cell = None
        best_score = -1

        for cell, value in enumerate(state):
            if value != UNKNOWN:
                continue

            score = sum(
                state[neighbor] == UNKNOWN
                for neighbor in self.neighbors[cell]
            )

            for group_id in self.groups_by_cell[cell]:
                group = self.groups[group_id]
                unknown_count = sum(state[item] == UNKNOWN for item in group)
                score += 3 * max(0, unknown_count - 1)

            if score > best_score:
                best_cell = cell
                best_score = score

        return best_cell

    def search(self, state):
        if self.stopped_by_limit:
            return

        if not self.propagate(state):
            return

        cell = self.choose_cell(state)

        if cell is None:
            # Пустое множество белых клеток не считается решением.
            if (
                WHITE in state
                and self.possible_white_components(state)
                <= self.max_components
            ):
                self.solutions.append(state.copy())

                if (
                    self.limit is not None
                    and len(self.solutions) >= self.limit
                ):
                    self.stopped_by_limit = True

            return

        # Пробуем оба варианта для выбранной клетки.
        for value in (WHITE, BLACK):
            child_state = state.copy()
            child_state[cell] = value
            self.search(child_state)

            if self.stopped_by_limit:
                return

    def solve(self):
        self.search([UNKNOWN] * self.size)
        return self.solutions


def main():
    parser = argparse.ArgumentParser(
        description="Поиск решений головоломки Hitori"
    )
    parser.add_argument(
        "input",
        help="путь к файлу с полем или '-' для чтения из stdin",
    )

    result_group = parser.add_mutually_exclusive_group()
    result_group.add_argument(
        "-n",
        "--limit",
        type=positive_int,
        default=1,
        metavar="N",
        help="найти не более N решений (по умолчанию: 1)",
    )
    result_group.add_argument(
        "--all",
        action="store_true",
        help="найти все решения",
    )

    parser.add_argument(
        "--components",
        type=positive_int,
        default=1,
        metavar="M",
        help="не более M компонент белых клеток (по умолчанию: 1)",
    )

    args = parser.parse_args()

    try:
        if args.input == "-":
            text = sys.stdin.read()
        else:
            text = Path(args.input).read_text(encoding="utf-8")

        grid = parse_grid(text)
    except (OSError, ValueError) as error:
        print(f"Ошибка входных данных: {error}", file=sys.stderr)
        return 2

    limit = None if args.all else args.limit
    solver = HitoriSolver(
        grid,
        max_components=args.components,
        limit=limit,
    )
    solutions = solver.solve()

    if not solutions:
        print("Решений не найдено.")
        return 0

    if solver.stopped_by_limit:
        print(
            f"Найдено не менее {len(solutions)} решений "
            f"(достигнут лимит {limit}; поиск остановлен)."
        )
    else:
        print(f"Всего решений: {len(solutions)}.")

    for solution_number, solution in enumerate(solutions, start=1):
        if solution_number > 1:
            print()

        print(f"Решение {solution_number}:")
        for r in range(len(grid)):
            output_row = []
            for c in range(len(grid[0])):
                cell = r * len(grid[0]) + c
                if solution[cell] == BLACK:
                    output_row.append("X")
                else:
                    output_row.append(str(grid[r][c]))

            print(" ".join(output_row))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())