from typing import Dict, Callable, Any

import questionary
from pydantic import BaseModel
from sqlmodel.main import FieldInfo
from sqlalchemy.orm import RelationshipProperty

from .tui import create_tui_type_loader, TypeLoader
from .build import load_field, is_primary_key


def edit(
        instance: BaseModel,
        type_loader: TypeLoader | None = None,
        loaders: Dict[str, Callable[[str, FieldInfo | RelationshipProperty], Any]] | None = None,
        parent_field_name: str = ''
):
    if type_loader is None:
        type_loader = create_tui_type_loader()
    loaders = loaders or {}

    possible_fields = [n for n, f in instance.model_fields.items() if not is_primary_key(f)] + [questionary.Choice("Finish", value='__done__')]

    while True:
        choice = questionary.select(
            "Which field to edit?",
            choices=list(possible_fields),
            default=next(iter(possible_fields))
        ).ask()

        if choice == '__done__':
            return

        field = instance.model_fields[choice]
        name = choice

        fn = f'{parent_field_name}.{name}' if parent_field_name else name
        value = load_field(fn, field, type_loader, loaders.get(fn), loaders)
        if value is not None:
            setattr(instance, name, value)
