from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

from app.models.auth import UserId

DocumentId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,128}$")]


class UserProfile(BaseModel):
    uid: UserId
    created_at: AwareDatetime


class OwnedDocument(BaseModel):
    id: DocumentId
    owner_uid: UserId
    created_at: AwareDatetime


class Report(OwnedDocument):
    kind: Literal["lost", "found"]
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Match(OwnedDocument):
    report_id: DocumentId
    score: Annotated[float, Field(ge=0, le=1)]


class VerificationSession(OwnedDocument):
    report_id: DocumentId
    expires_at: AwareDatetime


class RecoveryCase(OwnedDocument):
    report_id: DocumentId
    status: Literal["open", "resolved", "closed"]


class Message(OwnedDocument):
    recovery_case_id: DocumentId
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Notification(OwnedDocument):
    summary: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
    read_at: AwareDatetime | None = None
