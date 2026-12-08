from typing import Annotated

from pydantic import BaseModel, StringConstraints

UserId = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class AuthenticatedUser(BaseModel):
    uid: UserId
