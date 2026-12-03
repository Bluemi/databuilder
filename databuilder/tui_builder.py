import types
from datetime import datetime
from typing import Callable, Any, Union, get_origin, get_args, Type

from sqlmodel.main import FieldInfo

from .type_loader import TypeLoader


def create_tui_type_loader() -> TypeLoader:
    type_loader = TypeLoader([
        (lambda t: t == str, lambda field_name, _: input(f'{field_name} > ')),
        (lambda t: t == int, _read_int),
        (lambda t: t == float, _read_float),
        (lambda t: t == datetime, _read_datetime),
    ])
    def try_union_types(field_name: str, field_info: FieldInfo) -> Any:
        tps = _get_union_types(field_info.annotation)
        if tps is None:
            raise ValueError(f'Invalid union type: {field_info.annotation}')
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


def _is_union_type(annotation: Type) -> bool:
    return get_origin(annotation) in (Union, types.UnionType)


def _get_union_types(annotation) -> list[type] | None:
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        return list(get_args(annotation))
    return None


def _load_by_type(annotation: Type) -> Callable[[], Any] | None:
    # check union types
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        tps = get_args(annotation)
    pass
