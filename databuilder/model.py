from typing import Callable, Any, Dict
import inspect as pinspect

import questionary
from pydantic import BaseModel
from pydantic_core import PydanticUndefined
from sqlalchemy.orm import RelationshipProperty
from sqlmodel.main import FieldInfo
from sqlalchemy import inspect

from .type_loader import TypeLoader
from .tui_builder import create_tui_type_loader


def build_with_tui[T: BaseModel](
        cls: type[T],
        type_loader: TypeLoader | None = None,
        loaders: Dict[str, Callable[[str, FieldInfo | RelationshipProperty], Any]] | None = None,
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

    result_instance = cls(**data)

    # fill in relationships
    for name, rel_prop in inspect(cls).relationships.items():
        rel_prop: RelationshipProperty
        fn = f'{parent_field_name}.{name}' if parent_field_name else name
        back_populate_key = f'{fn}.{rel_prop.back_populates}'
        new_loaders = loaders.copy()
        new_loaders[back_populate_key] = lambda _a, _b: result_instance
        if rel_prop.uselist:
            instances = []
            something_or_more = 'something'
            while True:
                add_more = questionary.confirm(f'Add {something_or_more} to {fn}?', auto_enter=True).ask()
                if not add_more:
                    break
                instances.append(_load_relationship(
                    fn, rel_prop.mapper.class_, rel_prop, type_loader, new_loaders.get(fn), new_loaders
                ))
                something_or_more = 'more'
            setattr(result_instance, name, instances)
        else:
            instance = _load_relationship(fn, rel_prop.mapper.class_, rel_prop, type_loader, new_loaders.get(fn),
                                          new_loaders)
            setattr(result_instance, name, instance)

    return result_instance


def _load_relationship(
        field_name: str, cls: type[BaseModel],
        rel_prop: RelationshipProperty,
        type_loader: TypeLoader | None,
        loader: Callable[[str, FieldInfo | RelationshipProperty], Any] | None,
        loaders: Dict[str, Callable[[str, FieldInfo | RelationshipProperty], Any]]
):
    if loader is not None:
        return loader(field_name, rel_prop)
    return build_with_tui(cls, type_loader=type_loader, loaders=loaders, parent_field_name=field_name)


def _load_field(field_name: str, field_info: FieldInfo, type_loader: TypeLoader,
                loader: Callable[[str, FieldInfo | RelationshipProperty], Any] | None,
                loaders: Dict[str, Callable[[str, FieldInfo | RelationshipProperty], Any]]):
    if loader is not None:
        return loader(field_name, field_info)
    if _is_primary_key(field_info):
        return None

    if field_info.default != PydanticUndefined:
        return field_info.default
    if field_info.default_factory:
        if len(pinspect.signature(field_info.default_factory).parameters) == 2:
            # noinspection argument-list,bad-argument-type
            return field_info.default_factory(field_name, field_info)
        else:
            return field_info.default_factory()

    loader = type_loader.match(field_info.annotation)
    if loader is not None:
        return loader(field_name, field_info)

    if isinstance(field_info.annotation, type) and issubclass(field_info.annotation, BaseModel):
        return build_with_tui(field_info.annotation, type_loader, loaders, field_name)

    raise ValueError(
        f'Cannot load field {field_name} with annotation {"None" if field_info.annotation is None else field_info.annotation.__name__}'
    )


def _is_primary_key(field_info: FieldInfo) -> bool:
    return getattr(field_info, "primary_key", False) is True
