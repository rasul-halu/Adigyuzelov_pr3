"""Тесты ассемблера: разбор JSON-программы в промежуточное представление."""

import json
import pathlib

import pytest

from uvm.assembler import (
    EXIT_ERROR,
    EXIT_OK,
    assemble,
    main,
    parse_program,
)
from uvm.errors import AssemblerError
from uvm.isa import BY_OPCODE, DIV, LOAD, READ, WRITE, Instruction

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC_FIELDS = [
    {"A": 2, "B": 896},
    {"A": 6},
    {"A": 1, "B": 716},
    {"A": 3, "B": 784},
]
SPEC_BYTES = bytes(
    [0x02, 0x1C, 0x06, 0x61, 0x16, 0x00, 0x83, 0x18, 0x00]
)


def test_spec_program_fields():
    """Программа из спецификации даёт те же поля, что и тесты УВМ."""
    text = (ROOT / "programs" / "spec_test.json").read_text(encoding="utf-8")
    assert [cmd.fields() for cmd in parse_program(text)] == SPEC_FIELDS


def test_ir_objects():
    """Каждая команда переводится в объект Instruction."""
    text = json.dumps([
        {"op": "load", "value": 5},
        {"op": "read"},
        {"op": "write", "address": 7},
        {"op": "div", "address": 9},
    ])
    assert parse_program(text) == [
        Instruction(LOAD, 5),
        Instruction(READ),
        Instruction(WRITE, 7),
        Instruction(DIV, 9),
    ]


def test_describe_like_spec():
    """Текстовое представление полей совпадает с записью в спецификации."""
    assert Instruction(LOAD, 896).describe() == "A=2, B=896"
    assert Instruction(READ).describe() == "A=6"


def test_empty_program():
    """Пустой массив — корректная программа без команд."""
    assert parse_program("[]") == []


def test_comment_is_ignored():
    """Ключ comment допускается в любой команде."""
    text = '[{"op": "read", "comment": "чтение"}]'
    assert parse_program(text) == [Instruction(READ)]


@pytest.mark.parametrize(
    "item",
    [
        {"op": "load", "value": 8191},
        {"op": "write", "address": 16383},
        {"op": "div", "address": 0},
    ],
)
def test_operand_bounds_accepted(item):
    """Граничные значения поля B допустимы."""
    assert parse_program(json.dumps([item]))[0].fields()["A"] in BY_OPCODE


@pytest.mark.parametrize(
    "text, fragment",
    [
        ("{", "некорректный JSON"),
        ('{"op": "read"}', "JSON-массивом"),
        ("[1]", "ожидался JSON-объект"),
        ('[{"op": "jump"}]', "неизвестная команда"),
        ('[{"value": 1}]', "неизвестная команда"),
        ('[{"op": "load"}]', "требует ключ «value»"),
        ('[{"op": "write", "value": 1}]', "лишние ключи"),
        ('[{"op": "read", "address": 1}]', "лишние ключи"),
        ('[{"op": "load", "value": "1"}]', "целым числом"),
        ('[{"op": "load", "value": true}]', "целым числом"),
        ('[{"op": "load", "value": 1.5}]', "целым числом"),
        ('[{"op": "load", "value": 8192}]', "вне диапазона 0..8191"),
        ('[{"op": "div", "address": 16384}]', "вне диапазона 0..16383"),
        ('[{"op": "write", "address": -1}]', "вне диапазона"),
    ],
)
def test_errors(text, fragment):
    """Ошибки в программе сообщаются понятным текстом."""
    with pytest.raises(AssemblerError) as info:
        parse_program(text)
    assert fragment in str(info.value)


def test_error_has_command_number():
    """В сообщении указан номер ошибочной команды."""
    with pytest.raises(AssemblerError) as info:
        parse_program('[{"op": "read"}, {"op": "bad"}]')
    assert "команда №2" in str(info.value)


def test_assemble_spec_program():
    """Машинный код программы совпадает с байтами из спецификации."""
    text = (ROOT / "programs" / "spec_test.json").read_text(encoding="utf-8")
    assert assemble(parse_program(text)) == SPEC_BYTES


def test_cli_writes_binary(tmp_path, capsys):
    """Ассемблер записывает двоичный файл и выводит число команд."""
    output = tmp_path / "spec.bin"
    code = main([str(ROOT / "programs" / "spec_test.json"), str(output)])
    assert code == EXIT_OK
    assert output.read_bytes() == SPEC_BYTES
    assert capsys.readouterr().out == "Ассемблировано команд: 4\n"


def test_cli_test_mode_prints_bytes(tmp_path, capsys):
    """Режим тестирования выводит байты каждой команды."""
    source = ROOT / "programs" / "spec_test.json"
    code = main([str(source), str(tmp_path / "out.bin"), "--test"])
    assert code == EXIT_OK
    assert capsys.readouterr().out.splitlines() == [
        "0x02, 0x1C",
        "0x06",
        "0x61, 0x16, 0x00",
        "0x83, 0x18, 0x00",
        "Ассемблировано команд: 4",
    ]


def test_cli_reports_errors(tmp_path, capsys):
    """Ошибка ассемблирования: код 1 и сообщение в stderr."""
    source = tmp_path / "bad.json"
    source.write_text('[{"op": "nop"}]', encoding="utf-8")
    assert main([str(source), str(tmp_path / "out.bin")]) == EXIT_ERROR
    assert "неизвестная команда" in capsys.readouterr().err
