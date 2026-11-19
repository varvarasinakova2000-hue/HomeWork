"""Разбор учебного языка и преобразование конфигурации в XML."""

import re
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

from lark import Lark
from lark.exceptions import UnexpectedInput, UnexpectedToken, VisitError
from lark.visitors import Transformer_NonRecursive


class ConfigurationError(ValueError):
    """Ошибка синтаксиса или вычисления константы."""


PARSER = Lark.open(
    Path(__file__).with_name("config.lark"),
    parser="lalr",
    maybe_placeholders=False,
)
INVALID_XML = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]"
)
DEPTH_ERROR = "Слишком большая глубина вложенности для записи XML."


class XmlBuilder(Transformer_NonRecursive):
    """Вычисляет объявления по порядку и строит дерево XML."""

    def __init__(self):
        """Создаёт таблицу констант для одного входного файла."""
        super().__init__()
        self.constants = {}

    def start(self, children):
        """Помещает итоговое значение в корневой элемент."""
        root = ET.Element("config")
        root.append(children[-1])
        return root

    def declaration(self, children):
        """Сохраняет вычисленное значение константы."""
        name, value = children
        if name in self.constants:
            raise ConfigurationError(
                f"Строка {name.line}, столбец {name.column}. "
                f"Константа {name} уже объявлена."
            )
        self.constants[name] = value

    def reference(self, children):
        """Возвращает независимую копию значения константы."""
        (name,) = children
        if name not in self.constants:
            raise ConfigurationError(
                f"Строка {name.line}, столбец {name.column}. "
                f"Константа {name} не объявлена."
            )
        return deepcopy(self.constants[name])

    def number(self, children):
        """Сохраняет число в исходной записи."""
        node = ET.Element("number")
        node.text = str(children[0])
        return node

    def string(self, children):
        """Убирает кавычки и проверяет допустимость символов в XML."""
        (token,) = children
        value = token[1:-1]
        if INVALID_XML.search(value):
            raise ConfigurationError(
                f"Строка {token.line}, столбец {token.column}. "
                "В строковом значении есть недопустимый для XML символ."
            )
        node = ET.Element("string")
        node.text = value
        return node

    def array(self, children):
        """Добавляет элементы массива в исходном порядке."""
        node = ET.Element("array")
        for value in children:
            ET.SubElement(node, "item").append(value)
        return node

    def table(self, children):
        """Добавляет записи словаря в исходном порядке."""
        node = ET.Element("table")
        node.extend(children)
        return node

    def entry(self, children):
        """Записывает имя ключа в атрибут name."""
        name, value = children
        node = ET.Element("entry", name=str(name))
        node.append(value)
        return node


def syntax_error(source, error):
    """Формирует сообщение с позицией и фрагментом исходного текста."""
    if isinstance(error, UnexpectedToken) and error.token.type == "$END":
        line = source.count("\n") + 1
        column = len(source.rsplit("\n", 1)[-1]) + 1
        context = "\nНеожиданный конец файла."
    else:
        line, column = error.line, error.column
        context = "\n" + error.get_context(source).rstrip()
    return ConfigurationError(
        f"Синтаксическая ошибка. Строка {line}, столбец {column}.{context}"
    )


def translate(source):
    """Преобразует исходный текст в XML с объявлением UTF-8."""
    try:
        root = XmlBuilder().transform(PARSER.parse(source))
        ET.indent(root, space="  ")
        xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    except UnexpectedInput as error:
        raise syntax_error(source, error) from None
    except VisitError as error:
        if isinstance(error.orig_exc, ConfigurationError):
            raise error.orig_exc from None
        if isinstance(error.orig_exc, RecursionError):
            raise ConfigurationError(DEPTH_ERROR) from None
        raise
    except RecursionError:
        raise ConfigurationError(DEPTH_ERROR) from None
    return xml + b"\n"
