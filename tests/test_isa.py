"""Тесты кодирования команд по спецификации УВМ."""

import pytest

from uvm.isa import (
    DIV,
    LOAD,
    READ,
    WRITE,
    Instruction,
    decode,
    encode,
    format_bytes,
)


@pytest.mark.parametrize(
    "instr, expected",
    [
        (Instruction(LOAD, 896), [0x02, 0x1C]),
        (Instruction(READ), [0x06]),
        (Instruction(WRITE, 716), [0x61, 0x16, 0x00]),
        (Instruction(DIV, 784), [0x83, 0x18, 0x00]),
    ],
)
def test_spec_encoding(instr, expected):
    """Кодирование совпадает с тестами из спецификации."""
    assert encode(instr) == bytes(expected)


@pytest.mark.parametrize(
    "instr, expected",
    [
        (Instruction(LOAD, 8191), [0xFA, 0xFF]),
        (Instruction(LOAD, 0), [0x02, 0x00]),
        (Instruction(WRITE, 16383), [0xF9, 0xFF, 0x01]),
        (Instruction(DIV, 16383), [0xFB, 0xFF, 0x01]),
    ],
)
def test_boundary_encoding(instr, expected):
    """Граничные значения поля B кодируются без потери битов."""
    assert encode(instr) == bytes(expected)


def test_sizes():
    """Размер закодированной команды равен размеру из спецификации."""
    sizes = [len(encode(Instruction(fmt))) for fmt in (LOAD, READ, WRITE, DIV)]
    assert sizes == [LOAD.size, READ.size, WRITE.size, DIV.size]


def test_format_bytes():
    """Байты выводятся в шестнадцатеричном виде как в спецификации."""
    assert format_bytes(bytes([0x61, 0x16, 0x00])) == "0x61, 0x16, 0x00"


@pytest.mark.parametrize(
    "instr",
    [
        Instruction(LOAD, 896),
        Instruction(READ),
        Instruction(WRITE, 716),
        Instruction(DIV, 784),
        Instruction(LOAD, 8191),
        Instruction(WRITE, 16383),
    ],
)
def test_decode_roundtrip(instr):
    """Декодирование обращает кодирование."""
    assert decode(encode(instr), 0) == instr


def test_decode_at_offset():
    """Команда декодируется с произвольного смещения."""
    code = encode(Instruction(READ)) + encode(Instruction(DIV, 784))
    assert decode(code, READ.size) == Instruction(DIV, 784)
