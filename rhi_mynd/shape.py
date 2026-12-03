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
          "color", "formula", "definition", "dated_artifact", "none")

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
    "dated_artifact": "dated item asked for",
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

# Team/standings context (v1.5.3): a "who" question about a
# team's record or standings asks for a team, not a person —
# B's "who has the best record in the nfl" classified person
# and a team answer would have failed the person gate. With
# standings context the shape is none (relevance still
# applies); without it "who" stays person-gated ("who wrote
# X" still requires a person). "Champion" alone is not
# context (a champion can be a person); it counts only with
# a league cue alongside.
_TEAM_CONTEXT_TOKENS = {
    "record", "standings", "team", "teams", "league", "season",
    "division", "conference", "playoffs", "playoff",
}
_LEAGUE_CUES = {
    "nfl", "nba", "mlb", "nhl", "wnba", "mls",
}


def _team_context(question: str) -> bool:
    tokens = set(tokenize(question))
    if tokens & _TEAM_CONTEXT_TOKENS:
        return True
    if tokens & {"champion", "champions", "championship"} \
            and tokens & _LEAGUE_CUES:
        return True
    return False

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

# Dated-artifact questions ask for an item tied to a specific
# day ("astronomy picture of the day", "today's front page").
# A claim answers only if it carries that item's date; an
# undated description of the series is adjacent material, not
# the item (the v1.1.0 NASA APOD residual). Generic recency
# words ("latest", "right now") deliberately do not trigger:
# a latest-earthquake answer carries a magnitude, not a date
# label, and gating it on dates would break working answers.
_DATED_TRIGGERS = (
    "picture of the day", "of the day", "today's", "todays ",
    "daily picture", "daily image", "daily photo",
    "astronomy picture",
)
# A dated claim is fresh when its date is at most this many
# days before the reference day (daily items publish across
# time zones; yesterday's item is still today's answer early
# in the day). Future dates are never stale.
DATED_WINDOW_DAYS = 2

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


def _package_tokens(shape_info: dict) -> set:
    """The package name a version question asks about: the
    token before "package" ("python requests package
    version" -> requests; "npm react package version" ->
    react), else entity tokens minus platform words."""
    question_tokens = list(tokenize(shape_info.get("question", "")))
    if "package" in question_tokens:
        idx = question_tokens.index("package")
        if idx > 0:
            return {question_tokens[idx - 1]}
    platform = {"python", "npm", "package", "version", "latest",
                "pypi", "node", "javascript"}
    return {t for t in (shape_info.get("entity_tokens") or [])
            if t not in platform}


def _version_values_bound(shape_info: dict, text: str,
                          subject: str = "", value: str = "",
                          predicate: str = "") -> set:
    """Version numbers bound to the asked package. A Python
    version in a claim about Python does not answer a
    requests-version question: the version must sit near
    the package name, or arrive as a structured value whose
    subject is the package."""
    packages = _package_tokens(shape_info)
    pred = _norm(predicate)
    if value and "version" in pred:
        subject_tokens = set(tokenize(subject or ""))
        if not packages or not subject_tokens \
                or subject_tokens & packages:
            return _version_values(value)
    haystack = text or ""
    lowered = haystack.lower()
    values = set()
    for m in _VERSION_RE.finditer(haystack):
        tail = haystack[m.end():m.end() + 16]
        if _MAGNITUDE_AFTER_RE.match(tail):
            continue
        if not packages:
            values.add(m.group(0))
            continue
        window = lowered[max(0, m.start() - 45):m.start()]
        if set(tokenize(window)) & packages:
            values.add(m.group(0))
    return values


def _norm(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def classify(question: str, today: str | None = None) -> dict:
    """Detect the asked-for attribute shape. Conservative:
    anything ambiguous returns shape "none" (no gate).

    `today` (ISO date) is the reference day for dated-artifact
    freshness; callers with a clock pass it, pure tests may
    omit it (dated claims then pass on date presence alone)."""
    q = _norm(question)
    if not q:
        return {"shape": "none", "attribute": "", "entity_tokens": [],
                "today": today}
    entity_tokens = _entity_tokens(question)

    def result(shape: str, attribute: str = "") -> dict:
        return {"shape": shape, "attribute": attribute or shape,
                "entity_tokens": entity_tokens, "today": today,
                "question": question}

    if "chemical formula" in q or q.startswith("formula of") \
            or " formula of " in q:
        return result("formula")
    if any(t in q for t in _WEATHER_TRIGGERS):
        return result("weather")
    if any(t in q for t in _DATED_TRIGGERS):
        return result("dated_artifact", "dated")
    if "what color" in q or "what colour" in q \
            or q.startswith("color of") or " color is " in q \
            or " colour is " in q:
        return result("color")
    if (q.startswith("who ") or q.startswith("who's")) \
            and _team_context(question):
        # Team/standings "who" asks for a team (v1.5.3).
        return result("none")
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
                  subject: str = "", predicate: str = "") -> bool:
    """The claim must mention the asked-about entity (when the
    question names one): structured subject or predicate
    overlap (a dated-artifact claim's predicate "astronomy
    picture" binds it to the asked artifact even when its
    text is the item's title), or at least one specific
    entity token in the claim text."""
    entity = shape_info.get("entity_tokens") or []
    if not entity:
        return True
    structured_tokens = set(tokenize(subject or "")) \
        | set(tokenize(predicate or ""))
    if structured_tokens & set(entity):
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


def _has_population(text: str, value: str,
                    predicate: str = "") -> bool:
    """A population figure is a non-year number bound to a
    population-context word in the same sentence (or a
    structured population value). Years are not
    populations: "native inhabitants ... in the second
    half of the 1900s" carries context and a number but
    no population figure — it answered an Atlantis-on-
    Mars control live at v1.5.3 before this binding."""
    if _norm(predicate) == "population" and \
            _NUMBER_RE.search(value or ""):
        return True
    context = _QUANTITY_CONTEXTS["population"]
    haystack = f"{text} {value}"
    # Five-plus-digit figures (comma-grouped or bare) read
    # as population figures bound to the entity.
    for raw in _NUMBER_RE.findall(haystack):
        if len(raw.replace(",", "")) >= 5:
            return True
    for sentence in re.split(r"[.!?]+", haystack):
        tokens = set(tokenize(sentence))
        if not (tokens & context):
            continue
        for match in _NUMBER_RE.finditer(sentence):
            raw = match.group(0).replace(",", "")
            try:
                number = float(raw)
            except ValueError:
                continue
            tail = sentence[match.end():match.end() + 12].lower()
            if any(w in tail for w in
                   ("million", "billion", "thousand")):
                return True
            if 1000 <= number <= 2099 and float(number).is_integer() \
                    and len(raw) == 4:
                continue  # a year, not a population
            return True
    return False


def _has_quantity(shape_info: dict, text: str, value: str,
                  predicate: str = "", subject: str = "") -> bool:
    attribute = shape_info.get("attribute", "")
    haystack = f"{text} {value}"
    if attribute == "version":
        # A version answers only when bound to the asked
        # package (a Python version is not a requests version).
        return bool(_version_values_bound(
            shape_info, text, subject, value, predicate))
    numbers = _NUMBER_RE.findall(haystack)
    if not numbers:
        return False
    if attribute == "population":
        return _has_population(text, value, predicate)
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


def founding_years(text: str, predicate: str = "",
                   value: str = "") -> set:
    """Years a claim asserts as a founding year.

    A founding year is a year in founding context (near a
    founding word), a structured inception value, or the start
    of an open-range lifespan ("1968–present"). A defunct
    same-named entity's closed lifespan range and bare years
    (a player's birth year) are not founding assertions."""
    haystack = f"{text} {value}"
    years = set()
    pred = _norm(predicate)
    if value and any(k in pred for k in
                     ("inception", "founded", "formed",
                      "established", "founding", "creation")):
        years |= {y for y in _YEAR_RE.findall(value)}
        years |= {d[:4] for d in _DATE_RE.findall(value)}
    lowered = haystack.lower()
    # Token lookahead: a founding year follows its founding
    # word within a few tokens ("formed in 1937", "founded
    # 1968"). A wide character window would also capture the
    # next clause's year ("formed in 1937 and folded in
    # 1941" — 1941 is a folding year, not a founding year).
    tokens = re.findall(r"[A-Za-z]+|\d{4}(?:-\d\d-\d\d)?", lowered)
    founding_set = set(_FOUNDING_CLAIM_WORDS)
    stop_set = founding_set | {"folded", "dissolved", "disbanded",
                               "ended", "died", "closed"}
    for i, tok in enumerate(tokens):
        if tok not in founding_set:
            continue
        for ahead in tokens[i + 1:i + 7]:
            if re.fullmatch(r"\d{4}(?:-\d\d-\d\d)?", ahead):
                years.add(ahead[:4])
                break
            if ahead in stop_set:
                break
    for m in re.finditer(r"\b(\d{4})\s*[–—-]\s*(?:present|now)\b",
                         haystack, re.IGNORECASE):
        years.add(m.group(1))
    return years


_CLOSED_RANGE_RE = re.compile(r"\b\d{4}\s*[–—-]\s*\d{4}\b")
_DEFUNCT_CUES = ("folded", "defunct", "disbanded", "dissolved",
                 "short-lived", "short lived", "ceased operations",
                 "no longer exists", "former team")


def lifespan_kind(text: str) -> str:
    """Entity lifespan signal in a claim: "open" (still exists:
    open range), "closed" (defunct: closed range or defunct
    cue), or "none". Used by entity disambiguation to tell a
    current entity from a defunct namesake."""
    haystack = text or ""
    if _OPEN_RANGE_RE.search(haystack):
        return "open"
    lowered = haystack.lower()
    if _CLOSED_RANGE_RE.search(haystack) \
            or any(cue in lowered for cue in _DEFUNCT_CUES):
        return "closed"
    return "none"


def _has_date(shape_info: dict, text: str, predicate: str,
              value: str) -> bool:
    haystack = f"{text} {value}"
    if shape_info.get("attribute") != "founding":
        return bool(_date_values(haystack))
    # A founding question asks for a founding year (see
    # founding_years for what counts).
    return bool(founding_years(text, predicate, value))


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


_MONTH_NUMBERS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5,
    "june": 6, "july": 7, "august": 8, "september": 9,
    "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7,
    "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
_WRITTEN_DATE_RE = re.compile(
    r"\b(january|february|march|april|may|june|july|august|"
    r"september|october|november|december|jan|feb|mar|apr|jun|"
    r"jul|aug|sep|sept|oct|nov|dec)\.?\s+(\d{1,2})(?:st|nd|rd|th)?"
    r",?\s+(\d{4})\b"
    r"|\b(\d{1,2})(?:st|nd|rd|th)?\s+"
    r"(january|february|march|april|may|june|july|august|"
    r"september|october|november|december|jan|feb|mar|apr|jun|"
    r"jul|aug|sep|sept|oct|nov|dec)\.?,?\s+(\d{4})\b",
    re.IGNORECASE)


def claim_dates(text: str, value: str = "") -> set:
    """Specific calendar dates (ISO strings) a claim carries:
    ISO dates and written month-day-year dates. Bare years do
    not count — a daily item is tied to a day, not a year."""
    haystack = f"{text} {value}"
    dates = set(_DATE_RE.findall(haystack))
    for m in _WRITTEN_DATE_RE.finditer(haystack):
        if m.group(1):
            month, day, year = m.group(1), m.group(2), m.group(3)
        else:
            day, month, year = m.group(4), m.group(5), m.group(6)
        dates.add(f"{int(year):04d}-{_MONTH_NUMBERS[month.lower()]:02d}"
                  f"-{int(day):02d}")
    return dates


def _date_fresh(shape_info: dict, dates: set) -> bool:
    """True when at least one claim date is inside the asked
    window. Without a reference day, any specific date counts
    (presence). A date older than the window is stale; a
    future date is never stale (clock/timezone skew)."""
    if not dates:
        return False
    today = shape_info.get("today")
    if not today:
        return True
    from datetime import date, timedelta
    try:
        reference = date.fromisoformat(str(today))
    except ValueError:
        return True
    floor = reference - timedelta(days=DATED_WINDOW_DAYS)
    for raw in dates:
        try:
            when = date.fromisoformat(raw)
        except ValueError:
            continue
        if when >= floor:
            return True
    return False


def _has_dated(shape_info: dict, text: str, value: str) -> bool:
    return _date_fresh(shape_info, claim_dates(text, value))


def claim_date_stale(shape_info: dict, text: str, value: str = "") -> bool:
    """True when a dated claim carries dates but all are older
    than the asked window (label: stale, not undated)."""
    dates = claim_dates(text, value)
    return bool(dates) and not _date_fresh(shape_info, dates)


def claim_answers_shape(shape_info: dict, claim_text: str,
                        subject: str = "", predicate: str = "",
                        value: str = "") -> bool:
    """True when the claim carries the asked-for attribute,
    bound to the asked-about entity."""
    shape = shape_info.get("shape", "none")
    if shape == "none":
        return True
    if not _entity_bound(shape_info, claim_text, subject, predicate):
        return False
    if shape == "person":
        return _has_person(shape_info, claim_text, subject,
                           predicate, value)
    if shape == "quantity":
        return _has_quantity(shape_info, claim_text, value,
                             predicate, subject)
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
    if shape == "dated_artifact":
        return _has_dated(shape_info, claim_text, value)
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
        values = {" ".join(sorted(_span_tokens(s)))
                  for s in _person_spans(text)
                  if _span_tokens(s) - entity}
        # Attribution surnames too: "Bell invented" carries the
        # person even without a multi-word span.
        values |= {r["surname"]
                   for r in attribution_persons(shape_info, text)}
        return values
    if shape == "dated_artifact":
        return claim_dates(text)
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


# -- attribution extraction (v1.2 disagreement surfacing) -----------------------
#
# Competing attributions ("Bell invented the telephone" vs
# "Reis invented the telephone") are disagreements; additional
# detail ("Bell invented it; his assistant Watson helped") is
# not. The distinction is attribution binding: a person counts
# only when the claim binds them to the asked role — a
# structured author-like value, a "by X" byline, or a name span
# next to an attribution verb. A person merely mentioned in a
# claim never creates a disagreement side.

_ATTRIBUTION_VERBS = (
    "invented", "invents", "founded", "founds", "wrote", "writes",
    "authored", "authors", "created", "creates", "discovered",
    "discovers", "painted", "composed", "directed", "patented",
    "co-founded", "cofounded", "co-authored", "coauthored",
    "credited", "led", "won",
)
# Role verbs narrow to the question's role when it names one:
# "who invented" attributes on "invented", not on every verb
# in the claim ("Watson built the receiver" does not make
# Watson an inventor candidate).
_ROLE_VERB_GROUPS = (
    (("invent", "invented", "inventor"),
     ("invented", "invents", "inventing")),
    (("wrote", "write", "author", "written"),
     ("wrote", "writes", "authored", "authors", "co-authored",
      "coauthored")),
    (("founded", "founder", "founding"),
     ("founded", "founds", "co-founded", "cofounded")),
    (("discovered", "discoverer"), ("discovered", "discovers")),
    (("created", "creator"), ("created", "creates")),
    (("painted", "painter"), ("painted",)),
    (("composed", "composer"), ("composed",)),
    (("directed", "director"), ("directed",)),
    (("won", "winner"), ("won",)),
    (("led", "leads", "leader"), ("led",)),
    (("patented",), ("patented",)),
)


def _role_verbs(shape_info: dict) -> tuple:
    question = str(shape_info.get("question", "")).lower()
    if question:
        q_tokens = set(tokenize(question))
        for triggers, verbs in _ROLE_VERB_GROUPS:
            if q_tokens & set(triggers):
                return verbs + ("credited",)
    return _ATTRIBUTION_VERBS
_PERSON_PREDICATES = ("author", "inventor", "founder", "creator",
                      "artist", "person", "writer", "composer",
                      "director", "discoverer")
_ATTRIBUTION_WINDOW = 70


def _person_record(span: str, entity: set) -> dict | None:
    tokens = [t for t in tokenize(span) if t not in entity]
    if not tokens:
        return None
    return {"tokens": frozenset(tokens),
            "surname": tokens[-1],
            "display": " ".join(span.split())}


def persons_match(a: dict, b: dict) -> bool:
    """Same person? Token-set containment ("Austen" ~ "Jane
    Austen" ~ "Austen, Jane"), or shared surname with
    compatible given names (Jane Austen is not Cassandra
    Austen; a bare "Austen" matches either)."""
    if a["tokens"] <= b["tokens"] or b["tokens"] <= a["tokens"]:
        return True
    if a["surname"] != b["surname"]:
        return False
    given_a = a["tokens"] - {a["surname"]}
    given_b = b["tokens"] - {b["surname"]}
    if not given_a or not given_b:
        return True
    if given_a & given_b:
        return True
    return any(len(x) == 1 and any(y.startswith(x) for y in given_b)
               for x in given_a) or any(
        len(y) == 1 and any(x.startswith(y) for x in given_a)
        for y in given_b)


def _structured_persons(value: str, entity: set) -> list:
    """Person records from a structured author-like value:
    "Jane Austen", "Austen, Jane", "A, B, et al." — a single
    "Last, First" name is one person, not two."""
    records = []
    text = (value or "").strip()
    if not text:
        return records
    parts = [p.strip() for p in re.split(r",\s*(?:et al\.?)?$|;| and ",
                                         text) if p.strip()]
    if len(parts) == 2 and all(
            len(tokenize(p)) == 1 for p in parts):
        parts = [text]  # "Austen, Jane" — one person
    for part in parts:
        if part.lower().rstrip(".") in ("et al", "et alia"):
            continue
        record = _person_record(part, entity)
        if record:
            records.append(record)
    return records


def attribution_persons(shape_info: dict, text: str,
                        subject: str = "", predicate: str = "",
                        value: str = "") -> list:
    """Persons this claim attributes the asked role to.

    Structured author-like values attribute by construction.
    In prose, a name span attributes when it sits within a
    short window of an attribution verb, or follows "by".
    Single surnames count in verb position ("Bell invented
    the telephone") — the surname is the attribution."""
    entity = set(shape_info.get("entity_tokens") or [])
    records: list = []
    pred = _norm(predicate)
    if value and any(k in pred for k in _PERSON_PREDICATES):
        records.extend(_structured_persons(value, entity))
    haystack = text or ""
    lowered = haystack.lower()
    verb_positions = []
    for verb in _role_verbs(shape_info):
        start = 0
        while True:
            idx = lowered.find(verb, start)
            if idx < 0:
                break
            verb_positions.append(idx)
            start = idx + len(verb)
    # Multi-word name spans near an attribution verb.
    spans = [(m.start(), m.end(), m.group(0))
             for m in _NAME_SPAN_RE.finditer(haystack)]
    # "by X" bylines attribute regardless of verbs.
    for m in _SINGLE_NAME_RE.finditer(haystack):
        record = _person_record(m.group(1), entity)
        if record:
            records.append(record)
    for start, end, span in spans:
        near = False
        for vp in verb_positions:
            lo, hi = min(start, vp), max(end, vp)
            if hi - lo > _ATTRIBUTION_WINDOW:
                continue
            # Same clause only: "Bell invented the telephone;
            # his assistant Thomas Watson built the receiver"
            # attributes the invention to Bell, not Watson.
            if any(ch in haystack[lo:hi] for ch in ";.!?"):
                continue
            near = True
            break
        if near:
            record = _person_record(span, entity)
            if record:
                records.append(record)
    # Single surnames in verb position: "Bell invented ...",
    # "... invented by Bell" (byline handled above).
    for vp in verb_positions:
        before = haystack[max(0, vp - 40):vp]
        m = re.search(r"\b([A-Z][a-z]{2,})\s+(?:\w+\s+)?$", before)
        if m and m.group(1).lower() not in entity:
            record = _person_record(m.group(1), entity)
            if record:
                records.append(record)
    # Dedupe by match relation, keeping the longest display.
    deduped: list = []
    for record in records:
        for i, kept in enumerate(deduped):
            if persons_match(kept, record):
                if len(record["display"]) > len(kept["display"]):
                    deduped[i] = record
                break
        else:
            deduped.append(record)
    return deduped


def quantity_values(shape_info: dict, text: str, value: str = "",
                    predicate: str = "", subject: str = "") -> list:
    """Numeric attribute values (floats) a claim asserts for a
    quantity question: the structured value, or numbers near
    the named context word. Bare years are excluded for
    non-date attributes (a 2024 population estimate's year is
    not the population), ISO-date fragments are stripped
    ("2026-12-03" contributes no 12s or 3s), exchange rates
    bind to the asked currency, and versions bind to the
    asked package."""
    attribute = shape_info.get("attribute", "")
    values: list = []
    if attribute == "version":
        return sorted(_version_values_bound(
            shape_info, text, subject, value, predicate))
    # A short structured value ("216422446") is the assertion
    # by construction. A prose-length value (a wiki extract
    # carried as the value) goes through the same filtered
    # scan as claim text — years, stray counts, and
    # unscaled magnitudes in prose are not assertions.
    if value and len(value) <= 30 \
            and not re.search(r"[A-Za-z]{4,}", value):
        for raw in _NUMBER_RE.findall(value):
            try:
                values.append(float(raw.replace(",", "")))
            except ValueError:
                pass
        if values:
            return values
    context = _QUANTITY_CONTEXTS.get(attribute, set())
    if attribute in ("exchange rate", "rate"):
        # Bind to the asked currency, not generic rate words:
        # an AUD figure in a rates table is not the EUR rate.
        currencies = {"eur", "euro", "euros", "gbp", "pound",
                      "pounds", "usd", "dollar", "dollars", "yen",
                      "jpy", "chf", "cad", "aud"}
        aliases = {"euro": {"euro", "euros", "eur"},
                   "euros": {"euro", "euros", "eur"},
                   "eur": {"euro", "euros", "eur"},
                   "pound": {"pound", "pounds", "gbp"},
                   "pounds": {"pound", "pounds", "gbp"},
                   "gbp": {"pound", "pounds", "gbp"},
                   "dollar": {"dollar", "dollars", "usd"},
                   "dollars": {"dollar", "dollars", "usd"},
                   "usd": {"dollar", "dollars", "usd"},
                   "yen": {"yen", "jpy"}, "jpy": {"yen", "jpy"}}
        asked = set(tokenize(shape_info.get("question", ""))) \
            & currencies
        # The base currency (USD in "USD exchange rate euro")
        # is not the asked rate; the other currency is.
        non_base = asked - {"usd", "dollar", "dollars"}
        chosen = non_base or asked
        context = set()
        for token in chosen:
            context |= aliases.get(token, {token})
        context = context or _QUANTITY_CONTEXTS.get(attribute, set())
    haystack = _DATE_RE.sub(" ", text or "")
    lowered = haystack.lower()
    magnitudes = {"thousand": 1e3, "million": 1e6, "billion": 1e9,
                  "trillion": 1e12}
    for m in _NUMBER_RE.finditer(haystack):
        raw = m.group(0)
        try:
            number = float(raw.replace(",", ""))
        except ValueError:
            continue
        if 1000 <= number <= 2099 and number == int(number) \
                and "." not in raw:
            continue  # a year, not the quantity
        tail = lowered[m.end():m.end() + 14].lstrip()
        for word, scale in magnitudes.items():
            if tail.startswith(word):
                number *= scale
                break
        if context:
            # The context word must share the number's clause:
            # "26 states ... population of 214 million" does
            # not make 26 a population assertion.
            lo = max(0, m.start() - 30)
            hi = m.end() + 30
            window = lowered[lo:hi]
            clause = window
            clause_start = 0
            for boundary in (".", ";"):
                if boundary in window:
                    before = window.rfind(boundary, 0, m.start() - lo)
                    after = window.find(boundary, m.end() - lo)
                    clause_start = before + 1
                    clause = window[clause_start:
                                    after if after >= 0 else len(window)]
                    break
            if attribute in ("exchange rate", "rate"):
                # A rate belongs to the currency label that
                # governs it: the nearest preceding label, when
                # it names a different non-base currency, owns
                # the number ("BRL 5.6228, EUR 0.8512" — 5.6228
                # is BRL's; "DKK 6.9, EUR ..." — 6.9 is DKK's).
                # Any 3-letter code counts as a label. Pair
                # notation ("(EUR/USD) 1.5465 is the price of
                # the Euro") still counts: the base label does
                # not steal the rate. A unit count ("1 euro =
                # 1.5465") is not a rate.
                if re.match(r"\s*(?:euro|eur|dollar|usd|pound|"
                            r"gbp|yen|jpy)\s*=",
                            lowered[m.end():m.end() + 14]):
                    continue
                word_labels = {"euro", "euros", "pound", "pounds",
                               "dollar", "dollars", "yen"}
                clause_original = haystack[lo + clause_start:
                                           lo + clause_start
                                           + len(clause)]
                labels = []
                for lm in re.finditer(r"[A-Z]{3}\b", clause_original):
                    labels.append((lm.start(), lm.group(0).lower()))
                for lm in re.finditer(r"[a-z]{3,}", clause):
                    if lm.group(0) in word_labels:
                        labels.append((lm.start(), lm.group(0)))
                labels.sort()
                number_at = clause.find(raw.lower())
                preceding = [token for pos, token in labels
                             if pos < number_at]
                base = {"usd", "dollar", "dollars"}
                if preceding and preceding[-1] not in context \
                        and preceding[-1] not in base:
                    continue
                if not ({token for _pos, token in labels}
                        & context):
                    continue
            elif not (set(tokenize(clause)) & context):
                continue
        values.append(number)
    return values


def numbers_agree(a: float, b: float, tolerance: float = 0.05) -> bool:
    """Two quantity values agree within relative tolerance."""
    if a == b:
        return True
    scale = max(abs(a), abs(b))
    if scale == 0:
        return True
    return abs(a - b) / scale <= tolerance
