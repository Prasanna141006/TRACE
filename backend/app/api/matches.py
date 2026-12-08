from fastapi import APIRouter, HTTPException, Request, Response

from app.api.auth import CurrentUser
from app.api.reports import PRIVATE_HEADERS, report_database
from app.models.firestore import DocumentId
from app.models.matching import MatchAnalysisResult, MatchView
from app.services.gemini_analysis import GeminiUnavailable
from app.services.matches import ReportResolved, analyse_matches, get_match_view, list_match_views

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.post("/analyse/{report_id}", response_model=MatchAnalysisResult)
def analyse(request: Request, response: Response, user: CurrentUser, report_id: DocumentId) -> MatchAnalysisResult:
    response.headers.update(PRIVATE_HEADERS)
    try:
        with report_database(request) as db:
            return analyse_matches(db, user, report_id, request.app.state.gemini, request.app.state.report_photos)
    except GeminiUnavailable as error:
        raise HTTPException(503, str(error)) from None
    except ReportResolved:
        raise HTTPException(409, "Reopen this report before looking for matches.") from None


@router.get("", response_model=list[MatchView])
def list_matches(
    request: Request, response: Response, user: CurrentUser, report_id: DocumentId | None = None,
) -> list[MatchView]:
    response.headers.update(PRIVATE_HEADERS)
    with report_database(request) as db:
        return list_match_views(db, user, report_id)


@router.get("/{match_id}", response_model=MatchView)
def match_details(request: Request, response: Response, user: CurrentUser, match_id: DocumentId) -> MatchView:
    response.headers.update(PRIVATE_HEADERS)
    with report_database(request) as db:
        return get_match_view(db, user, match_id)
