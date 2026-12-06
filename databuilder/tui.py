import os
import stat
import types
from datetime import datetime
from pathlib import Path
from typing import Any, Union, get_origin, get_args, Type, Callable, List, Tuple, Protocol

import questionary
from questionary import Choice
from pydantic_core import core_schema
from sqlalchemy.orm import RelationshipProperty
from sqlalchemy.ext.mutable import MutableDict
from sqlmodel.main import FieldInfo


class MultiLangStr(MutableDict):
    def get_lang(self, lang: str, fallback: str = "en") -> str:
        return self.get(lang) or self.get(fallback, "")

    @classmethod
    def __get_pydantic_core_schema__(cls, _source_type: Any, handler: Any):
        return core_schema.no_info_after_validator_function(
            cls, handler(dict[str, str])
        )


class FieldLoader[T](Protocol):
    def __call__(self, field_name: str = ..., field_info: FieldInfo | None = ..., /) -> T:
        pass


type FieldLoaderOpt[T] = FieldLoader[T] | None


class TypeLoader:
    def __init__(self, type_matcher: List[Tuple[Callable[[Type], bool], FieldLoader]]):
        self.type_matcher = type_matcher

    def match(self, annotation) -> FieldLoaderOpt:
        for matcher, loader in self.type_matcher:
            if matcher(annotation):
                return loader
        return None


def create_tui_type_loader() -> TypeLoader:
    type_loader = TypeLoader([
        (lambda t: t == str, read_str()),
        (lambda t: t == int, read_number(dtype=int)),
        (lambda t: t == float, read_number(dtype=float)),
        (lambda t: t == datetime, read_datetime()),
        (lambda t: t == MultiLangStr, read_multi_lang_str()),
    ])

    def try_union_types(field_name: str = '', field_info: FieldInfo | None = None) -> Any:
        if field_info is None:
            return None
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


def type_validator(t: Callable[[str], Any], name: str = '') -> Callable[[str], bool | str]:
    def _validator(s: str) -> bool | str:
        try:
            t(s)
            return True
        except ValueError:
            return f'Please enter a valid {name if name else t.__name__}'
    return _validator


def read_str(allow_empty: bool = False) -> FieldLoader[str]:
    def _read_str(field_name: str = '', _field_info: FieldInfo | None = None) -> str:
        validator = None
        if not allow_empty:
            validator = lambda s: bool(s) or 'This field cannot be empty'
        return questionary.text(f'Enter {field_name}:', validate=validator).ask()
    return _read_str


def read_number(
        min_value: float | None = None, max_value: float | None = None, dtype: type[float] | type[int] = float
) -> FieldLoader[int]:
    def _validate(s) -> bool | str:
        try:
            res = dtype(s)
            if min_value is not None and res >= min_value:
                return 'Value has to be >= ' + str(min_value)
            if max_value is not None and res <= max_value:
                return 'Value has to be <= ' + str(max_value)
            return True
        except ValueError:
            return f'Please enter a valid number'

    def _read_int(field_name: str = '', _field_info: FieldInfo | None = None) -> int:

        return int(questionary.text(f'Enter {field_name}:', validate=_validate).ask())
    return _read_int


DATETIME_FORMAT = '%d.%m.%Y %H:%M'


def read_datetime(create_options: Callable[[], List[datetime]] | None = None) -> FieldLoader[datetime]:
    def _parse_date(s: str) -> datetime:
        return datetime.strptime(s, DATETIME_FORMAT)
    def _read_datetime(field_name: str = '', _field_info: FieldInfo | None = None) -> datetime:
        if create_options:
            options = [Choice(date.strftime(DATETIME_FORMAT), value=date) for date in create_options()]
            options.append(Choice('Custom', value='__custom__', shortcut_key='c'))
            selected = questionary.select(f'Select {field_name}:', choices=options, use_shortcuts=True).ask()
            if selected != '__custom__':
                return selected.astimezone()
        user_input = questionary.text(f'Enter {field_name}:', validate=type_validator(_parse_date, 'date'), instruction='(like 31.12.2025 23:59)').ask()
        return datetime.strptime(user_input, DATETIME_FORMAT).astimezone()
    return _read_datetime


def read_multi_lang_str(
        multiline: bool = False, default_languages: list[str] | None = None, allow_custom: bool = True
) -> FieldLoader[MultiLangStr]:
    def _read_multi_lang_str(field_name: str = '', _field_info: FieldInfo | None = None) -> MultiLangStr:
        langs = default_languages or ["en", "de-informal"]
        choices = [Choice(lang, checked=True) for lang in langs]
        if allow_custom:
            choices.append(Choice("Add custom language...", value="__custom__"))

        selected = questionary.checkbox(
            f'select languages for "{field_name}".',
            choices=choices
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
    def _show_file(p: Path | str) -> bool:
        p = Path(p)
        return not is_hidden(p) or show_hidden

    def _multi_lang_str_from_options_dir(field_name: str, field_info: FieldInfo | RelationshipProperty) -> MultiLangStr:
        nonlocal options_directory
        if not options_directory:
            options_directory = questionary.path(f'Where to read options for "{field_name}"', file_filter=_show_file).ask()
        lang_dirs = [p for p in sorted(Path(options_directory).iterdir()) if p.is_dir()]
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
