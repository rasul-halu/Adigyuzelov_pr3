"""Тесты интерпретатора УВМ: память, цикл выполнения, дамп в CSV."""

import csv
import pathlib

import pytest

from uvm.assembler import assemble, assemble_file, parse_program
from uvm.errors import MachineError
from uvm.interpreter import (
    DATA_MEMORY_SIZE,
    EXIT_ERROR,
    EXIT_OK,
    Machine,
    main,
    parse_range,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROGRAMS = ROOT / "programs"
COPY_SOURCE = [11, 22, 33, 44, 55]
COPY_COMMANDS = 25
VALUE = 42
ADDRESS = 7


def machine_for(text):
    """Ассемблирует JSON-текст и возвращает выполненную машину."""
    machine = Machine(assemble(parse_program(text)))
    machine.run()
    return machine


def test_memories_are_separate():
    """Память команд и память данных — разные объекты."""
    machine = Machine(bytes([0x06]))
    assert machine.code == bytes([0x06])
    assert len(machine.data) == DATA_MEMORY_SIZE
    assert not any(machine.data)


def test_load_constant():
    """Загрузка константы помещает B в аккумулятор."""
    machine = machine_for(f'[{{"op": "load", "value": {VALUE}}}]')
    assert machine.acc == VALUE


def test_write_and_read():
    """Запись в память и чтение по адресу из аккумулятора."""
    machine = machine_for(
        f'[{{"op": "load", "value": {VALUE}}},'
        f' {{"op": "write", "address": {ADDRESS}}},'
        f' {{"op": "load", "value": {ADDRESS}}}, {{"op": "read"}}]'
    )
    assert machine.data[ADDRESS] == VALUE
    assert machine.acc == VALUE


def test_write_to_last_address():
    """Запись возможна в последнюю ячейку памяти данных."""
    machine = machine_for(
        f'[{{"op": "load", "value": {VALUE}}},'
        f' {{"op": "write", "address": {DATA_MEMORY_SIZE - 1}}}]'
    )
    assert machine.data[-1] == VALUE


def test_executed_counter():
    """Счётчик выполненных команд и указатель команд."""
    machine = machine_for((PROGRAMS / "copy_array.json").read_text("utf-8"))
    assert machine.executed == COPY_COMMANDS
    assert machine.pc == len(machine.code)


def test_copy_array():
    """Программа копирования массива переносит значения 100.. → 200.."""
    machine = machine_for((PROGRAMS / "copy_array.json").read_text("utf-8"))
    assert machine.data[100:105] == COPY_SOURCE
    assert machine.data[200:205] == COPY_SOURCE


def test_read_out_of_memory():
    """Чтение по адресу за пределами памяти — ошибка."""
    machine = Machine(bytes([0x06]), data_size=4)
    machine.acc = 4
    with pytest.raises(MachineError, match="вне памяти"):
        machine.run()


@pytest.mark.parametrize(
    "code, fragment",
    [
        (bytes([0x07]), "неизвестный код операции 7"),
        (bytes([0x00]), "неизвестный код операции 0"),
        (bytes([0x02]), "обрезана"),
        (bytes([0x01, 0x00]), "обрезана"),
        (bytes([0x0E]), "неиспользуемые биты"),
        (bytes([0x01, 0x00, 0x02]), "неиспользуемые биты"),
    ],
)
def test_bad_machine_code(code, fragment):
    """Ошибки декодирования машинного кода."""
    with pytest.raises(MachineError, match=fragment):
        Machine(code).run()


def test_dump_rows():
    """Дамп возвращает пары (адрес, значение) включительно."""
    machine = Machine(b"")
    machine.data[3] = 9
    assert machine.dump(2, 4) == [(2, 0), (3, 9), (4, 0)]


def test_dump_out_of_memory():
    """Дамп за пределами памяти — ошибка."""
    with pytest.raises(MachineError):
        Machine(b"").dump(0, DATA_MEMORY_SIZE)


@pytest.mark.parametrize(
    "text, expected", [("0-15", (0, 15)), ("200-204", (200, 204))]
)
def test_parse_range(text, expected):
    """Разбор диапазона адресов НАЧАЛО-КОНЕЦ."""
    assert parse_range(text) == expected


@pytest.mark.parametrize("text", ["5", "a-b", "1:5", "-1-5", "9-3", ""])
def test_parse_range_errors(text):
    """Некорректные диапазоны отклоняются."""
    with pytest.raises(MachineError):
        parse_range(text)


def test_cli_copy_array(tmp_path, capsys):
    """CLI выполняет программу и пишет CSV-дамп."""
    binary = tmp_path / "copy.bin"
    dump = tmp_path / "dump.csv"
    assemble_file(PROGRAMS / "copy_array.json", binary)
    capsys.readouterr()
    assert main([str(binary), str(dump), "200-204"]) == EXIT_OK
    with open(dump, encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream))
    assert rows[0] == ["address", "value"]
    assert [int(value) for _, value in rows[1:]] == COPY_SOURCE
    assert f"Выполнено команд: {COPY_COMMANDS}" in capsys.readouterr().out


def test_cli_errors(tmp_path, capsys):
    """Ошибки CLI: несуществующий файл и неверный диапазон."""
    dump = str(tmp_path / "d.csv")
    assert main([str(tmp_path / "none.bin"), dump, "0-1"]) == EXIT_ERROR
    binary = tmp_path / "p.bin"
    binary.write_bytes(b"")
    assert main([str(binary), dump, "5-1"]) == EXIT_ERROR
    assert "Ошибка" in capsys.readouterr().err


DIV_EXPECTED = {10: 100, 11: 1, 12: 0, 13: 8191, 14: 333, 15: 0}
DIVIDEND = 1000
DIVISOR = 7


def test_div_program():
    """Тестовая программа деления сохраняет верные частные в память."""
    machine = machine_for((PROGRAMS / "div_test.json").read_text("utf-8"))
    for address, expected in DIV_EXPECTED.items():
        assert machine.data[address] == expected


def test_div_semantics():
    """память[B] ← память[B] // аккумулятор, аккумулятор не меняется."""
    machine = machine_for(
        f'[{{"op": "load", "value": {DIVIDEND}}},'
        f' {{"op": "write", "address": {ADDRESS}}},'
        f' {{"op": "load", "value": {DIVISOR}}},'
        f' {{"op": "div", "address": {ADDRESS}}}]'
    )
    assert machine.data[ADDRESS] == DIVIDEND // DIVISOR
    assert machine.acc == DIVISOR


def test_div_by_zero():
    """Деление на ноль (аккумулятор = 0) — ошибка выполнения."""
    with pytest.raises(MachineError, match="деление на ноль"):
        machine_for('[{"op": "div", "address": 3}]')


def test_spec_program_needs_nonzero_divisor():
    """В программе тестов спецификации делитель (аккумулятор) — ноль.

    load 896; read читает ячейку 896 (там 0), поэтому div по адресу 784
    делит на ноль. Это ожидаемая ошибка выполнения.
    """
    with pytest.raises(MachineError, match="деление на ноль"):
        machine_for((PROGRAMS / "spec_test.json").read_text("utf-8"))
