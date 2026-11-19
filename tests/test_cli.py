"""Интеграционные проверки файлового интерфейса."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "src" / "cli.py"
EXAMPLES = ROOT / "examples"


def run_cli(*args):
    """Запускает реальную точку входа в отдельном процессе."""
    return subprocess.run(
        [sys.executable, str(CLI), *map(str, args)],
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        encoding="utf-8",
        check=False,
    )


class CliTests(unittest.TestCase):
    """Проверяет параметры, вывод и коды завершения."""

    def test_examples(self):
        """Каждый пример преобразуется в читаемый XML."""
        cases = {
            "observatory": ("Site", "Северная обсерватория"),
            "irrigation": ("Farm", "Зелёная долина"),
            "library": ("Library", "Библиотека науки и техники"),
        }
        with tempfile.TemporaryDirectory() as directory:
            for name, (key, value) in cases.items():
                with self.subTest(example=name):
                    source = EXAMPLES / f"{name}.conf"
                    target = Path(directory) / f"{name}.xml"
                    result = run_cli("--input", source, "--output", target)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    root = ET.parse(target).getroot()
                    self.assertEqual(root.tag, "config")
                    path = f"table/entry[@name='{key}']/string"
                    self.assertEqual(root.findtext(path), value)

    def test_invalid_input_preserves_output(self):
        """Ошибочный вход оставляет существующий выходной файл целым."""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "bad config.conf"
            target = Path(directory) / "result.xml"
            source.write_text("table(\nA => 3)", encoding="utf-8")
            target.write_bytes(b"previous")
            result = run_cli("-i", source, "-o", target)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Строка 2, столбец 6", result.stderr)
            self.assertEqual(target.read_bytes(), b"previous")

    def test_missing_argument(self):
        """Требует оба ключа для запуска."""
        result = run_cli("-i", "missing.conf")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--output", result.stderr)

    def test_missing_input(self):
        """Обрабатывает ошибку чтения входного файла."""
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "missing.conf"
            target = Path(directory) / "result.xml"
            result = run_cli("-i", source, "-o", target)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Ошибка", result.stderr)
            self.assertFalse(target.exists())
