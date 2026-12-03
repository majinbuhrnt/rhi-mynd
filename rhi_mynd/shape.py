"""Question-shape gating (v1.1): token overlap is not answering.

The 2026-12-03 audit and re-test showed the catalog's remaining
failure family: when primary sources fail to fetch, fallback
claims pass token relevance and answer *adjacently* — a
population question drew Atlantis-myth text with no population
figure; a weather question presented geocode-only claims with
no temperature; a "formed" question led with a same-named team
from the wrong era. The claims were sourced, cited, and wrong
in substance: grounded in form, not in answer.

This module adds a deterministic question-shape layer (stdlib
only, no model):

- `classify(question)` detects the asked-for attribute type:
  person, quantity, date, place, weather, color, formula,
  definition, or none. Unknown shapes impose no gate
  (conservative by design).
- `claim_answers_shape(shape, claim)` checks attribute
  *presence*: a person question needs a person-name span
  distinct from the asked-about entity; a quantity question
  needs a number (with the named unit/context where the
  question names one); a weather question needs temperature
  or condition content — geocode-only claims do not satisfy;
  a date question needs a year/date. Entity binding: where
  the question names a specific entity, the attribute must
  appear in a claim that also mentions that entity (or whose
  structured subject matches).
- `attribute_values(shape, text)` extracts comparable values
  (years, numbers, name spans, place spans, colors) so the
  verify-and-learn cross-check (research/face) can detect
  contradictions between memory and catalog on the same
  entity + attribute.

The gate never fabricates: claims failing the gate are
demoted to a labeled "related, does not answer" set, and if
no claim passes, the answer abstains honestly and the
research goal stays open.
"""

from __future__ import annotations

import re

from .memory import tokenize

SHAPES = ("person", "quantity", "date", "place", "weather",
          "color", "formula", "definition", "none")

# Human-readable attribute names for abstention messages.
ATTRIBUTE_LABELS = {
    "person": "person asked for",
    "quantity": "quantity asked for",
    "date": "date asked for",
    "place": "place asked for",
    "weather": "weather asked for",
    "color": "color asked for",
    "formula": "formula asked for",
    "definition": "definition asked for",
}

_COLORS = {
    "red", "orange", "yellow", "green", "blue", "purple", "violet",
    "pink", "brown", "black", "white", "gray", "grey", "gold",
    "silver", "teal", "turquoise", "magenta", "cyan", "indigo",
    "lavender", "maroon", "olive", "navy", "beige", "tan", "coral",
    "crimson", "scarlet", "amber", "ivory", "bronze", "copper",
    "emerald", "ruby", "sapphire", "pearl", "charcoal", "cream",
}

_WEATHER_CONDITIONS = {
    "sunny", "clear", "cloudy", "overcast", "rain", "rainy",
    "raining", "snow", "snowy", "snowing", "storm", "stormy",
    "thunderstorm", "fog", "foggy", "windy", "humid", "dry",
    "showers", "drizzle", "hail", "frost", "freezing", "hot",
    "warm", "cool", "cold", "mild", "forecast", "precipitation",
    "temperature", "degrees",
}

# Quantity context nouns: when the question names one, the
# claim must carry that context (or a matching unit pattern),
# not just any stray number.
_QUANTITY_CONTEXTS = {
    "population": {"population", "people", "inhabitants",
                   "residents", "citizens"},
    "price": {"price", "cost", "usd", "dollars", "eur", "euro",
              "euros", "gbp", "pounds"},
    "stock price": {"price", "usd", "dollars", "shares"},
    "version": {"version"},
    "magnitude": {"magnitude"},
    "rate": {"rate", "eur", "gbp", "usd", "exchange"},
    "exchange rate": {"rate", "eur", "gbp", "usd", "exchange"},
    "how many": set(),
    "how much": set(),
    "how old": {"years", "year", "old", "age"},
    "how tall": {"feet", "meters", "metres", "inches", "cm",
                 "tall", "height"},
    "how long": {"years", "months", "days", "hours", "minutes",
                 "miles", "km", "long", "length"},
    "how far": {"miles", "km", "kilometers", "kilometres", "far",
                "distance"},
    "position": {"latitude", "longitude", "altitude", "position"},
    "latitude": {"latitude"},
    "longitude": {"longitude"},
    "altitude": {"altitude"},
    "weight": {"kg", "pounds", "lbs", "grams", "weight"},
    "height": {"feet", "meters", "metres", "inches", "cm",
               "height", "tall"},
    "age": {"years", "year", "old", "age"},
    "distance": {"miles", "km", "kilometers", "distance"},
    "speed": {"mph", "km/h", "speed", "velocity"},
    "score": {"score", "points", "goals"},
    "salary": {"salary", "usd", "dollars", "per year"},
}

_PERSON_TRIGGERS = (
    "who wrote", "who writes", "who authored", "who invented",
    "who discovered", "who founded", "who created", "who painted",
    "who composed", "who directed", "who won", "who is the author",
    "who was the author", "author of", "written by", "invented by",
    "founded by", "created by", "discovered by", "painted by",
    "composed by", "directed by", "who leads", "who led",
    "who is the president", "who is the ceo", "who plays",
    "who sang", "who sings", "who starred", "who acted",
)

_DATE_TRIGGERS = (
    "when was", "when did", "when is", "in what year",
    "what year", "formed", "founded", "established", "born",
    "died", "released", "published", "launched", "built",
    "opened", "started", "began", "ended", "date of",
)

_PLACE_TRIGGERS = (
    "capital of", "capital city", "where is", "where was",
    "where are", "located", "location of", "which city",
    "which country", "which state",
)

_WEATHER_TRIGGERS = (
    "weather", "temperature", "forecast", "how hot", "how cold",
    "raining", "snowing", "rain in", "snow in",
)

_DEFINITION_TRIGGERS = (
    "define", "definition of", "what does", "meaning of",
    "what is a ", "what is an ", "what is the meaning",
)

_GENERIC = {
    "what", "who", "when", "where", "which", "how", "the", "a",
    "an", "of", "in", "on", "at", "to", "for", "is", "are",
    "was", "were", "did", "does", "do", "tell", "me", "about",
    "please", "many", "much", "current", "latest", "today",
    "weather", "capital", "population", "price", "version",
    "color", "colour", "formula", "chemical", "formed",
    "founded", "wrote", "written", "author", "name", "called",
}

_NAME_SPAN_RE = re.compile(
    r"\b[A-Z][a-z]+(?:\s+(?:[A-Z]\.?\s+)?[A-Z][a-z]+)+\b")
_SINGLE_NAME_RE = re.compile(
    r"\b(?:by|author[s]?:?|written by|inventor:?)\s+"
    r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)")
_YEAR_RE = re.compile(r"\b(1[0-9]{3}|20[0-9]{2})\b")
_DATE_RE = re.compile(r"\b20\d\d-\d\d-\d\d\b")
_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_TEMP_RE = re.compile(
    r"-?\d+(?:\.\d+)?\s*(?:°|degrees?\s*(?:c|f|celsius|fahrenheit)?\b)")
_FORMULA_RE = re.compile(r"\b(?:[A-Z][a-z]?\d*){2,}\b")
_VERSION_RE = re.compile(r"\b\d+\.\d+(?:\.\d+)?\b")
# A dotted number followed by a magnitude word is a quantity
# ("8.5 million downloads"), not a version.
_MAGNITUDE_AFTER_RE = re.compile(
    r"\s*(?:%|percent\b|thousand\b|million\b|billion\b|"
    r"trillion\b)", re.IGNORECASE)
_FOUNDING_QUESTION_WORDS = (
    "formed", "founded", "established", "founding", "inception",
    "created", "incorporated")
_FOUNDING_CLAIM_WORDS = (
    "formed", "founded", "founding", "established", "inception",
    "created", "incorporated", "began", "started", "launched",
    "organized", "chartered")
_OPEN_RANGE_RE = re.compile(
    r"\b\d{4}\s*[–—-]\s*(?:present|now)\b", re.IGNORECASE)


def _version_values(text: str) -> set:
    """Dotted version numbers in text, excluding magnitudes."""
    values = set()
    for m in _VERSION_RE.finditer(text or ""):
        tail = (text or "")[m.end():m.end() + 16]
        if _MAGNITUDE_AFTER_RE.match(tail):
            continue
        values.add(m.group(0))
    return values


def _norm(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def classify(question: str) -> dict:
    """Detect the asked-for attribute shape. Conservative:
    anything ambiguous returns shape "none" (no gate)."""
    q = _norm(question)
    if not q:
        return {"shape": "none", "attribute": "", "entity_tokens": []}
    entity_tokens = _entity_tokens(question)

    def result(shape: str, attribute: str = "") -> dict:
        return {"shape": shape, "attribute": attribute or shape,
                "entity_tokens": entity_tokens}

    if "chemical formula" in q or q.startswith("formula of") \
            or " formula of " in q:
        return result("formula")
    if any(t in q for t in _WEATHER_TRIGGERS):
        return result("weather")
    if "what color" in q or "what colour" in q \
            or q.startswith("color of") or " color is " in q \
            or " colour is " in q:
        return result("color")
    for trigger in _PERSON_TRIGGERS:
        if trigger in q:
            return result("person")
    if q.startswith("who ") or q.startswith("who's"):
        return result("person")
    for context in sorted(_QUANTITY_CONTEXTS, key=len, reverse=True):
        if context in q:
            return result("quantity", context)
    if "how many" in q or "how much" in q:
        return result("quantity")
    for trigger in _DATE_TRIGGERS:
        if trigger in q:
            founding = any(w in q for w in _FOUNDING_QUESTION_WORDS)
            return result("date", "founding" if founding else "date")
    for trigger in _PLACE_TRIGGERS:
        if trigger in q:
            return result("place", "capital" if "capital" in q
                          else "place")
    for trigger in _DEFINITION_TRIGGERS:
        if trigger in q:
            return result("definition")
    if q.startswith("what is ") or q.startswith("what was "):
        # "what is X" with a short entity reads as a definition
        # request; longer what-questions stay ungated.
        rest = q.split(" ", 2)[-1]
        if len(rest.split()) <= 4:
            return result("definition")
    return result("none")


def _entity_tokens(question: str) -> list:
    """Specific (entity) tokens of the question: content tokens
    that are not generic question/attribute words."""
    tokens = [t for t in tokenize(question)
              if t not in _GENERIC and len(t) >= 3
              and not any(ch.isdigit() for ch in t)]
    seen = []
    for tok in tokens:
        if tok not in seen:
            seen.append(tok)
    return seen


def _capitalized_spans(text: str) -> list:
    return [m.group(0) for m in _NAME_SPAN_RE.finditer(text or "")]


def _span_tokens(span: str) -> set:
    return set(tokenize(span))


def _person_spans(text: str) -> list:
    spans = list(_capitalized_spans(text))
    for m in _SINGLE_NAME_RE.finditer(text or ""):
        spans.append(m.group(1))
    return spans


def _entity_bound(shape_info: dict, claim_text: str,
                  subject: str = "") -> bool:
    """The claim must mention the asked-about entity (when the
    question names one): structured subject overlap, or at
    least one specific entity token in the claim text."""
    entity = shape_info.get("entity_tokens") or []
    if not entity:
        return True
    subject_tokens = set(tokenize(subject or ""))
    if subject_tokens & set(entity):
        return True
    claim_tokens = set(tokenize(claim_text or ""))
    return bool(claim_tokens & set(entity))


def _has_person(shape_info: dict, text: str, subject: str,
                predicate: str, value: str) -> bool:
    entity = set(shape_info.get("entity_tokens") or [])
    # Structured person fields: a value carried under an
    # author/person predicate is a person by construction.
    pred = _norm(predicate)
    if value and any(k in pred for k in
                     ("author", "inventor", "founder", "creator",
                      "artist", "person", "writer", "composer")):
        return True
    for span in _person_spans(text):
        span_tokens = _span_tokens(span)
        # A span that is only the entity itself (the book title,
        # the team name) is not a person answer.
        if span_tokens and not (span_tokens <= entity):
            return True
        if span_tokens - entity:
            return True
    return False


def _has_quantity(shape_info: dict, text: str, value: str,
                  predicate: str = "") -> bool:
    attribute = shape_info.get("attribute", "")
    haystack = f"{text} {value}"
    if attribute == "version":
        # A structured version value is a version by
        # construction; in prose, magnitudes don't count.
        if value and "version" in _norm(predicate):
            return True
        return bool(_version_values(haystack))
    numbers = _NUMBER_RE.findall(haystack)
    if not numbers:
        return False
    context = _QUANTITY_CONTEXTS.get(attribute, set())
    if not context:
        return True
    tokens = set(tokenize(haystack))
    if tokens & context:
        return True
    # Unit patterns that carry the context implicitly.
    lowered = haystack.lower()
    if attribute in ("price", "stock price", "salary") \
            and ("$" in haystack or "usd" in lowered):
        return True
    if attribute == "population" and any(
            len(n.replace(",", "")) >= 5 for n in numbers):
        # A five-plus-digit number bound to the entity reads as
        # a population figure even without the word nearby.
        return True
    return False


_WEEKDAYS = {"monday", "tuesday", "wednesday", "thursday",
             "friday", "saturday", "sunday"}
_MONTHS = {"january", "february", "march", "april", "may",
           "june", "july", "august", "september", "october",
           "november", "december"}
_TIME_RE = re.compile(
    r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b|\b\d{1,2}:\d{2}\b"
    r"|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve)\s+(?:am|pm|o'clock)\b"
    r"|\b(?:morning|afternoon|evening|tonight|tomorrow|yesterday)\b")


def _date_values(text: str) -> set:
    haystack = text or ""
    values = set(_YEAR_RE.findall(haystack)) \
        | set(_DATE_RE.findall(haystack))
    tokens = set(tokenize(haystack))
    values |= tokens & _WEEKDAYS
    values |= tokens & _MONTHS
    values |= {m.group(0).lower() for m in _TIME_RE.finditer(haystack)}
    return values


def _has_date(shape_info: dict, text: str, predicate: str,
              value: str) -> bool:
    haystack = f"{text} {value}"
    if shape_info.get("attribute") != "founding":
        return bool(_date_values(haystack))
    # A founding question asks for a founding year. A lifespan
    # range of a defunct same-named entity ("1937–1941") is not
    # one, and neither is a bare year that happens to sit in a
    # claim about the entity (a player's birth year). A year in
    # founding context, a structured inception value, or an
    # open-range lifespan start ("1968–present") is.
    pred = _norm(predicate)
    if value and any(k in pred for k in
                     ("inception", "founded", "formed",
                      "established", "founding", "creation")) \
            and _date_values(value):
        return True
    lowered = haystack.lower()
    for word in _FOUNDING_CLAIM_WORDS:
        start = 0
        while True:
            idx = lowered.find(word, start)
            if idx < 0:
                break
            window = haystack[idx:idx + len(word) + 40]
            if _YEAR_RE.search(window) or _DATE_RE.search(window):
                return True
            start = idx + len(word)
    return bool(_OPEN_RANGE_RE.search(haystack))


def _has_place(shape_info: dict, text: str, subject: str,
               predicate: str, value: str) -> bool:
    entity = set(shape_info.get("entity_tokens") or [])
    pred = _norm(predicate)
    if value and any(k in pred for k in
                     ("capital", "place", "location", "city",
                      "country", "region")):
        return True
    for span in _capitalized_spans(text):
        if _span_tokens(span) - entity:
            return True
    # Single capitalized token distinct from entity tokens
    # (e.g. "capital Paris" mid-sentence).
    for tok in re.findall(r"\b[A-Z][a-z]{2,}\b", text or ""):
        if tok.lower() not in entity and tok.lower() not in (
                "the", "this", "that"):
            # Sentence-initial words are capitalized by grammar;
            # require the token to also appear non-initially or
            # follow a place-ish cue.
            lowered = text.lower()
            idx = lowered.find(tok.lower())
            before = text[max(0, idx - 2):idx] if idx > 0 else ""
            if idx > 0 and before.strip() not in (".", "!", "?", ""):
                return True
            if any(cue in lowered for cue in
                   ("capital", "located", "city of", "in ")):
                return True
    return False


def _has_weather(text: str, value: str) -> bool:
    haystack = f"{text} {value}"
    if _TEMP_RE.search(haystack):
        return True
    tokens = set(tokenize(haystack))
    # Condition content counts only with some numeric weather
    # data alongside (a bare "clear" in prose is not weather).
    return bool(tokens & _WEATHER_CONDITIONS) \
        and bool(_NUMBER_RE.search(haystack))


def _has_color(text: str, value: str) -> bool:
    tokens = set(tokenize(f"{text} {value}"))
    return bool(tokens & _COLORS)


def _has_formula(text: str, value: str) -> bool:
    haystack = f"{text} {value}"
    for m in _FORMULA_RE.finditer(haystack):
        token = m.group(0)
        if any(ch.isdigit() for ch in token) \
                or len(re.findall(r"[A-Z]", token)) >= 2:
            return True
    return False


def _has_definition(shape_info: dict, text: str) -> bool:
    """A definition claim mentions the entity and carries
    content beyond echoing the question."""
    entity = set(shape_info.get("entity_tokens") or [])
    tokens = [t for t in tokenize(text or "")
              if t not in _GENERIC and len(t) >= 3]
    if entity and not (set(tokens) & entity):
        return False
    novel = [t for t in tokens if t not in entity]
    return len(novel) >= 2


def claim_answers_shape(shape_info: dict, claim_text: str,
                        subject: str = "", predicate: str = "",
                        value: str = "") -> bool:
    """True when the claim carries the asked-for attribute,
    bound to the asked-about entity."""
    shape = shape_info.get("shape", "none")
    if shape == "none":
        return True
    if not _entity_bound(shape_info, claim_text, subject):
        return False
    if shape == "person":
        return _has_person(shape_info, claim_text, subject,
                           predicate, value)
    if shape == "quantity":
        return _has_quantity(shape_info, claim_text, value,
                             predicate)
    if shape == "date":
        return _has_date(shape_info, claim_text, predicate, value)
    if shape == "place":
        return _has_place(shape_info, claim_text, subject,
                          predicate, value)
    if shape == "weather":
        return _has_weather(claim_text, value)
    if shape == "color":
        return _has_color(claim_text, value)
    if shape == "formula":
        return _has_formula(claim_text, value)
    if shape == "definition":
        return _has_definition(shape_info, claim_text)
    return True


def gate_claims(shape_info: dict, claims: list) -> tuple:
    """Partition claim dicts into (passed, failed) by the shape
    gate. Claim dicts carry text/subject/predicate/value."""
    passed, failed = [], []
    for claim in claims:
        ok = claim_answers_shape(
            shape_info, claim.get("text", ""),
            subject=claim.get("subject", ""),
            predicate=claim.get("predicate", ""),
            value=claim.get("value", ""))
        (passed if ok else failed).append(claim)
    return passed, failed


def attribute_values(shape_info: dict, text: str) -> set:
    """Comparable attribute values in a text, for contradiction
    detection between memory and catalog claims."""
    shape = shape_info.get("shape", "none")
    text = text or ""
    if shape == "date":
        return _date_values(text)
    if shape == "quantity":
        attribute = shape_info.get("attribute", "")
        if attribute == "version":
            return _version_values(text)
        values = set()
        for raw in _NUMBER_RE.findall(text):
            cleaned = raw.replace(",", "")
            try:
                number = float(cleaned)
                values.add(str(int(number)) if number == int(number)
                           else repr(number))
            except ValueError:
                values.add(cleaned)
        return values
    if shape == "person":
        entity = set(shape_info.get("entity_tokens") or [])
        return {" ".join(sorted(_span_tokens(s)))
                for s in _person_spans(text)
                if _span_tokens(s) - entity}
    if shape == "place":
        entity = set(shape_info.get("entity_tokens") or [])
        return {" ".join(sorted(_span_tokens(s)))
                for s in _capitalized_spans(text)
                if _span_tokens(s) - entity}
    if shape == "color":
        return set(tokenize(text)) & _COLORS
    if shape == "formula":
        return {m.group(0) for m in _FORMULA_RE.finditer(text)
                if any(ch.isdigit() for ch in m.group(0))}
    return set()


def values_contradict(shape_info: dict, text_a: str, text_b: str) -> bool:
    """True when both texts carry attribute values for the same
    shape and the value sets are disjoint (same entity assumed
    by the caller via entity binding)."""
    a = attribute_values(shape_info, text_a)
    b = attribute_values(shape_info, text_b)
    if not a or not b:
        return False
    return a.isdisjoint(b)
