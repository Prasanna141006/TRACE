import logging
from typing import Annotated

from anyio import fail_after, to_thread
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth, exceptions
from google.auth.exceptions import DefaultCredentialsError, GoogleAuthError
from pydantic import ValidationError
from requests import RequestException

from app.models.auth import AuthenticatedUser
from app.core.http import request_stage
from app.models.system import ErrorResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["account"])
bearer = HTTPBearer(auto_error=False)
AUTH_REQUEST_TIMEOUT = 7


def _verify_token(request: Request, token: str) -> dict:
    firebase = request.app.state.firebase
    with request_stage(request, "firebase_auth.credentials"):
        firebase.ensure_local_adc()
    with request_stage(request, "firebase_auth.verify"):
        return auth.verify_id_token(token, app=firebase.app, check_revoked=True)


async def require_user(
    request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> AuthenticatedUser:
    if not credentials or len(credentials.credentials) > 8192:
        raise HTTPException(401, "Sign in to continue.", headers={"WWW-Authenticate": "Bearer"})

    if not request.app.state.settings.firebase_project_id:
        raise HTTPException(503, "Firebase authentication is unavailable.")

    try:
        with request_stage(request, "firebase_auth.request"):
            with fail_after(AUTH_REQUEST_TIMEOUT):
                token = await to_thread.run_sync(_verify_token, request, credentials.credentials, abandon_on_cancel=True)
        return AuthenticatedUser(uid=token.get("uid"))
    except DefaultCredentialsError:
        logger.warning("Firebase Admin credentials unavailable", extra={"request_id": request.state.request_id})
        raise HTTPException(503, "Firebase Admin credentials are unavailable. Configure Application Default Credentials on the backend.") from None
    except TimeoutError:
        logger.warning("Firebase Auth deadline exceeded", extra={"request_id": request.state.request_id})
        raise HTTPException(504, "Firebase Admin authentication timed out. Check backend credentials and Google connectivity.") from None
    except exceptions.PermissionDeniedError:
        logger.warning("Firebase Admin account-status check denied", extra={"request_id": request.state.request_id})
        raise HTTPException(503, "The backend service account lacks permission to check Firebase account status.") from None
    except auth.CertificateFetchError:
        logger.warning("Firebase token certificates unavailable")
        raise HTTPException(503, "Firebase authentication is temporarily unavailable.") from None
    except (
        ValueError, ValidationError, auth.InvalidIdTokenError, auth.ExpiredIdTokenError,
        auth.RevokedIdTokenError, auth.UserDisabledError, auth.UserNotFoundError,
    ):
        raise HTTPException(
            401, "Your session is invalid or expired. Sign in again.",
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
        ) from None
    except (exceptions.FirebaseError, GoogleAuthError, RequestException) as error:
        logger.warning("Firebase verification unavailable (%s)", type(error).__name__)
        raise HTTPException(503, "Firebase authentication is temporarily unavailable.") from None


CurrentUser = Annotated[AuthenticatedUser, Depends(require_user)]


@router.get("/api/me", response_model=AuthenticatedUser,
            responses={401: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def get_me(user: CurrentUser, response: Response) -> AuthenticatedUser:
    response.headers["Cache-Control"] = "no-store"
    return user
