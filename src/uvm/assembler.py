"""Ассемблер УВМ: язык на основе JSON → промежуточное представление.

Программа — JSON-массив команд. Каждая команда — объект с ключом
``"op"`` (мнемоника) и, если нужно, ключом операнда (``"value"`` или
``"address"``). Ключ ``"comment"`` допускается и игнорируется.
"""

import argparse
import json
import sys

from uvm.errors import AssemblerError
from uvm.isa import BY_MNEMONIC, Instruction

COMMENT_KEY = "comment"
OP_KEY = "op"
EXIT_OK = 0
EXIT_ERROR = 1


def _fail(index, message):
    """Выбрасывает ошибку с указанием номера команды (с единицы)."""
    raise AssemblerError(f"команда №{index + 1}: {message}")


def _check_keys(index, item, fmt):
    """Проверяет, что в записи команды нет лишних ключей."""
    allowed = {OP_KEY, COMMENT_KEY}
    if fmt.has_operand:
        allowed.add(fmt.operand_key)
    extra = sorted(set(item) - allowed)
    if extra:
        _fail(index, f"лишние ключи {extra} для «{fmt.mnemonic}»")


def _read_operand(index, item, fmt):
    """Читает и проверяет значение поля B команды."""
    if not fmt.has_operand:
        return 0
    if fmt.operand_key not in item:
        _fail(index, f"«{fmt.mnemonic}» требует ключ «{fmt.operand_key}»")
    value = item[fmt.operand_key]
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(index, f"«{fmt.operand_key}» должно быть целым числом")
    if value not in range(fmt.operand_limit):
        _fail(
            index,
            f"«{fmt.operand_key}»={value} вне диапазона "
            f"0..{fmt.operand_limit - 1}",
        )
    return value


def parse_command(index, item):
    """Переводит одну JSON-запись команды в :class:`Instruction`."""
    if not isinstance(item, dict):
        _fail(index, "ожидался JSON-объект")
    mnemonic = item.get(OP_KEY)
    if mnemonic not in BY_MNEMONIC:
        known = ", ".join(BY_MNEMONIC)
        _fail(index, f"неизвестная команда {mnemonic!r} (есть: {known})")
    fmt = BY_MNEMONIC[mnemonic]
    _check_keys(index, item, fmt)
    return Instruction(fmt, _read_operand(index, item, fmt))


def parse_program(text):
    """Разбирает текст программы и возвращает список команд IR."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AssemblerError(
            f"некорректный JSON (строка {exc.lineno}, "
            f"столбец {exc.colno}): {exc.msg}"
        ) from None
    if not isinstance(data, list):
        raise AssemblerError("программа должна быть JSON-массивом команд")
    return [parse_command(index, item) for index, item in enumerate(data)]


def build_arg_parser():
    """Создаёт разборщик аргументов командной строки ассемблера."""
    parser = argparse.ArgumentParser(
        prog="uvm.assembler", description="Ассемблер учебной ВМ"
    )
    parser.add_argument("source", help="исходный файл программы (JSON)")
    parser.add_argument("output", help="двоичный файл-результат")
    parser.add_argument(
        "--test", action="store_true", help="режим тестирования"
    )
    return parser


def main(argv=None):
    """Точка входа ассемблера. Возвращает код завершения."""
    args = build_arg_parser().parse_args(argv)
    try:
        with open(args.source, encoding="utf-8") as source:
            program = parse_program(source.read())
    except (OSError, AssemblerError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return EXIT_ERROR
    if args.test:
        for instr in program:
            print(instr.describe())
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
