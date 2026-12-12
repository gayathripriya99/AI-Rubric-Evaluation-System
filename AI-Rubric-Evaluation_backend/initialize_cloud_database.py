
import os

from database import Base, engine, PG_HOST

# Import models so SQLAlchemy registers all table definitions.
import models  # noqa: F401


def initialize_database():
    host = (PG_HOST or "").strip().lower()

    # Protect the existing local database.
    if host in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError(
            "Blocked: cloud initialization cannot target localhost."
        )

    # Require explicit confirmation.
    if os.getenv("CONFIRM_CLOUD_DB_INITIALIZATION") != "YES":
        raise RuntimeError(
            "Set CONFIRM_CLOUD_DB_INITIALIZATION=YES to proceed."
        )

    Base.metadata.create_all(bind=engine)

    print("Cloud database schema initialization completed.")
    print("Registered tables:")
    for table_name in sorted(Base.metadata.tables):
        print(f" - {table_name}")


if __name__ == "__main__":
    initialize_database()
