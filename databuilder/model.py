from typing import Callable, Any, Self, Dict

from pydantic_core import PydanticUndefined
from sqlmodel import SQLModel
from sqlmodel.main import FieldInfo

from .type_loader import TypeLoader
from .tui_builder import create_tui_type_loader


class DataModel(SQLModel):
    @classmethod
    def build(cls, type_loader: TypeLoader | None = None, loaders: Dict[str, Callable[[], Any]] | None = None,
              parent_field_name: str = '') -> Self:
        if type_loader is None:
            type_loader = create_tui_type_loader()
        loaders = loaders or {}
        data = {}
        for name, field in cls.model_fields.items():
            fn = f'{parent_field_name}.{name}' if parent_field_name else name
            value = _load_field(fn, field, type_loader, loaders.get(fn), loaders)
            if value is not None:
                data[name] = value
        # noinspection argument-list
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

    if isinstance(field_info.annotation, type) and issubclass(field_info.annotation, DataModel):
        return field_info.annotation.build(type_loader, loaders, field_name)

    raise ValueError(
        f"Cannot load field {field_name} with annotation {"None" if field_info.annotation is None else field_info.annotation.__name__}"
    )


def _is_primary_key(field_info: FieldInfo) -> bool:
    return getattr(field_info, "primary_key", False) is True
