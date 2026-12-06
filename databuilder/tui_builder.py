import types
from datetime import datetime
from typing import Any, Union, get_origin, get_args, Type, Callable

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
        choices = [questionary.Choice(lang, checked=True) for lang in langs]
        if allow_custom:
            choices.append(questionary.Choice("Add custom language...", value="__custom__"))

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


def _is_union_type(annotation: Type) -> bool:
    return get_origin(annotation) in (Union, types.UnionType)


def _get_union_types(annotation) -> list[type] | None:
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        return list(get_args(annotation))
    return None
