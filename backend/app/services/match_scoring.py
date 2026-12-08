import re
from collections.abc import Sequence
from statistics import fmean

from app.models.matching import MatchRanking, ReportAnalysis
from app.models.reporting import StoredReport

_STOP_WORDS = {"a", "an", "the", "and", "or", "of", "it", "is", "with", "in", "found", "lost", "item"}


def _words(value: str) -> set[str]:
    return set(re.findall(r"[^\W_]+", value.casefold())) - _STOP_WORDS


def _similarity(left: str | Sequence[str] | None, right: str | Sequence[str] | None) -> float | None:
    a = _words(left if isinstance(left, str) else " ".join(left or ()))
    b = _words(right if isinstance(right, str) else " ".join(right or ()))
    return len(a & b) / len(a | b) if a and b else None


def eligible_pair(source: StoredReport, candidate: StoredReport) -> bool:
    return (
        source.id != candidate.id and source.kind != candidate.kind and
        source.status == candidate.status == "open" and _hours_apart(source, candidate) >= -2
    )


def _hours_apart(source: StoredReport, candidate: StoredReport) -> float:
    lost, found = (source, candidate) if source.kind == "lost" else (candidate, source)
    return (found.occurred_at - lost.occurred_at).total_seconds() / 3600


def _time_score(source: StoredReport, candidate: StoredReport) -> float:
    hours = _hours_apart(source, candidate)
    if hours < 0:
        return 0.4 if hours >= -2 else 0.0
    if hours <= 2:
        return 1.0
    if hours <= 24:
        return 0.8
    if hours <= 72:
        return 0.55
    if hours <= 168:
        return 0.3
    return 0.1


def _location_score(source: StoredReport, candidate: StoredReport) -> float:
    a, b = source.location, candidate.location
    if a.station_id != b.station_id:
        return 0.0
    if a.level == b.level:
        return 1.0 if a.zone == b.zone else 0.7
    return 0.55 if a.zone == b.zone else 0.4


def _description_score(source: StoredReport, candidate: StoredReport) -> float:
    a = f"{source.title} {source.description} {source.distinctive_features}"
    b = f"{candidate.title} {candidate.description} {candidate.distinctive_features}"
    return _similarity(a, b) or 0.0


def shortlist_score(source: StoredReport, candidate: StoredReport) -> float:
    return (
        0.5 * _description_score(source, candidate)
        + 0.25 * (source.category == candidate.category)
        + 0.15 * _time_score(source, candidate)
        + 0.1 * _location_score(source, candidate)
    )


def rank_pair(
    source: StoredReport, candidate: StoredReport, source_analysis: ReportAnalysis, candidate_analysis: ReportAnalysis,
) -> MatchRanking | None:
    if not eligible_pair(source, candidate):
        return None
    a, b = source_analysis.attributes, candidate_analysis.attributes
    visual = {
        "Main colour": _similarity(a.main_colour, b.main_colour),
        "Secondary colours": _similarity(a.secondary_colours, b.secondary_colours),
        "Shape": _similarity(a.shape, b.shape),
        "Material": _similarity(a.material, b.material),
        "Approximate size": _similarity(a.approximate_size, b.approximate_size),
    }
    semantic = {
        "Item category": _similarity(a.category or source.category, b.category or candidate.category),
        "Item subtype": _similarity(a.subtype, b.subtype),
        "Brand": _similarity(a.brand, b.brand),
        "Distinctive features": _similarity(a.distinctive_features, b.distinctive_features),
        "Accessories": _similarity(a.accessories, b.accessories),
        "Markings": _similarity(a.markings, b.markings),
        "Visible item text": _similarity(a.visible_text, b.visible_text),
    }
    appearance = [value for value in visual.values() if value is not None]
    visual_used = source_analysis.image_used and candidate_analysis.image_used and bool(appearance)
    concepts = [value for value in semantic.values() if value is not None]
    if not visual_used:
        concepts.extend(appearance)
    lexical = _description_score(source, candidate)
    description = 0.5 * lexical + 0.5 * (fmean(concepts) if concepts else lexical)
    place, time = _location_score(source, candidate), _time_score(source, candidate)
    score = 0.30 * description + 0.20 * place + 0.15 * time
    score = score + 0.35 * fmean(appearance) if visual_used else score / 0.65
    if score < 0.40 or (description < 0.25 and not (visual_used and fmean(appearance) >= 0.5)):
        return None

    signals = {**semantic, **visual}
    similarities = [label for label, value in signals.items() if value is not None and value >= 0.6]
    conflicts = [label for label, value in signals.items() if value == 0]
    if lexical >= 0.45:
        similarities.append("Description")
    if place >= 0.7:
        similarities.append("Station level or zone")
    if time >= 0.55:
        similarities.append("Time window")
    if _hours_apart(source, candidate) < 0:
        conflicts.append("Found time precedes reported loss")
    high = visual_used and len(appearance) >= 2 and score >= 0.8 and not conflicts
    medium = score >= (0.6 if visual_used else 0.72) and not {"Item category", "Item subtype"}.intersection(conflicts)
    confidence = "high" if high else "medium" if medium else "low"
    reason = (
        "Strongest agreements: " + ", ".join(similarities[:3]).lower() + "."
        if similarities else "Some item and context details overlap."
    )
    evidence = (
        "Appearance extracted from both photos contributed to this ranking."
        if visual_used else "Comparable photo evidence was unavailable, so confidence is reduced."
    )
    return MatchRanking(
        score=round(score, 4), matching_attributes=similarities, conflicting_attributes=conflicts,
        explanation=f"{reason} {evidence}", confidence=confidence, visual_comparison=visual_used,
    )
