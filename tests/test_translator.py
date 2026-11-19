"""Проверки грамматики, вложенности и вычисления констант."""

import sys
import unittest
from xml.etree import ElementTree as ET

from translator import ConfigurationError, translate


class TranslatorTests(unittest.TestCase):
    """Проверяет выходное дерево и диагностические сообщения."""

    def test_comments_and_number(self):
        """Распознаёт многострочные комментарии и дробные числа."""
        result = ET.fromstring(translate("/* a\nb */ 007. /* c */"))
        self.assertEqual(result.findtext("number"), "007.")

    def test_strings_and_xml_escaping(self):
        """Восстанавливает специальный текст после чтения XML."""
        source = "'Солнце & <Луна> /* строка */'"
        root = ET.fromstring(translate(source))
        self.assertEqual(root.findtext("string"), source[1:-1])

    def test_number_pattern(self):
        """Сохраняет десятичные цифры из Юникода."""
        root = ET.fromstring(translate("١٢.٥"))
        self.assertEqual(root.findtext("number"), "١٢.٥")

    def test_empty_values(self):
        """Распознаёт пустую строку, массив и словарь."""
        root = ET.fromstring(translate("({ '', ({}), table() })"))
        items = root.findall("array/item")
        self.assertEqual(
            [item[0].tag for item in items], ["string", "array", "table"]
        )
        self.assertFalse(any(len(item[0]) for item in items))
        self.assertEqual(items[0].findtext("string"), "")

    def test_nested_values(self):
        """Читает словарь в массиве и массив внутри словаря."""
        source = "table(_Data2 => ({table(Inner => ({1.25, 'текст'}))}))"
        root = ET.fromstring(translate(source))
        outer = root.find("table/entry")
        self.assertEqual(outer.get("name"), "_Data2")
        inner = outer.find("array/item/table/entry")
        self.assertEqual(inner.get("name"), "Inner")
        self.assertEqual(inner.findtext("array/item/number"), "1.25")
        self.assertEqual(inner.findtext("array/item/string"), "текст")

    def test_constants(self):
        """Подставляет скалярные и составные значения по ссылкам."""
        source = (
            "def N := 2.5 def S := 'x' "
            "def T := table(N => $N$, S => $S$) "
            "def A := ({$T$}) def B := $A$ ({$B$, $B$})"
        )
        root = ET.fromstring(translate(source))
        entries = root.findall("array/item/array/item/table/entry")
        self.assertEqual(
            [(entry.get("name"), entry[0].text) for entry in entries],
            [("N", "2.5"), ("S", "x")] * 2,
        )

    def test_comment_between_keyword_and_name(self):
        """Разрешает комментарий между ключевым словом и именем."""
        root = ET.fromstring(translate("def/* пояснение */A := 2. $A$"))
        self.assertEqual(root.findtext("number"), "2.")

    def test_deeply_nested_values(self):
        """Преобразует массивы с глубокой вложенностью."""
        depth = 400
        root = ET.fromstring(translate("({" * depth + "1." + "})" * depth))
        self.assertEqual(len(list(root.iter("array"))), depth)

    def test_depth_diagnostic(self):
        """Сообщает о превышении глубины, поддерживаемой записью XML."""
        depth = sys.getrecursionlimit()
        with self.assertRaisesRegex(ConfigurationError, "глубина вложенности"):
            translate("({" * depth + "1." + "})" * depth)

    def test_syntax_errors(self):
        """Отвергает повреждённые конструкции с координатами."""
        cases = (
            "", "12", "-1.0", "1.0e2", "table(invalid => 1.)",
            "({1. 2.})", "table(A => 1.,)", "'строка",
            "/* комментарий", "def A = 1. $A$", "$A", "table(A =>",
            "1. 2.", "defA := 1. $A$",
        )
        for source in cases:
            with self.subTest(source=source):
                with self.assertRaisesRegex(
                    ConfigurationError, "Строка .*столбец"
                ):
                    translate(source)

    def test_constant_errors(self):
        """Обнаруживает отсутствующие и повторные объявления."""
        with self.assertRaisesRegex(ConfigurationError, "не объявлена"):
            translate("def A := $B$ def B := 1. $A$")
        with self.assertRaisesRegex(ConfigurationError, "уже объявлена"):
            translate("def A := 1. def A := 2. $A$")
        translate("def A := 1. $A$")
        with self.assertRaisesRegex(ConfigurationError, "не объявлена"):
            translate("$A$")

    def test_end_of_input(self):
        """Указывает позицию конца файла после последнего перевода строки."""
        with self.assertRaisesRegex(ConfigurationError, "Строка 2, столбец 1"):
            translate("table(A =>\n")

    def test_invalid_xml_character(self):
        """Сообщает о символах, которые запрещены внутри строки XML."""
        for character in ("\x01", "\ud800", "\uffff"):
            with self.subTest(character=character):
                with self.assertRaisesRegex(ConfigurationError, "символ"):
                    translate(f"'{character}'")
