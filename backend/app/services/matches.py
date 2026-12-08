from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256

from google.cloud.firestore_v1 import Client
from google.cloud.firestore_v1.base_document import DocumentSnapshot
from google.cloud.firestore_v1.base_query import FieldFilter

from app.core.firebase import FIRESTORE_RPC
from app.models.auth import AuthenticatedUser
from app.models.firestore import Match
from app.models.matching import CandidatePreview, MatchAnalysisResult, MatchView, ReportAnalysis, StoredMatch
from app.models.reporting import StoredReport
from app.services.documents import read_owned
from app.services.gemini_analysis import GeminiAnalysis
from app.services.match_scoring import eligible_pair, rank_pair, shortlist_score
from app.services.report_photos import PhotoStorage, PhotoStorageUnavailable
from app.services.reports import REPORTS, ReportNotFound, get_report_detail, photo_key

MATCHES = "matches"
SCAN_LIMIT = 40
ANALYSIS_LIMIT = 3
LIST_LIMIT = 75


class ReportResolved(ValueError):
    pass


def get_match(db: Client, user: AuthenticatedUser, record_id: str) -> Match | None:
    return read_owned(db, user, MATCHES, record_id, Match)


def _owner_matches(db: Client, user: AuthenticatedUser, report_id: str | None = None) -> list[StoredMatch]:
    query = db.collection(MATCHES).where(filter=FieldFilter("owner_uid", "==", user.uid))
    if report_id is not None:
        query = query.where(filter=FieldFilter("report_id", "==", report_id))
    matches = []
    for snapshot in query.limit(LIST_LIMIT).stream(**FIRESTORE_RPC):
        data = snapshot.to_dict()
        if data and data.get("owner_uid") == user.uid and "candidate_report_id" in data:
            matches.append(StoredMatch.model_validate({**data, "id": snapshot.id}))
    return matches


def _read_report(snapshot: DocumentSnapshot) -> StoredReport | None:
    data = snapshot.to_dict()
    if not data or data.get("status") != "open":
        return None
    return StoredReport.model_validate({**data, "id": snapshot.id})


def _shortlist(db: Client, source: StoredReport) -> list[StoredReport]:
    opposite = "found" if source.kind == "lost" else "lost"
    query = (
        db.collection(REPORTS)
        .where(filter=FieldFilter("kind", "==", opposite))
        .where(filter=FieldFilter("status", "==", "open"))
        .where(filter=FieldFilter("location.station_id", "==", source.location.station_id))
        .limit(SCAN_LIMIT)
    )
    candidates: dict[str, StoredReport] = {}
    for snapshot in query.stream(**FIRESTORE_RPC):
        candidate = _read_report(snapshot)
        if candidate and eligible_pair(source, candidate):
            candidates[candidate.id] = candidate
    return sorted(candidates.values(), key=lambda item: (-shortlist_score(source, item), item.id))[:ANALYSIS_LIMIT]


def _views(db: Client, user: AuthenticatedUser, matches: Iterable[StoredMatch]) -> list[MatchView]:
    owned = [match for match in matches if match.owner_uid == user.uid]
    ids = {id for match in owned for id in (match.report_id, match.candidate_report_id)}
    if not ids:
        return []
    reports = db.collection(REPORTS)
    snapshots = db.get_all([reports.document(id) for id in ids], **FIRESTORE_RPC)
    current = {snapshot.id: _read_report(snapshot) for snapshot in snapshots}
    views = []
    seen_pairs: set[frozenset[str]] = set()
    for match in sorted(owned, key=lambda item: (-item.score, item.id)):
        source, candidate = current.get(match.report_id), current.get(match.candidate_report_id)
        if not source or not candidate or source.owner_uid != user.uid or not eligible_pair(source, candidate):
            continue
        pair = frozenset((source.id, candidate.id))
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        preview = CandidatePreview(
            kind=candidate.kind, category=candidate.category,
            station_id=candidate.location.station_id, level=candidate.location.level,
            owned=candidate.owner_uid == user.uid,
        )
        views.append(MatchView(
            **match.model_dump(exclude={"owner_uid", "created_at"}),
            report_title=source.title, candidate=preview,
        ))
    return views


def list_match_views(db: Client, user: AuthenticatedUser, report_id: str | None) -> list[MatchView]:
    if report_id is not None:
        get_report_detail(db, user, report_id)
    return _views(db, user, _owner_matches(db, user, report_id))


def get_match_view(db: Client, user: AuthenticatedUser, match_id: str) -> MatchView:
    data = db.collection(MATCHES).document(match_id).get(**FIRESTORE_RPC).to_dict()
    if not data or data.get("owner_uid") != user.uid or "candidate_report_id" not in data:
        raise ReportNotFound
    match = StoredMatch.model_validate({**data, "id": match_id})
    views = _views(db, user, [match])
    if not views:
        raise ReportNotFound
    return views[0]


def _analyse_item(gemini: GeminiAnalysis, photos: PhotoStorage, report: StoredReport) -> ReportAnalysis:
    photo = None
    if report.has_photo and photos.enabled:
        try:
            photo = photos.read(photo_key(report.id, report.submission_hash))
        except PhotoStorageUnavailable:
            # Continue with real Gemini text analysis and disclose the missing photo evidence.
            pass
    return gemini.analyse(report, photo)


def analyse_matches(
    db: Client, user: AuthenticatedUser, report_id: str, gemini: GeminiAnalysis, photos: PhotoStorage,
) -> MatchAnalysisResult:
    source = get_report_detail(db, user, report_id)
    if source.status != "open":
        raise ReportResolved
    gemini.ensure_configured()
    candidates = _shortlist(db, source)
    with ThreadPoolExecutor(max_workers=ANALYSIS_LIMIT + 1) as pool:
        jobs = [pool.submit(_analyse_item, gemini, photos, item) for item in (source, *candidates)]
        analysis, *candidate_analyses = [job.result() for job in jobs]

    # Keep the previous results intact if any analysis failed or the source was resolved while waiting.
    if get_report_detail(db, user, report_id).status != "open":
        raise ReportResolved
    old = {match.id: match for match in _owner_matches(db, user, report_id)}
    now = datetime.now(timezone.utc)
    ranked: list[StoredMatch] = []
    for candidate, candidate_analysis in zip(candidates, candidate_analyses, strict=True):
        rank = rank_pair(source, candidate, analysis, candidate_analysis)
        if rank is None:
            continue
        match_id = sha256(f"{user.uid}\0{source.id}\0{candidate.id}".encode()).hexdigest()
        ranked.append(StoredMatch(
            id=match_id, owner_uid=user.uid, created_at=old[match_id].created_at if match_id in old else now,
            report_id=source.id, candidate_report_id=candidate.id, **rank.model_dump(),
        ))
    views = _views(db, user, ranked)
    valid_ids = {view.id for view in views}
    matches = db.collection(MATCHES)
    if valid_ids or old:
        batch = db.batch()
        for match in ranked:
            if match.id in valid_ids:
                batch.set(matches.document(match.id), match.model_dump(exclude={"id"}))
        for stale in old.keys() - valid_ids:
            batch.delete(matches.document(stale))
        batch.commit(**FIRESTORE_RPC)
    return MatchAnalysisResult(analysis=analysis, matches=views)
