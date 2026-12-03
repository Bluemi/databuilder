from typing import List, Tuple, Callable, Type, Any
import readline

from sqlmodel.main import FieldInfo

readline.parse_and_bind("tab: complete")  # Enables tab completion and marks readline as used


class TypeLoader:
    def __init__(self, type_matcher: List[Tuple[Callable[[Type], bool], Callable[[str, FieldInfo], Any]]]):
        self.type_matcher = type_matcher

    def match(self, annotation) -> Callable[[str, FieldInfo], Any] | None:
        for matcher, loader in self.type_matcher:
            if matcher(annotation):
                return loader
        return None

