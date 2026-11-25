"""Тесты этапа 5: деление вектора длины 10 на 185 и три примера."""

import csv
import pathlib

import pytest

from uvm.assembler import assemble_file
from uvm.interpreter import EXIT_OK, main

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIVISOR = 185
VECTOR_LENGTH = 10
CASES = [
    ("programs/vector_div", "300-319"),
    ("examples/example1_multiples", "0-19"),
    ("examples/example2_boundary", "1000-1019"),
    ("examples/example3_large", "8182-8201"),
]


def read_values(path):
    """Читает CSV-дамп и возвращает список значений."""
    with open(path, encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    return [int(row["value"]) for row in rows]


def run_case(tmp_path, name, address_range):
    """Ассемблирует и выполняет программу, возвращает путь к дампу."""
    binary = tmp_path / "program.bin"
    dump = tmp_path / "dump.csv"
    assemble_file(ROOT / f"{name}.json", binary)
    assert main([str(binary), str(dump), address_range]) == EXIT_OK
    return dump


@pytest.mark.parametrize("name, address_range", CASES)
def test_result_vector(tmp_path, name, address_range):
    """Новый вектор равен поэлементному делению исходного на 185."""
    values = read_values(run_case(tmp_path, name, address_range))
    source = values[:VECTOR_LENGTH]
    result = values[VECTOR_LENGTH:]
    assert len(result) == VECTOR_LENGTH
    assert result == [value // DIVISOR for value in source]


@pytest.mark.parametrize("name, address_range", CASES)
def test_dump_matches_expected(tmp_path, name, address_range):
    """Дамп памяти совпадает с эталонным CSV из репозитория."""
    dump = run_case(tmp_path, name, address_range)
    expected = ROOT / f"{name}.expected.csv"
    assert dump.read_text("utf-8") == expected.read_text("utf-8")


def test_examples_use_different_data():
    """Три примера и основная программа работают с разными данными."""
    vectors = {
        tuple(read_values(ROOT / f"{name}.expected.csv")[:VECTOR_LENGTH])
        for name, _ in CASES
    }
    assert len(vectors) == len(CASES)
