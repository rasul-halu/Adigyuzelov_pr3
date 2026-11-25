"""Система команд УВМ: форматы команд и промежуточное представление.

Каждая команда содержит поле A (код операции, биты 0—2) и, возможно,
поле B (биты начиная с 3). Таблица форматов — единственный источник
сведений о командах для ассемблера и интерпретатора.
"""

from dataclasses import dataclass
from typing import Optional

from uvm.errors import MachineError

OPCODE_BITS = 3
OPCODE_MASK = (1 << OPCODE_BITS) - 1
BYTE_ORDER = "little"


@dataclass(frozen=True)
class Format:
    """Формат команды УВМ.

    :param mnemonic: имя команды в языке ассемблера.
    :param opcode: значение поля A.
    :param size: размер команды в байтах.
    :param operand_bits: ширина поля B в битах (0 — поля B нет).
    :param operand_key: ключ поля B в JSON-записи команды.
    """

    mnemonic: str
    opcode: int
    size: int
    operand_bits: int = 0
    operand_key: Optional[str] = None

    @property
    def has_operand(self):
        """Есть ли у команды поле B."""
        return self.operand_key is not None

    @property
    def operand_limit(self):
        """Наибольшее допустимое значение поля B плюс один."""
        return 1 << self.operand_bits


LOAD = Format("load", 2, 2, 13, "value")
READ = Format("read", 6, 1)
WRITE = Format("write", 1, 3, 14, "address")
DIV = Format("div", 3, 3, 14, "address")

FORMATS = (LOAD, READ, WRITE, DIV)
BY_MNEMONIC = {fmt.mnemonic: fmt for fmt in FORMATS}
BY_OPCODE = {fmt.opcode: fmt for fmt in FORMATS}


@dataclass(frozen=True)
class Instruction:
    """Команда в промежуточном представлении: формат и значение поля B."""

    fmt: Format
    operand: int = 0

    def fields(self):
        """Возвращает поля команды в виде словаря ``{"A": ..., "B": ...}``."""
        result = {"A": self.fmt.opcode}
        if self.fmt.has_operand:
            result["B"] = self.operand
        return result

    def describe(self):
        """Текст полей как в спецификации, например ``A=2, B=896``."""
        return ", ".join(f"{key}={val}" for key, val in self.fields().items())


def encode(instr):
    """Кодирует команду в байты: A в битах 0—2, B начиная с бита 3.

    Байты записываются в порядке от младшего к старшему.
    """
    word = (instr.operand << OPCODE_BITS) | instr.fmt.opcode
    return word.to_bytes(instr.fmt.size, BYTE_ORDER)


def format_bytes(data):
    """Форматирует байты как в спецификации: ``0x02, 0x1C``."""
    return ", ".join(f"0x{byte:02X}" for byte in data)


def decode(code, offset):
    """Декодирует команду, начинающуюся с байта ``offset`` в ``code``.

    :raises MachineError: неизвестный код операции, обрезанная команда
        или ненулевые неиспользуемые биты.
    """
    opcode = code[offset] & OPCODE_MASK
    fmt = BY_OPCODE.get(opcode)
    if fmt is None:
        raise MachineError(
            f"адрес {offset}: неизвестный код операции {opcode}"
        )
    end = offset + fmt.size
    if end > len(code):
        raise MachineError(
            f"адрес {offset}: команда «{fmt.mnemonic}» обрезана"
        )
    operand = int.from_bytes(code[offset:end], BYTE_ORDER) >> OPCODE_BITS
    if operand >= fmt.operand_limit:
        raise MachineError(
            f"адрес {offset}: ненулевые неиспользуемые биты "
            f"в команде «{fmt.mnemonic}»"
        )
    return Instruction(fmt, operand)
