"""Командная строка конвертера варианта 25."""

import argparse
import sys
from pathlib import Path

from translator import ConfigurationError, translate


def main(argv=None):
    """Принимает пути, записывает XML и возвращает код завершения."""
    parser = argparse.ArgumentParser(description="Конвертер конфигураций в XML")
    parser.add_argument(
        "-i", "--input", required=True, type=Path, help="входной файл UTF-8"
    )
    parser.add_argument(
        "-o", "--output", required=True, type=Path, help="выходной файл XML"
    )
    args = parser.parse_args(argv)

    try:
        source = args.input.read_text(encoding="utf-8-sig")
        result = translate(source)
        args.output.write_bytes(result)
    except (ConfigurationError, OSError, UnicodeError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
