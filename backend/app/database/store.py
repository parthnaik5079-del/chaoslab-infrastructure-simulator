"""Local SQLAlchemy document tables, with indexed run ownership."""
import os, json, uuid
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import create_engine, String, Text, DateTime, select, delete
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session

class Base(DeclarativeBase): pass
class Record(Base):
    __tablename__="records"
    id: Mapped[str]=mapped_column(String(64),primary_key=True)
    category: Mapped[str]=mapped_column(String(32),index=True)
    created: Mapped[datetime]=mapped_column(DateTime(timezone=True))
    body: Mapped[str]=mapped_column(Text)

path=Path(os.getenv("CHAOSLAB_DB","chaoslab.sqlite3")).resolve()
engine=create_engine("sqlite:///"+path.as_posix(),connect_args={"check_same_thread":False})
Base.metadata.create_all(engine)
def save(category,body,id=None):
    id=id or str(uuid.uuid4())
    with Session(engine) as s:
        row=s.get(Record,id)
        if row:
            row.body=json.dumps(body)
        else:
            s.add(Record(id=id,category=category,created=datetime.now(timezone.utc),body=json.dumps(body)))
        s.commit()
    return id
def get(category,id):
    with Session(engine) as s:
        r=s.get(Record,id)
        if not r or r.category!=category: raise KeyError(id)
        return dict(id=r.id,created=r.created.isoformat(),**json.loads(r.body))
def listing(category):
    with Session(engine) as s:
        return [dict(id=r.id,created=r.created.isoformat(),**json.loads(r.body)) for r in s.scalars(select(Record).where(Record.category==category).order_by(Record.created.desc()))]
def remove(category,id):
    with Session(engine) as s:
        r=s.get(Record,id)
        if not r or r.category!=category: raise KeyError(id)
        s.delete(r); s.commit()

