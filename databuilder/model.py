from typing import Callable, Any, Dict

from pydantic import BaseModel
from pydantic_core import PydanticUndefined
from sqlmodel.main import FieldInfo
from sqlalchemy import inspect

from .type_loader import TypeLoader
from .tui_builder import create_tui_type_loader


def build_with_tui[T: BaseModel](
        cls: type[T],
        type_loader: TypeLoader | None = None,
        loaders: Dict[str, Callable[[], Any]] | None = None,
        parent_field_name: str = ''
) -> T:
    if type_loader is None:
        type_loader = create_tui_type_loader()
    loaders = loaders or {}
    data = {}

    # fill in fields
    for name, field in cls.model_fields.items():
        fn = f'{parent_field_name}.{name}' if parent_field_name else name
        value = _load_field(fn, field, type_loader, loaders.get(fn), loaders)
        if value is not None:
            data[name] = value

    # fill in relationships
    mapper = inspect(cls)
    for name, rel_prop in mapper.relationships.items():
        fn = f'{parent_field_name}.{name}' if parent_field_name else name
        value = build_with_tui(rel_prop.mapper.class_, type_loader=type_loader, loaders=loaders, parent_field_name=fn)
        if value is not None:
            data[name] = value

    return cls(**data)


def _load_field(field_name: str, field_info: FieldInfo, type_loader: TypeLoader, loader: Callable[[], Any] | None,
                loaders: Dict[str, Callable[[], Any]]):
    if loader is not None:
        return loader()
    if _is_primary_key(field_info):
        return None

    if field_info.default != PydanticUndefined:
        return field_info.default
    if field_info.default_factory:
        return field_info.default_factory()

    loader = type_loader.match(field_info.annotation)
    if loader is not None:
        return loader(field_name, field_info)

    if isinstance(field_info.annotation, type) and issubclass(field_info.annotation, BaseModel):
        return build_with_tui(field_info.annotation, type_loader, loaders, field_name)

    raise ValueError(
        f"Cannot load field {field_name} with annotation {"None" if field_info.annotation is None else field_info.annotation.__name__}"
    )


def _is_primary_key(field_info: FieldInfo) -> bool:
    return getattr(field_info, "primary_key", False) is True
