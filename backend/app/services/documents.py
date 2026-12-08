from google.cloud.firestore_v1 import Client
from pydantic import TypeAdapter

from app.core.firebase import FIRESTORE_RPC
from app.models.auth import AuthenticatedUser
from app.models.firestore import DocumentId, OwnedDocument

document_id_adapter = TypeAdapter(DocumentId)


def read_owned[Record: OwnedDocument](
    db: Client, user: AuthenticatedUser, collection: str, record_id: str, schema: type[Record]
) -> Record | None:
    record_id = document_id_adapter.validate_python(record_id)
    data = db.collection(collection).document(record_id).get(**FIRESTORE_RPC).to_dict()
    if data is None or data.get("owner_uid") != user.uid:
        return None
    return schema.model_validate({**data, "id": record_id})
