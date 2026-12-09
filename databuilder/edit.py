from typing import Dict, Callable, Any, Literal

import questionary
from pydantic import BaseModel
from sqlalchemy import inspect
from sqlmodel.main import FieldInfo
from sqlalchemy.orm import RelationshipProperty

from .tui import create_tui_type_loader, TypeLoader
from .build import load_field, is_primary_key, load_relationship


class _FieldWrap:
    def __init__(self, name: str, kind: Literal['Field', 'Relationship']):
        self.name = name
        self.kind = kind


def edit(
        instance: BaseModel,
        type_loader: TypeLoader | None = None,
        loaders: Dict[str, Callable[[str, FieldInfo | RelationshipProperty], Any]] | None = None,
        parent_field_name: str = ''
):
    if type_loader is None:
        type_loader = create_tui_type_loader()
    loaders = loaders or {}

    possible_fields = []
    for n, f in instance.model_fields.items():
        if not is_primary_key(f):
            possible_fields.append(
                questionary.Choice(n, value=_FieldWrap(n, 'Field'), description=getattr(instance, n, ''))
            )

    mapper = inspect(type(instance))
    for rel in mapper.relationships:
        possible_fields.append(
            questionary.Choice(
                rel.key,
                value=_FieldWrap(rel.key, 'Relationship'),
                description=getattr(instance, rel.key, ''))
        )

    possible_fields.append(questionary.Choice("Finish", value='__done__', shortcut_key='f'))

    while True:
        choice = questionary.select(
            "Which field to edit?",
            choices=list(possible_fields),
            default=next(iter(possible_fields)),
            use_shortcuts=True
        ).ask()

        if isinstance(choice, str) and choice == '__done__':
            return

        if isinstance(choice, _FieldWrap):
            field_name = choice.name
            if choice.kind == 'Field':
                field = instance.model_fields[field_name]

                fn = f'{parent_field_name}.{field_name}' if parent_field_name else field_name
                value = load_field(fn, field, type_loader, loaders.get(fn), loaders)
                if value is not None:
                    setattr(instance, field_name, value)

            if choice.kind == 'Relationship':
                mapper = inspect(type(instance))
                rel_prop = mapper.relationships[field_name]

                fn = f'{parent_field_name}.{field_name}' if parent_field_name else field_name

                if rel_prop.uselist:
                    value = load_relationship(
                        fn, rel_prop.mapper.class_, rel_prop, type_loader, loaders.get(fn), loaders
                    )
                    if value is not None:
                        setattr(instance, field_name, value)
