from google.cloud.firestore_v1 import Client

from app.models.auth import AuthenticatedUser
from app.models.firestore import Notification
from app.services.documents import read_owned


def get_notification(db: Client, user: AuthenticatedUser, record_id: str) -> Notification | None:
    return read_owned(db, user, "notifications", record_id, Notification)
