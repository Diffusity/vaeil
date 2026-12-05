"""Local extractive drafts. Only a Member-approved version belongs on a Match."""
import re
import unicodedata

from vaeil.domain.identifiers import scan_identifiers
from vaeil.domain.self_name import SelfNameMode, contains_self_name


class UnsafeSummaryError(ValueError):
    """The Member can provide a different answer without exposing the rejected text."""


def check_summary(text, owner):
    if (any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in text)
            or scan_identifiers(text).is_flagged
            or contains_self_name(text, identity=owner, mode=SelfNameMode.ABOUT)):
        raise UnsafeSummaryError("Remove identifying details and try another answer.")


def draft_summary(answers, owner):
    sentences = []
    for answer in answers:
        thought = re.split(r"(?<=[.!?])\s+", unicodedata.normalize("NFKC", answer.strip()), maxsplit=1)[0]
        check_summary(thought, owner)
        if len(thought) > 220:
            thought = thought[:217].rsplit(" ", 1)[0].rstrip() + "…"
        for opening, replacement in (("I enjoy ", "Enjoys "), ("I love ", "Loves "), ("I prefer ", "Prefers "),
                                     ("I value ", "Values "), ("I like ", "Likes ")):
            if thought.casefold().startswith(opening.casefold()):
                thought = replacement + thought[len(opening):]
                break
        else:
            thought = f'In their words: “{thought}”'
        if thought[-1] not in '.!?…”':
            thought += "."
        if thought not in sentences:
            sentences.append(thought)
    text = " ".join(sentences)
    check_summary(text, owner)
    return text
