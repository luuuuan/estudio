from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import settings

database_url = settings.database_url

# O projeto utiliza Psycopg 3 (psycopg[binary]), não psycopg2.
# URLs PostgreSQL sem driver explícito usam psycopg2 por padrão no SQLAlchemy.
if database_url.startswith(("postgres://", "postgresql://")):
    parsed_url = make_url(database_url)
    database_url = parsed_url.set(drivername="postgresql+psycopg").render_as_string(
        hide_password=False
    )

connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
