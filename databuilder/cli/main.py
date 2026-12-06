#!/usr/bin/env python3
from typing import Optional, List

from sqlmodel import Field, JSON, Column, SQLModel, Relationship

from databuilder import build_with_tui, MultiLangStr


class Event(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    title: str = Field()
    desc: MultiLangStr = Field(sa_column=Column(MultiLangStr.as_mutable(JSON)))
    price: int | None

    visitors: List[User] = Relationship(back_populates='event')


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str

    event_id: Optional[int] = Field(default=None, foreign_key='event.id')
    event: Optional[Event] = Relationship(back_populates='visitors')


def main():
    event = build_with_tui(Event)
    print(event, event.visitors)


if __name__ == '__main__':
    main()
