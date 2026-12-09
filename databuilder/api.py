from typing import Dict, Callable, Any

import questionary
from pydantic import BaseModel
from sqlalchemy import inspect
from sqlalchemy.orm import RelationshipProperty
from sqlmodel.main import FieldInfo

from .tui import TypeLoader, create_tui_type_loader
from .build import load_field, load_relationship


"""
choice 1: What to do with attributes (attribute = field or relationship)
- build each attribute
- choose and edit one of the attributes

choice 2: What to do with list relationships
- Remove an element
- Edit an element
- Add an element

Editing an attribute is building it with a default value.

Allow multiple ways to build / edit a value.
"""


def build[T: BaseModel](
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
        value = load_field(fn, field, type_loader, loaders.get(fn), loaders)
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
                instances.append(load_relationship(
                    fn, rel_prop.mapper.class_, rel_prop, type_loader, new_loaders.get(fn), new_loaders
                ))
                something_or_more = 'more'
            setattr(result_instance, name, instances)
        else:
            instance = load_relationship(fn, rel_prop.mapper.class_, rel_prop, type_loader, new_loaders.get(fn),
                                         new_loaders)
            setattr(result_instance, name, instance)

    return result_instance


def edit(
        instance: BaseModel,
        type_loader: TypeLoader | None = None,
        loaders: Dict[str, Callable[[str, FieldInfo | RelationshipProperty], Any]] | None = None,
        parent_field_name: str = ''
):
    pass
