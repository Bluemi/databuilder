#!/usr/bin/env python3
from typing import Optional

from sqlmodel import Field

from databuilder import DataModel


class User(DataModel):
    id: Optional[int] = Field(default=None, primary_key=True)

    name: str


class Event(DataModel):
    id: Optional[int] = Field(default=None, primary_key=True)

    title: str = Field(default_factory=str)
    desc: str
    price: int | None
    # rating: float | int

    user: User


def main():
    event = Event.build()
    print(event)


if __name__ == '__main__':
    main()
