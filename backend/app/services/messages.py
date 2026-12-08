from google.cloud.firestore_v1 import Client

from app.models.auth import AuthenticatedUser
from app.models.firestore import Message
from app.services.documents import read_owned


def get_message(db: Client, user: AuthenticatedUser, record_id: str) -> Message | None:
    return read_owned(db, user, "messages", record_id, Message)
