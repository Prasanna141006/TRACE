from google.cloud.firestore_v1 import Client

from app.models.auth import AuthenticatedUser
from app.models.firestore import UserProfile
from app.services.documents import document_id_adapter


def get_own_profile(db: Client, user: AuthenticatedUser) -> UserProfile | None:
    uid = document_id_adapter.validate_python(user.uid)
    data = db.collection("users").document(uid).get().to_dict()
    if data is None:
        return None
    return UserProfile.model_validate({**data, "uid": uid})
