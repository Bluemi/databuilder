#!/usr/bin/env python3
from typing import Optional

from sqlmodel import Field, JSON, Column, SQLModel

from databuilder import build_with_tui, MultiLangStr


"""
class User(DataModel):
    # id: Optional[int] = Field(default=None, primary_key=True)
    name: str
"""


class Event(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    title: str = Field()
    desc: MultiLangStr = Field(sa_column=Column(MultiLangStr.as_mutable(JSON)))
    price: int | None

    # user: User


def main():
    event = build_with_tui(Event)
    print(event)


if __name__ == '__main__':
    main()
