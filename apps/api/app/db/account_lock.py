from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.account import AdminBootstrapLock


def lock_account_writes(db: Session) -> None:
    """Serialize account changes, session issuance and authenticated chat writes."""
    lock = db.execute(update(AdminBootstrapLock).values(id=1).where(AdminBootstrapLock.id == 1))
    if lock.rowcount != 1:
        raise RuntimeError("Account write lock is missing")
