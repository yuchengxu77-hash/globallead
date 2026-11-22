import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

DATABASE_URL = os.environ.get("DATABASE_URL")


def make_engine():
    if not DATABASE_URL:
        raise RuntimeError("Set DATABASE_URL before starting the API")
    return create_engine(DATABASE_URL, pool_pre_ping=True)


engine = make_engine()


def database():
    with Session(engine) as session:
        yield session
