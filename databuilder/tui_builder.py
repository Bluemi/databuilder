import os
import stat
import types
from datetime import datetime
from pathlib import Path
from typing import Any, Union, get_origin, get_args, Type, Callable

from questionary import Choice
from sqlalchemy.orm import RelationshipProperty
from sqlmodel.main import FieldInfo
import questionary

from .lang import MultiLangStr
from .type_loader import TypeLoader


def create_tui_type_loader() -> TypeLoader:
    type_loader = TypeLoader([
        (lambda t: t == str, lambda field_name, _: input(f'{field_name} > ')),
        (lambda t: t == int, _read_int),
        (lambda t: t == float, _read_float),
        (lambda t: t == datetime, _read_datetime),
        (lambda t: t == MultiLangStr, _create_read_multi_lang_str()),
    ])

    def try_union_types(field_name: str, field_info: FieldInfo) -> Any:
        tps = _get_union_types(field_info.annotation)
        if tps is None:
            raise ValueError(f'Invalid union type: {_format_annotation(field_info)}')
        none_found = False
        for tp in tps:
            if tp == type(None):
                none_found = True
                continue
            res = type_loader.match(tp)
            if res is not None:
                return res(field_name, field_info)
        if none_found:
            return None
        raise ValueError(f'No valid type found for field: {field_name}')

    type_loader.type_matcher.append((_is_union_type, try_union_types))
    return type_loader


def _format_annotation(field_info: FieldInfo) -> str:
    return field_info.annotation.__name__ if field_info.annotation is not None else 'None'


def _read_int(field_name: str, _field_info: FieldInfo) -> int:
    while True:
        try:
            return int(input(f'{field_name} > '))
        except ValueError:
            print('Invalid input, please try again')


def _read_float(field_name: str, _field_info: FieldInfo) -> float:
    while True:
        try:
            return float(input(f'{field_name} > '))
        except ValueError:
            print('Invalid input, please try again')


def _read_datetime(field_name: str, _field_info: FieldInfo) -> datetime:
    while True:
        try:
            return datetime.strptime(input(f'{field_name} > '), '%d.%m.%Y %H:%M')
        except ValueError:
            print('Invalid input, please try again')


def _create_read_multi_lang_str(
        multiline: bool = False, default_languages: list[str] | None = None, allow_custom: bool = True
) -> Callable[[str, FieldInfo], MultiLangStr]:
    def _read_multi_lang_str(field_name: str, _field_info: FieldInfo) -> MultiLangStr:
        langs = default_languages or ["en", "de-informal"]
        choices = [Choice(lang, checked=True) for lang in langs]
        if allow_custom:
            choices.append(Choice("Add custom language...", value="__custom__"))

        selected = questionary.checkbox(
            f'select languages for "{field_name}".',
            choices=choices, pointer='>'
        ).ask()

        if not selected:
            return MultiLangStr()

        languages: list[str] = []
        for item in selected:
            if item == "__custom__":
                raw = questionary.text(
                    "Custom language code(s) (comma-separated, e.g. fr, es):"
                ).ask()
                if raw:
                    languages.extend(lang.strip() for lang in raw.split(",") if lang.strip())
            else:
                languages.append(item)

        result = MultiLangStr()
        for lang in dict.fromkeys(languages):
            value = questionary.text(f"{field_name} [{lang}]:", multiline=multiline).ask()
            if value is None:
                break
            result[lang] = value

        return result

    return _read_multi_lang_str


def multi_lang_str_from_dir(path: Path) -> Callable[[str, FieldInfo | RelationshipProperty], MultiLangStr]:
    def _multi_lang_str_from_dir(_name: str, _field_info: FieldInfo | RelationshipProperty) -> MultiLangStr:
        return MultiLangStr({
            file.stem: file.read_text(encoding="utf-8")
            for file in path.iterdir()
            if file.is_file()
        })
    return _multi_lang_str_from_dir


def is_hidden(path: Path) -> bool:
    if path.name.startswith("."):
        return True
    if os.name == "nt":
        try:
            attrs = os.stat(path).st_file_attributes
            return bool(attrs & stat.FILE_ATTRIBUTE_HIDDEN)
        except OSError:
            return False
    return False


def multi_lang_str_from_options_dir(
        options_directory: Path | str | None = None, show_hidden: bool = False
) -> Callable[[str, FieldInfo | RelationshipProperty], MultiLangStr]:
    def _show_file(p: str) -> bool:
        p = Path(p)
        return not is_hidden(p) or show_hidden

    def _multi_lang_str_from_options_dir(field_name: str, field_info: FieldInfo | RelationshipProperty) -> MultiLangStr:
        nonlocal options_directory
        if not options_directory:
            options_directory = questionary.path(f'Where to read options for "{field_name}"', file_filter=_show_file).ask()
        options_directory = Path(options_directory)
        lang_dirs = [p for p in options_directory.iterdir() if p.is_dir()]
        choices = [Choice(str(p), value=p) for p in lang_dirs]
        if not choices:
            raise ValueError(f'No options found for "{field_name}"')
        directory = questionary.select(f'Select {field_name}', choices=choices).ask()
        return multi_lang_str_from_dir(directory)(field_name, field_info)
    return _multi_lang_str_from_options_dir


def _is_union_type(annotation: Type) -> bool:
    return get_origin(annotation) in (Union, types.UnionType)


def _get_union_types(annotation) -> list[type] | None:
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        return list(get_args(annotation))
    return None
