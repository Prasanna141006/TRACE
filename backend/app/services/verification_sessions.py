from google.cloud.firestore_v1 import Client

from app.models.auth import AuthenticatedUser
from app.models.firestore import VerificationSession
from app.services.documents import read_owned


def get_verification_session(db: Client, user: AuthenticatedUser, record_id: str) -> VerificationSession | None:
    return read_owned(db, user, "verificationSessions", record_id, VerificationSession)
