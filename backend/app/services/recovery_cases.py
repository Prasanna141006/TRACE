from google.cloud.firestore_v1 import Client

from app.models.auth import AuthenticatedUser
from app.models.firestore import RecoveryCase
from app.services.documents import read_owned


def get_recovery_case(db: Client, user: AuthenticatedUser, record_id: str) -> RecoveryCase | None:
    return read_owned(db, user, "recoveryCases", record_id, RecoveryCase)
