from typing import List, Tuple, Callable, Type, Any, Protocol
import readline

from sqlmodel.main import FieldInfo

readline.parse_and_bind("tab: complete")  # Enables tab completion and marks readline as used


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

