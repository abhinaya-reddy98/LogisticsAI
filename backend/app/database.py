"""MySQL connection, automatic database creation and table initialisation."""
import logging
import re

import pymysql
from sqlalchemy import URL, create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

log = logging.getLogger("logisticsai.db")


class Base(DeclarativeBase):
    pass


_db_url = URL.create(  # URL.create safely handles special characters in the password
    "mysql+pymysql",
    username=settings.MYSQL_USER,
    password=settings.MYSQL_PASSWORD or None,
    host=settings.MYSQL_HOST,
    port=settings.MYSQL_PORT,
    database=settings.MYSQL_DATABASE,
    query={"charset": "utf8mb4"},
)
engine = create_engine(_db_url, pool_pre_ping=True, pool_recycle=1800)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_database_if_missing() -> None:
    name = settings.MYSQL_DATABASE
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", name):
        raise RuntimeError("MYSQL_DATABASE may only contain letters, digits and underscores.")
    try:
        conn = pymysql.connect(
            host=settings.MYSQL_HOST,
            port=settings.MYSQL_PORT,
            user=settings.MYSQL_USER,
            password=settings.MYSQL_PASSWORD,
            connect_timeout=8,
        )
    except pymysql.err.OperationalError as exc:
        raise RuntimeError(
            f"Cannot connect to MySQL at {settings.MYSQL_HOST}:{settings.MYSQL_PORT} as "
            f"'{settings.MYSQL_USER}' ({exc.args[-1] if exc.args else exc}).\n"
            "Check that the MySQL service is running and that MYSQL_HOST, MYSQL_PORT, "
            "MYSQL_USER and MYSQL_PASSWORD in backend/.env are correct."
        ) from exc
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.commit()
    except pymysql.err.MySQLError as exc:
        raise RuntimeError(
            f"Could not create database '{name}': {exc}. Create it manually "
            f"(CREATE DATABASE {name};) or use a MySQL user with CREATE privilege."
        ) from exc
    finally:
        conn.close()


def init_db(seed: bool | None = None) -> None:
    """Create database + tables (idempotent) and optionally insert demo data."""
    from . import models  # noqa: F401  (register tables)
    from .seed import seed_demo_data

    create_database_if_missing()
    try:
        Base.metadata.create_all(bind=engine)
    except OperationalError as exc:
        raise RuntimeError(f"Database initialisation failed: {exc.orig}") from exc
    if settings.SEED_DEMO_DATA if seed is None else seed:
        with SessionLocal() as db:
            seed_demo_data(db)
    log.info("Database ready: %s", settings.MYSQL_DATABASE)
