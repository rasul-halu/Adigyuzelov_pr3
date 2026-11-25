"""Интерпретатор УВМ: выполнение машинного кода и дамп памяти в CSV.

Память команд (байты программы) и память данных (массив целых чисел)
разделены. Основной цикл читает команду из памяти команд, переводит её
в промежуточное представление и выполняет.
"""

import argparse
import csv
import re
import sys

from uvm.errors import MachineError
from uvm.isa import DIV, LOAD, READ, WRITE, decode

DATA_MEMORY_SIZE = 1 << WRITE.operand_bits
RANGE_PATTERN = re.compile(r"^(\d+)-(\d+)$")
EXIT_OK = 0
EXIT_ERROR = 1


class Machine:
    """Состояние УВМ: память команд, память данных и аккумулятор."""

    def __init__(self, code, data_size=DATA_MEMORY_SIZE):
        """Загружает программу ``code`` в память команд."""
        self.code = bytes(code)
        self.data = [0] * data_size
        self.acc = 0
        self.pc = 0
        self.executed = 0
        self._handlers = {
            LOAD.mnemonic: self._load,
            READ.mnemonic: self._read,
            WRITE.mnemonic: self._write,
            DIV.mnemonic: self._div,
        }

    def run(self):
        """Выполняет программу до конца памяти команд.

        :returns: число выполненных команд.
        """
        while self.pc < len(self.code):
            self.step()
        return self.executed

    def step(self):
        """Читает, декодирует и выполняет одну команду."""
        instr = decode(self.code, self.pc)
        handler = self._handlers.get(instr.fmt.mnemonic)
        if handler is None:
            raise MachineError(
                f"адрес {self.pc}: команда «{instr.fmt.mnemonic}» "
                "не поддерживается"
            )
        self.pc += instr.fmt.size
        handler(instr)
        self.executed += 1

    def read_data(self, address):
        """Возвращает ячейку памяти данных с проверкой адреса."""
        self._check_address(address)
        return self.data[address]

    def write_data(self, address, value):
        """Записывает значение в память данных с проверкой адреса."""
        self._check_address(address)
        self.data[address] = value

    def dump(self, start, end):
        """Возвращает пары (адрес, значение) для адресов start..end."""
        self._check_address(start)
        self._check_address(end)
        return [(addr, self.data[addr]) for addr in range(start, end + 1)]

    def _check_address(self, address):
        """Проверяет, что адрес лежит в пределах памяти данных."""
        if address not in range(len(self.data)):
            raise MachineError(
                f"адрес данных {address} вне памяти "
                f"0..{len(self.data) - 1}"
            )

    def _load(self, instr):
        """Загрузка константы: аккумулятор ← B."""
        self.acc = instr.operand

    def _read(self, instr):
        """Чтение из памяти: аккумулятор ← память[аккумулятор]."""
        self.acc = self.read_data(self.acc)

    def _write(self, instr):
        """Запись в память: память[B] ← аккумулятор."""
        self.write_data(instr.operand, self.acc)

    def _div(self, instr):
        """Деление: память[B] ← память[B] // аккумулятор (целочисленно)."""
        if not self.acc:
            raise MachineError(
                f"деление на ноль: память[{instr.operand}] / 0"
            )
        dividend = self.read_data(instr.operand)
        self.write_data(instr.operand, dividend // self.acc)


def parse_range(text):
    """Разбирает диапазон адресов вида ``START-END`` (включительно)."""
    match = RANGE_PATTERN.match(text)
    if not match:
        raise MachineError(f"диапазон {text!r} должен иметь вид НАЧАЛО-КОНЕЦ")
    start, end = int(match.group(1)), int(match.group(2))
    if start > end:
        raise MachineError(f"в диапазоне {text!r} начало больше конца")
    return start, end


def write_dump(path, rows):
    """Записывает дамп памяти в CSV с заголовком ``address,value``."""
    with open(path, "w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["address", "value"])
        writer.writerows(rows)


def execute_file(program_path, dump_path, start, end):
    """Выполняет двоичный файл и сохраняет дамп памяти.

    :returns: выполненная машина (для проверки состояния).
    """
    with open(program_path, "rb") as program:
        machine = Machine(program.read())
    machine.run()
    write_dump(dump_path, machine.dump(start, end))
    return machine


def build_arg_parser():
    """Создаёт разборщик аргументов командной строки интерпретатора."""
    parser = argparse.ArgumentParser(
        prog="uvm.interpreter", description="Интерпретатор учебной ВМ"
    )
    parser.add_argument("program", help="двоичный файл программы")
    parser.add_argument("dump", help="CSV-файл для дампа памяти")
    parser.add_argument(
        "range", help="диапазон адресов дампа НАЧАЛО-КОНЕЦ, например 0-15"
    )
    return parser


def main(argv=None):
    """Точка входа интерпретатора. Возвращает код завершения."""
    args = build_arg_parser().parse_args(argv)
    try:
        start, end = parse_range(args.range)
        machine = execute_file(args.program, args.dump, start, end)
    except (OSError, MachineError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return EXIT_ERROR
    print(f"Выполнено команд: {machine.executed}")
    print(f"Дамп памяти {start}-{end} записан в {args.dump}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
