"""Decides whether a question may be cached and what it is about.

Embeddings see "Kestrel's penalty" and "Lumora's penalty" as nearly the same
question, so the names and topics must also match exactly.
"""

import re

_LIVE = re.compile(
    r"\b(stock|inventory|shipments?|(customer|purchase|open) orders?|status|today|"
    r"currently|right now|latest|earthquake|storm|investigation|should|"
    r"recommend\w*)\b"
)
_TOPICS = {
    "penalty": r"penalt|late[- ]delivery|delay credit|\bcredit|is late",
    "price": r"\bprice|\bcost|\bcharge",
    "lead_time": r"lead time|how long|how many days|how quickly|delivery time",
    "shipping": r"\bship|freight|transport",
    "capacity": r"capacity|how many .*(supply|make)|per day|a day",
    "sub_supplier": r"sub-?supplier|panel|substrate|material",
    "substitute": r"substitut|replace|alternative",
    "policy": r"polic|unapproved|allowed|may we|can we buy|rule",
    "certificate": r"certif|qualif|\bvalid",
    "restart": r"restart|resume|back online",
    "firmware": r"firmware",
    "audit": r"inspect|audit|quality",
}
# Words that flip or narrow an answer while barely moving the embedding.
_QUALIFIERS = r"\b(not|no|never|without|except|minimum|maximum|before|after|backup)\b"
_COMMON = {
    "what",
    "which",
    "who",
    "how",
    "when",
    "where",
    "why",
    "is",
    "are",
    "does",
    "do",
    "can",
    "may",
    "will",
    "the",
    "a",
    "an",
    "our",
    "we",
    "tell",
    "give",
}


def mentioned_names(question: str, known: set[str]) -> set[str]:
    """Return the suppliers, parts, numbers and proper names in a question."""
    lowered = question.casefold()
    found = set()
    for name in known:
        first = name.casefold().split()[0]
        if re.search(rf"\b{re.escape(first)}\b", lowered):
            found.add(first)
    words = re.findall(r"[\w-]+", question)
    for word in words:
        proper = word[0].isupper() and word.casefold() not in _COMMON
        if proper or any(character.isdigit() for character in word):
            found.add(word.casefold())
    return found


def signature(question: str, known: set[str]) -> str | None:
    """Return what a question is about, or None if it must not be cached."""
    lowered = question.casefold()
    if _LIVE.search(lowered):
        return None
    topics = [name for name, words in _TOPICS.items() if re.search(words, lowered)]
    if not topics:
        return None
    names = sorted(mentioned_names(question, known))
    qualifiers = sorted(set(re.findall(_QUALIFIERS, lowered)))
    return "|".join([",".join(names), ",".join(topics), ",".join(qualifiers)])
