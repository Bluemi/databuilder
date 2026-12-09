#!/usr/bin/env python3
from datetime import datetime
from typing import Optional, List

from sqlmodel import Field, JSON, Column, SQLModel, Relationship, create_engine, Session, select

from databuilder import build, edit, MultiLangStr, multi_lang_str_from_options_dir, read_datetime, weekly


class Event(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    title: str = Field()
    desc: MultiLangStr = Field(sa_column=Column(MultiLangStr.as_mutable(JSON)))
    start_date: datetime = Field(default_factory=read_datetime(weekly(('mon', '9:30'), start=-5, end=5)))
    price: int | None

    visitors: List[User] = Relationship(back_populates='event')


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str

    event_id: Optional[int] = Field(default=None, foreign_key='event.id')
    event: Optional[Event] = Relationship(back_populates='visitors')


def main_build():
    engine = create_engine("sqlite:///database.db")
    SQLModel.metadata.create_all(engine)

    event = build(Event, loaders={'desc': multi_lang_str_from_options_dir('testdata/descriptions')})

    with Session(engine) as session:
        session.add(event)
        session.commit()

    with Session(engine) as session:
        events = session.exec(select(Event)).all()
        print(f'found {len(events)} events')
        for ev in events:
            print(ev, ev.visitors)


def main_edit():
    engine = create_engine("sqlite:///database.db")
    SQLModel.metadata.create_all(engine)

    with Session(engine) as session:
        events = session.exec(select(Event)).all()
        if events:
            first_event = events[0]
            edit(first_event)
        else:
            print('no events found')


if __name__ == '__main__':
    main_build()
    # main_edit()
