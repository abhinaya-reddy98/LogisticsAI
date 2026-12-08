"""Initialise the database manually.

  python -m scripts.init_db            create database + tables (+ demo data if empty)
  python -m scripts.init_db --reset    DROP all tables first, then recreate and re-seed
"""
import sys

from app.config import settings
from app.database import Base, engine, init_db


def main() -> int:
    try:
        if "--reset" in sys.argv:
            from app import models  # noqa: F401
            from app.database import create_database_if_missing
            create_database_if_missing()
            answer = input(f"This DELETES all data in '{settings.MYSQL_DATABASE}'. Type YES to continue: ")
            if answer.strip() != "YES":
                print("Cancelled.")
                return 1
            Base.metadata.drop_all(bind=engine)
        init_db()
    except RuntimeError as exc:
        print(f"\nERROR: {exc}")
        return 1
    print(f"Database '{settings.MYSQL_DATABASE}' is ready.")
    if settings.SEED_DEMO_DATA:
        print("Demo login: demo@logisticsai.com / Demo@12345")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
