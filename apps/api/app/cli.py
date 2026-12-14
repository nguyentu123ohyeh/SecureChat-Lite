import argparse
import sys
import warnings
from getpass import GetPassWarning, getpass

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_password
from app.db.account_lock import lock_account_writes
from app.db.session import build_engine
from app.models.account import User
from app.schemas.auth import USERNAME, normalize_username


def bootstrap_admin(db: Session, username: str, display_name: str, password: str) -> bool:
    lock_account_writes(db)
    if db.scalar(select(User.id).where(User.role == "admin").limit(1)) is not None:
        return False

    db.add(User(
        username=username,
        display_name=display_name,
        password_hash=hash_password(password),
        role="admin",
    ))
    db.commit()
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Create the first SecureChat Lite admin.")
    parser.add_argument("command", choices=["bootstrap-admin"])
    parser.add_argument("--username", required=True)
    parser.add_argument("--display-name", required=True)
    args = parser.parse_args()

    username = normalize_username(args.username)
    display_name = args.display_name.strip()
    if not USERNAME.fullmatch(username):
        parser.error("username must be 3-64 characters using letters, digits, '.', '_' or '-'")
    if not 1 <= len(display_name) <= 100:
        parser.error("display name must be 1-100 characters")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            password = getpass("Admin password: ")
            confirmation = getpass("Confirm password: ")
    except (EOFError, KeyboardInterrupt, GetPassWarning):
        print("Password entry requires an interactive terminal.", file=sys.stderr)
        return 1
    if password != confirmation or not 12 <= len(password) <= 1024 or not password.strip():
        print("Use a matching password of 12-1024 characters.", file=sys.stderr)
        return 1

    engine = build_engine(Settings())
    try:
        with Session(engine) as db:
            if not bootstrap_admin(db, username, display_name, password):
                print("An admin already exists.", file=sys.stderr)
                return 1
    except (SQLAlchemyError, RuntimeError):
        print("Could not create admin. Check migrations, database settings and username.", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    print("First admin created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
