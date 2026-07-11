import re
from dataclasses import dataclass

from app.providers.youtube import explicit_timestamp


@dataclass(frozen=True)
class CaptionCue:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class ProcessedSegment:
    start: float
    end: float
    text: str


def segment_captions(
    cues: list[CaptionCue], target_seconds: float = 60, overlap_seconds: float = 12
) -> list[ProcessedSegment]:
    if not cues:
        return []
    segments: list[ProcessedSegment] = []
    cursor = 0
    while cursor < len(cues):
        start = cues[cursor].start
        end_index = cursor
        while end_index + 1 < len(cues) and cues[end_index].end - start < target_seconds:
            end_index += 1
        selected = cues[cursor : end_index + 1]
        segments.append(
            ProcessedSegment(start, selected[-1].end, " ".join(cue.text.strip() for cue in selected))
        )
        if end_index == len(cues) - 1:
            break
        next_start = end_index + 1
        overlap_floor = selected[-1].end - overlap_seconds
        while next_start > cursor + 1 and cues[next_start - 1].start >= overlap_floor:
            next_start -= 1
        cursor = next_start
    return segments


INTENT_PATTERNS = [
    ("spam", re.compile(r"\b(?:whatsapp|telegram|crypto giveaway)\b", re.I)),
    ("question", re.compile(r"\?|\b(?:how|why|what|can|could|does)\b", re.I)),
    ("confusion", re.compile(r"\b(?:confused|unclear|don't understand|lost me)\b", re.I)),
    ("bug_or_error", re.compile(r"\b(?:bug|error|fails?|broken|exception)\b", re.I)),
    ("correction", re.compile(r"\b(?:correction|actually|incorrect|wrong)\b", re.I)),
    ("request", re.compile(r"\b(?:please|would love|make a video|example)\b", re.I)),
    ("disagreement", re.compile(r"\b(?:disagree|not true|however)\b", re.I)),
    ("resource", re.compile(r"https?://|\b(?:docs|documentation|repository|github)\b", re.I)),
    ("praise", re.compile(r"\b(?:great|excellent|love|helpful|thanks?|clicked)\b", re.I)),
    ("joke_or_noise", re.compile(r"\b(?:lol|lmao|first!)\b", re.I)),
]


def classify_comment(text: str) -> str:
    for label, pattern in INTENT_PATTERNS:
        if pattern.search(text):
            return label
    return "other"


def comment_quality(text: str, like_count: int) -> float:
    length_score = min(len(text.strip()) / 240, 1)
    like_score = min(max(like_count, 0) / 100, 1)
    timestamp_score = 0.15 if explicit_timestamp(text) is not None else 0
    spam_penalty = 0.6 if classify_comment(text) == "spam" else 0
    return round(max(0, min(1, 0.25 + 0.4 * length_score + 0.2 * like_score + timestamp_score - spam_penalty)), 3)
