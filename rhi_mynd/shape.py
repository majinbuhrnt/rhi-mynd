# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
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
    "who owns", "who owned", "who hosts", "who hosted",
)

# Office-holder questions ("who is the current president")
# bind a person to an office, not to an attribution verb.
# The office phrase is extracted from the question and the
# claim must bind a person span to it with a copula, title,
# or appositive link (v1.5.4 role checks).
_OFFICE_PHRASES = (
    "vice president", "prime minister", "chief executive",
    "secretary general", "secretary of state", "head of state",
    "president", "chancellor", "emperor", "empress", "king",
    "queen", "pope", "mayor", "governor", "senator", "ceo",
    "leader", "director", "secretary", "minister", "captain",
    "coach", "owner", "host", "chairman", "chairwoman", "chair",
    "speaker", "justice", "judge", "principal", "dean",
)
_OFFICE_TITLES = (
    "President", "Vice President", "Prime Minister",
    "Chancellor", "King", "Queen", "Emperor", "Empress",
    "Pope", "Mayor", "Governor", "Senator", "Secretary",
    "Minister", "Captain", "Coach", "Chairman", "Chairwoman",
    "Speaker", "Justice", "Judge",
)
_ROLE_NOUNS = (
    "author", "writer", "novelist", "poet", "playwright",
    "painter", "artist", "sculptor", "architect", "composer",
    "inventor", "founder", "creator", "director", "singer",
    "actor", "actress", "host", "owner", "leader", "discoverer",
)


# Office-noun variants: the office named as a noun in passive
# constructions ("the presidency is held by ...").
_OFFICE_VARIANTS = {"president": ("presidency",),
                    "vice president": ("vice presidency",),
                    "prime minister": ("premiership",),
                    "chancellor": ("chancellorship",),
                    "mayor": ("mayoralty",),
                    "governor": ("governorship",),
                    "pope": ("papacy",)}


def office_tokens(shape_info: dict) -> list:
    """Office phrases the question asks about, longest first."""
    question = _norm(shape_info.get("question", ""))
    found = [p for p in _OFFICE_PHRASES
             if re.search(rf"\b{re.escape(p)}\b", question)]
    found.sort(key=len, reverse=True)
    # Drop phrases contained in a longer match ("president"
    # inside "vice president").
    kept = []
    for phrase in found:
        if not any(phrase in longer for longer in kept):
            kept.append(phrase)
    return kept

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
_ERA_YEAR_RE = re.compile(r"\b(\d{1,4})\s*(BC|BCE|AD|CE)\b",
                          re.IGNORECASE)
_DATE_RE = re.compile(r"\b20\d\d-\d\d-\d\d\b")
_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")

# Cardinal number words (v1.5.4): "Mars has two moons" is a
# quantity assertion. Ordinals (fourth, first) are not
# counts and never count as quantity candidates.
_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_NUMBER_SCALES = {"hundred": 100, "thousand": 1000,
                  "million": 10 ** 6, "billion": 10 ** 9,
                  "trillion": 10 ** 12}
_WORD_TOKEN_RE = re.compile(r"[A-Za-z]+(?:-[A-Za-z]+)?")


def _word_numbers(text: str) -> list:
    """Cardinal number-word values with spans: (value, start,
    end). Handles tens-ones compounds ("twenty-one") and
    scales ("two hundred", "fourteen million")."""
    haystack = text or ""
    tokens = [(m.group(0).lower(), m.start(), m.end())
              for m in _WORD_TOKEN_RE.finditer(haystack)]
    out = []
    i = 0
    while i < len(tokens):
        word, start, end = tokens[i]
        parts = word.split("-")
        if len(parts) == 2 and parts[0] in _NUMBER_WORDS \
                and parts[1] in _NUMBER_WORDS \
                and _NUMBER_WORDS[parts[0]] >= 20 \
                and _NUMBER_WORDS[parts[1]] < 10:
            out.append((float(_NUMBER_WORDS[parts[0]]
                              + _NUMBER_WORDS[parts[1]]),
                        start, end))
            i += 1
            continue
        if word not in _NUMBER_WORDS:
            i += 1
            continue
        value = float(_NUMBER_WORDS[word])
        j = i + 1
        # Tens + ones across tokens ("twenty one").
        if value >= 20 and j < len(tokens) \
                and tokens[j][0] in _NUMBER_WORDS \
                and _NUMBER_WORDS[tokens[j][0]] < 10:
            value += _NUMBER_WORDS[tokens[j][0]]
            end = tokens[j][2]
            j += 1
        # Scales: "two hundred", "fourteen million",
        # "one hundred thousand" (hundred then thousand).
        while j < len(tokens) and tokens[j][0] in _NUMBER_SCALES:
            value *= _NUMBER_SCALES[tokens[j][0]]
            end = tokens[j][2]
            j += 1
            # "two hundred fifty": ones/tens after a scale.
            if j < len(tokens) and tokens[j][0] in _NUMBER_WORDS:
                tail = float(_NUMBER_WORDS[tokens[j][0]])
                end = tokens[j][2]
                j += 1
                if tail >= 20 and j < len(tokens) \
                        and tokens[j][0] in _NUMBER_WORDS \
                        and _NUMBER_WORDS[tokens[j][0]] < 10:
                    tail += _NUMBER_WORDS[tokens[j][0]]
                    end = tokens[j][2]
                    j += 1
                value += tail
        out.append((value, start, end))
        i = j
    return out


def _quantity_candidates(text: str) -> list:
    """All numeric candidates (digits + number words) with
    spans, ISO dates stripped: (value, start, end, is_word)."""
    haystack = _DATE_RE.sub(" ", text or "")
    out = []
    for m in _NUMBER_RE.finditer(haystack):
        try:
            value = float(m.group(0).replace(",", ""))
        except ValueError:
            continue
        out.append((value, m.start(), m.end(), False))
    for value, start, end in _word_numbers(haystack):
        out.append((value, start, end, True))
    out.sort(key=lambda c: c[1])
    return out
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


# Date sub-events (v1.5.4): a date question usually asks
# for one event's year (born, died, released, ended...).
# A year bound to a different event in the claim (a
# publication year answering a birth question) is adjacent
# material, not an answer. Each event names its cue words
# and, for lifespan/range claims, which end of the range
# asserts it.
_DATE_EVENTS = (
    ("born", ("born", "birth"), "start"),
    ("died", ("died", "death", "passed away"), "end"),
    ("released", ("released", "release"), ""),
    ("published", ("published", "publication"), ""),
    ("launched", ("launched", "launch"), ""),
    ("built", ("built", "constructed", "construction"), ""),
    ("opened", ("opened", "opening"), ""),
    ("married", ("married", "marriage"), ""),
    ("elected", ("elected", "election"), ""),
    ("ended", ("ended", "end", "finished", "fell", "fall",
               "concluded", "collapsed"), "end"),
    ("started", ("started", "began", "start", "beginning",
                 "commenced"), "start"),
)


def _date_event(q: str) -> str:
    tokens = set(tokenize(q))
    for event, cues, _pos in _DATE_EVENTS:
        if tokens & set(cues):
            return event
    return ""


def _event_cues(event: str) -> tuple:
    for name, cues, _pos in _DATE_EVENTS:
        if name == event:
            return cues
    return ()


def _event_range_pos(event: str) -> str:
    for name, _cues, pos in _DATE_EVENTS:
        if name == event:
            return pos
    return ""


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
                "question": question, "event": _date_event(q)}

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
    entity_set = set(entity)
    # Office-noun variants bind the same entity ("the
    # presidency is held by ..." answers a president question).
    for phrase in office_tokens(shape_info):
        for variant in _OFFICE_VARIANTS.get(phrase, ()):
            entity_set |= set(tokenize(variant))
    if structured_tokens & entity_set:
        return True
    claim_tokens = set(tokenize(claim_text or ""))
    return bool(claim_tokens & entity_set)


_SPAN_PATTERN = (r"[A-Z][a-z]+(?:\s+(?:[A-Z]\.?\s+)?"
                 r"[A-Z][a-z]+)*")


def _office_bound_persons(shape_info: dict, text: str) -> list:
    """Person spans bound to the asked office by a copula,
    title, or appositive link ("Trump is the 47th president",
    "the president is Trump", "President Trump"). A person
    merely mentioned near the office ("the president met
    Chancellor Scholz") is not bound."""
    offices = office_tokens(shape_info)
    if not offices or not text:
        return []
    entity = set(shape_info.get("entity_tokens") or [])
    # Office-noun variants name the same office in passive
    # constructions ("the presidency is held by ...").
    expanded = list(offices)
    for phrase in offices:
        expanded.extend(_OFFICE_VARIANTS.get(phrase, ()))
    office_alt = "|".join(re.escape(p) for p in expanded)
    title_alt = "|".join(
        re.escape(t) for t in _OFFICE_TITLES
        if t.lower() in offices)
    patterns = [
        rf"\b({_SPAN_PATTERN})\s+(?:is|was|serves as|became|"
        rf"remains)\s+(?:the\s+)?(?:\d+(?:st|nd|rd|th)\s+)?"
        rf"(?:and\s+)?(?:current\s+)?(?:{office_alt})\b",
        rf"\b(?:the\s+)?(?:current\s+)?(?:{office_alt})\s+"
        rf"(?:is|was)\s+({_SPAN_PATTERN})",
        rf"\b({_SPAN_PATTERN}),\s+(?:the\s+)?(?:{office_alt})\b",
        # Passive office holding: "the presidency is held by
        # Donald Trump", "the office of president is held by
        # ...", "Donald Trump holds the office of president".
        rf"\b(?:{office_alt})(?:\s+of\s+\w+)?\s+"
        rf"(?:is\s+|was\s+)?held\s+by\s+({_SPAN_PATTERN})",
        rf"\b({_SPAN_PATTERN})\s+(?:holds|held)\s+"
        rf"(?:the\s+)?(?:office\s+of\s+)?(?:{office_alt})\b",
    ]
    if title_alt:
        patterns.append(rf"\b(?:{title_alt})\s+({_SPAN_PATTERN})")
    records = []
    for index, pattern in enumerate(patterns):
        for m in re.finditer(pattern, text):
            # The appositive pattern (index 2, "X, the
            # president") requires a multi-token person
            # span: a lone capitalized word before the
            # comma is as often a place or institution
            # ("Constitution of Mexico, the president
            # heads..." bound "Mexico" as a person at the
            # v1.5.4 live gate).
            if index == 2 and len(tokenize(m.group(1))) < 2:
                continue
            record = _person_record(m.group(1), entity)
            if record:
                records.append(record)
    return records


def _role_noun_bound(shape_info: dict, text: str) -> bool:
    """A person span bound by a role noun in the same
    sentence as the asked entity ("Jane Austen was an
    English novelist known for Pride and Prejudice")."""
    if not text:
        return False
    entity = set(shape_info.get("entity_tokens") or [])
    noun_alt = "|".join(_ROLE_NOUNS)
    patterns = (
        rf"\b({_SPAN_PATTERN})\s+(?:is|was)\s+an?\s+"
        rf"(?:\w+\s+){{0,2}}?(?:{noun_alt})\b",
        rf"\b(?:{noun_alt})\s+({_SPAN_PATTERN})",
        rf"\b(?:{noun_alt})\s+(?:is|was)\s+({_SPAN_PATTERN})",
        rf"\b({_SPAN_PATTERN}),\s+(?:the\s+)?(?:{noun_alt})\b",
    )
    for sentence in re.split(r"[.!?]+", text):
        if entity and not (set(tokenize(sentence)) & entity):
            continue
        for pattern in patterns:
            for m in re.finditer(pattern, sentence):
                if _person_record(m.group(1), entity):
                    return True
    return False


# Capitalized possessive stems that are not persons:
# "the People's Republic" is not a person named People
# (found live at v1.5.4 gate: a China office description
# passed the person gate on "People's").
_NON_PERSON_POSSESSIVES = {
    "people", "peoples", "world", "nation", "national",
    "country", "state", "states", "city", "government",
    "republic", "kingdom", "empire", "company", "university",
    "school", "church", "party", "army", "navy", "court",
    "council", "committee", "children", "men", "women",
    "day", "year", "king", "queen", "earth", "sun", "moon",
    "god", "lord", "president", "senate", "congress",
    "house", "office", "capital", "history", "nature",
}


def _possessive_bound(shape_info: dict, text: str,
                      subject: str = "") -> bool:
    """ "Austen's Pride and Prejudice" — a possessive person
    bound to the asked entity in the same sentence. A
    possessive stem naming the claim's own subject place
    ("China's political system" on the President of China
    page) is the place itself, not a person."""
    if not text:
        return False
    entity = set(shape_info.get("entity_tokens") or [])
    if not entity:
        return False
    subject_tokens = set(tokenize(subject or ""))
    for sentence in re.split(r"[.!?]+", text):
        if not (set(tokenize(sentence)) & entity):
            continue
        for m in re.finditer(r"\b([A-Z][a-z]{2,})'s\b", sentence):
            stem = m.group(1).lower()
            if stem not in entity \
                    and stem not in subject_tokens \
                    and stem not in _NON_PERSON_POSSESSIVES:
                return True
    return False


def _has_person(shape_info: dict, text: str, subject: str,
                predicate: str, value: str) -> bool:
    """Role check (v1.5.4): presence of a person name is not
    an answer. The claim must bind a person to the asked
    role — a structured person value, an attribution
    (role verb / byline / office link via
    attribution_persons), a role-noun binding, or a
    possessive binding. "The Mona Lisa is housed in the
    Louvre Museum" names no painter and fails."""
    # Structured person fields: a value carried under an
    # author/person predicate is a person by construction.
    pred = _norm(predicate)
    if value and any(k in pred for k in
                     ("author", "inventor", "founder", "creator",
                      "artist", "person", "writer", "composer",
                      "director", "discoverer", "owner", "host")):
        return True
    # Current-office questions (v1.5.4 live gate): a past
    # holder binds a person to the office but does not
    # answer "current" — "It was successively held by Mao
    # Zedong" is related material, not the answer. With a
    # currency cue in the question, office answers must
    # bind person + office + currency.
    if office_tokens(shape_info):
        q_low = str(shape_info.get("question", "")).lower()
        if "current" in q_low or "incumbent" in q_low:
            if incumbent_bound(shape_info, text):
                return True
            # Structured office-holder values (a data API's
            # current holder field) answer by construction.
            if value and any(k in pred for k in
                             ("president", "office", "holder",
                              "head of state", "leader")):
                return bool(_person_spans(text or value))
            return False
    if attribution_persons(shape_info, text, subject,
                           predicate, value):
        return True
    if _role_noun_bound(shape_info, text):
        return True
    return _possessive_bound(shape_info, text, subject)


def incumbent_bound(shape_info: dict, text: str) -> bool:
    """Person + office + currency cue in one claim ("the
    47th and current president"): the incumbent assertion
    that should lead an office-holder answer."""
    if not _office_bound_persons(shape_info, text):
        return False
    lowered = (text or "").lower()
    offices = office_tokens(shape_info)
    office_alt = "|".join(re.escape(p) for p in offices) \
        if offices else ""
    # "is the" counts as currency only when it introduces
    # the office ("is the 47th president", "is the current
    # president") — "is the commander in chief" in an
    # office description is not an incumbent assertion
    # (v1.5.4 live gate: Mexico bound with no incumbent
    # named).
    is_the_office = bool(office_alt) and bool(re.search(
        rf"\bis the\s+(?:\d+(?:st|nd|rd|th)\s+)?"
        rf"(?:and\s+)?(?:current\s+)?(?:{office_alt})\b",
        lowered))
    # Title form ("President Donald Trump addressed...")
    # uses the office as a current title; with no past
    # marker in the claim, that is a currency assertion.
    title_alt = "|".join(
        re.escape(t) for t in _OFFICE_TITLES
        if t.lower() in offices)
    title_currency = bool(title_alt) and bool(re.search(
        rf"\b(?:{title_alt})\s+{_SPAN_PATTERN}", text or "")) \
        and not any(marker in lowered for marker in
                    ("was the", "former", "previous",
                     "served as", "ex-", "late "))
    # A bare ordinal is not currency ("was the 46th
    # president" is a past holder); ordinals count only
    # inside the is-the-office form above.
    return bool(
        "current" in lowered or "incumbent" in lowered
        or is_the_office
        or "serves as" in lowered
        # Present-tense holding is a currency assertion.
        or re.search(r"\bis held by\b", lowered)
        or re.search(r"\bholds\b", lowered)
        or title_currency)


def is_definitional(shape_info: dict, text: str) -> bool:
    """A one-sentence definition of the asked entity ("X is
    a measure of ...", "X refers to ..."): the summary a
    definition answer should lead with."""
    entity = set(shape_info.get("entity_tokens") or [])
    for sentence in re.split(r"[.!?]+", text or ""):
        lowered = f" {sentence.lower()} "
        if entity and not (set(tokenize(sentence)) & entity):
            continue
        if any(cue in lowered for cue in
               (" is a ", " is an ", " is the ", " refers to ",
                " means ", " is defined as ", " is known as ")):
            return True
    return False


# Competing quantity markers: a figure in a clause about
# area, votes, or money is not a population figure.
_POPULATION_COMPETING = {
    "square", "kilometers", "kilometres", "km", "area",
    "votes", "dollars", "usd", "percent", "goals", "points",
    "miles", "acres", "hectares",
}

# Dimensional units that bind a number to a dimensional
# attribute when directly adjacent ("8,849 m"). Units bind
# only their own dimension: a diameter in km does not
# answer a moons question.
_UNIT_BINDINGS = {
    "how tall": {"m", "ft", "feet", "meters", "metres",
                 "inches", "cm", "km"},
    "height": {"m", "ft", "feet", "meters", "metres",
               "inches", "cm", "km"},
    "how long": {"m", "ft", "feet", "meters", "metres",
                 "km", "miles", "years", "months", "days",
                 "hours", "minutes", "seconds"},
    "how far": {"m", "km", "miles", "meters", "metres",
                "kilometers", "kilometres"},
    "distance": {"m", "km", "miles", "meters", "metres",
                 "kilometers", "kilometres"},
    "weight": {"kg", "g", "grams", "lbs", "pounds", "oz",
               "tonnes", "tons"},
    "speed": {"mph", "km/h", "kmh", "knots"},
    "price": {"usd", "dollars", "eur", "euros", "gbp",
              "pounds"},
    "stock price": {"usd", "dollars"},
    "salary": {"usd", "dollars"},
    "how old": {"years", "year"},
    "age": {"years", "year"},
}

_NOUN_SYNONYMS = {
    "moon": {"satellite", "satellites"},
    "moons": {"satellite", "satellites"},
    "satellite": {"moon", "moons"},
    "satellites": {"moon", "moons"},
    "people": {"person", "inhabitants", "residents"},
    "children": {"child", "kids"},
    "cars": {"automobiles", "vehicles"},
    "countries": {"nations"},
}


def _noun_variants(noun: str) -> set:
    variants = {noun}
    if noun.endswith("ies") and len(noun) > 3:
        variants.add(noun[:-3] + "y")
    if noun.endswith("es"):
        variants.add(noun[:-2])
    if noun.endswith("s"):
        variants.add(noun[:-1])
    else:
        variants.add(noun + "s")
        variants.add(noun + "es")
    variants |= _NOUN_SYNONYMS.get(noun, set())
    return variants


def _asked_quantity_nouns(shape_info: dict) -> set:
    """The noun a how-many/how-much question counts ("how
    many moons" -> moon variants). The number must bind to
    this noun, not to any other quantity in the claim."""
    question = str(shape_info.get("question", "")).lower()
    tokens = tokenize(question)
    nouns = set()
    for i, tok in enumerate(tokens):
        if tok in ("many", "much") and i + 1 < len(tokens):
            nxt = tokens[i + 1]
            if nxt in ("does", "did", "is", "are", "was",
                       "were", "do", "has", "have"):
                continue
            nouns |= _noun_variants(nxt)
            if nxt in ("natural", "total", "different",
                       "known") and i + 2 < len(tokens):
                nouns |= _noun_variants(tokens[i + 2])
        if tok in ("number", "count") and i + 2 < len(tokens) \
                and tokens[i + 1] == "of":
            nouns |= _noun_variants(tokens[i + 2])
    return nouns


def _clause_around(haystack: str, start: int, end: int) -> str:
    lo = start
    while lo > 0 and haystack[lo - 1] not in ".!?;":
        lo -= 1
    hi = end
    while hi < len(haystack) and haystack[hi] not in ".!?;":
        hi += 1
    return haystack[lo:hi]


def _has_population(text: str, value: str,
                    predicate: str = "") -> bool:
    """A population figure is a non-year number bound to a
    population-context word in the same sentence (or a
    structured population value). Years are not
    populations: "native inhabitants ... in the second
    half of the 1900s" carries context and a number but
    no population figure — it answered an Atlantis-on-
    Mars control live at v1.5.3 before this binding. A
    bare five-plus-digit figure bound to the entity also
    reads as a population figure, unless its clause is
    about a competing quantity (area, votes, money)."""
    if _norm(predicate) == "population" and \
            _NUMBER_RE.search(value or ""):
        return True
    context = _QUANTITY_CONTEXTS["population"]
    haystack = f"{text} {value}"
    for sentence in re.split(r"[.!?]+", haystack):
        tokens = set(tokenize(sentence))
        candidates = _quantity_candidates(sentence)
        if not candidates:
            continue
        if tokens & context:
            for number, _s, end, is_word in candidates:
                if not is_word:
                    tail = sentence[end:end + 12].lower()
                    if any(w in tail for w in
                           ("million", "billion", "thousand")):
                        return True
                    raw_len = len(str(int(number))) \
                        if float(number).is_integer() else 0
                    if 1000 <= number <= 2099 \
                            and float(number).is_integer() \
                            and raw_len == 4:
                        continue  # a year, not a population
                return True
        elif not (tokens & _POPULATION_COMPETING) \
                and "$" not in sentence and "%" not in sentence:
            for number, _s, _e, is_word in candidates:
                if not is_word and number >= 10000:
                    return True
    return False


def _has_quantity(shape_info: dict, text: str, value: str,
                  predicate: str = "", subject: str = "") -> bool:
    """Attribute-bound quantity check (v1.5.4): the number
    must bind to the asked attribute — the named context
    word, the counted noun ("moons"), or a dimensional
    unit — in its own clause. A diameter in km does not
    answer a moons question; a bare year answers nothing."""
    attribute = shape_info.get("attribute", "")
    haystack = f"{text} {value}"
    if attribute == "version":
        # A version answers only when bound to the asked
        # package (a Python version is not a requests version).
        return bool(_version_values_bound(
            shape_info, text, subject, value, predicate))
    candidates = _quantity_candidates(haystack)
    if not candidates:
        return False
    if attribute == "population":
        return _has_population(text, value, predicate)
    # Structured values bind by construction: a short numeric
    # value under a predicate naming the attribute.
    pred_tokens = set(tokenize(predicate or ""))
    context = set(_QUANTITY_CONTEXTS.get(attribute, set()))
    if value and len(value) <= 30 and pred_tokens \
            and (attribute in pred_tokens
                 or pred_tokens & context):
        return True
    nouns = _asked_quantity_nouns(shape_info)
    bind_tokens = context | nouns
    units = _UNIT_BINDINGS.get(attribute, set())
    lowered = haystack.lower()
    for number, start, end, is_word in candidates:
        clause_tokens = set(tokenize(
            _clause_around(haystack, start, end)))
        if bind_tokens and clause_tokens & bind_tokens:
            return True
        tail = lowered[end:end + 14].lstrip()
        if units and any(tail.startswith(u)
                         and (len(tail) == len(u)
                              or not tail[len(u)].isalpha())
                         for u in units):
            return True
        if attribute in ("price", "stock price", "salary") \
                and ("$" in haystack[max(0, start - 2):start + 1]
                     or "usd" in clause_tokens):
            return True
        if not bind_tokens and not units:
            # No derivable binding target ("how much does it
            # cost"): any non-year number answers. A bare
            # year is not the quantity.
            if not is_word and 1000 <= number <= 2099 \
                    and float(number).is_integer() \
                    and len(str(int(number))) == 4:
                continue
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


def _era_year_value(number: str, era: str) -> str:
    """Canonical year string: BC/BCE years are negative
    ("27 BC" -> "-27"), AD/CE years plain."""
    if era.upper() in ("BC", "BCE"):
        return f"-{int(number)}"
    return str(int(number))


def _date_values(text: str) -> set:
    haystack = text or ""
    values = set(_YEAR_RE.findall(haystack)) \
        | set(_DATE_RE.findall(haystack))
    values |= {_era_year_value(m.group(1), m.group(2))
               for m in _ERA_YEAR_RE.finditer(haystack)}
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
        years |= {_era_year_value(m.group(1), m.group(2))
                  for m in _ERA_YEAR_RE.finditer(value)}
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
    # BC founding years ("Rome was founded in 753 BC"): an
    # era year in founding context.
    for sentence in re.split(r"[.!?]+", lowered):
        if not (set(tokenize(sentence)) & founding_set):
            continue
        for m in _ERA_YEAR_RE.finditer(sentence):
            years.add(_era_year_value(m.group(1), m.group(2)))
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


_RANGE_RE = re.compile(
    r"\b(\d{4})\s*(?:[–—-]|\bto\b)\s*(\d{4})\b")


def _event_years(text: str, event: str) -> set:
    """Years a claim binds to one event: a year sharing a
    clause with an event cue word, or the matching end of
    a lifespan/range claim (born = range start, died/ended
    = range end). A year bound to a different event (a
    publication year in a birth claim) does not count."""
    cues = set(_event_cues(event))
    pos = _event_range_pos(event)
    years = set()
    haystack = text or ""
    for sentence in re.split(r"[.!?]+", haystack):
        tokens = re.findall(
            r"[A-Za-z]+|\d{4}(?:-\d\d-\d\d)?|\d{1,4}\s*(?:BC|BCE|AD|CE)",
            sentence, re.IGNORECASE)
        lowered_tokens = [t.lower().replace(" ", "")
                          for t in tokens]
        year_at = {}
        for i, tok in enumerate(tokens):
            m = _ERA_YEAR_RE.fullmatch(tok.strip())
            if m:
                year_at[i] = _era_year_value(m.group(1), m.group(2))
            elif re.fullmatch(r"\d{4}(?:-\d\d-\d\d)?", tok):
                year_at[i] = tok[:4]
        cue_at = [i for i, tok in enumerate(lowered_tokens)
                  if tok in cues]
        for i, year in year_at.items():
            if any(abs(i - c) <= 8 for c in cue_at):
                years.add(year)
        if pos:
            for m in _RANGE_RE.finditer(sentence):
                years.add(m.group(1) if pos == "start"
                          else m.group(2))
            if pos == "start":
                for m in re.finditer(
                        r"\b(\d{4})\s*[–—-]\s*(?:present|now)\b",
                        sentence, re.IGNORECASE):
                    years.add(m.group(1))
    return years


def _has_date(shape_info: dict, text: str, predicate: str,
              value: str) -> bool:
    haystack = f"{text} {value}"
    if shape_info.get("attribute") == "founding":
        # A founding question asks for a founding year (see
        # founding_years for what counts).
        return bool(founding_years(text, predicate, value))
    event = shape_info.get("event") or ""
    if event:
        # Structured event values bind by construction.
        pred = _norm(predicate)
        if value and any(cue in pred
                         for cue in _event_cues(event)):
            return bool(_date_values(value))
        return bool(_event_years(haystack, event))
    return bool(_date_values(haystack))


def _place_span_ok(span: str, entity: set) -> bool:
    tokens = _span_tokens(span)
    stop = {"its", "the", "this", "that", "it", "a", "an",
            "what", "who", "where", "which"}
    return bool(tokens - entity) and not tokens <= stop


def _has_place(shape_info: dict, text: str, subject: str,
               predicate: str, value: str) -> bool:
    """Place role check (v1.5.4): a capitalized span is not
    a place answer. Capital questions need the capital
    role bound ("capital is X", "X is the capital");
    location questions need a location link (located in X,
    is in X, city of X). "France borders Belgium" and
    "designed by Gustave Eiffel" name places/people without
    answering where."""
    entity = set(shape_info.get("entity_tokens") or [])
    pred = _norm(predicate)
    if value and any(k in pred for k in
                     ("capital", "place", "location", "city",
                      "country", "region")):
        return True
    haystack = text or ""
    if shape_info.get("attribute") == "capital":
        patterns = (
            rf"\bcapital(?:\s+city)?\s*(?:is|:|,)?\s*"
            rf"({_SPAN_PATTERN})",
            rf"\b({_SPAN_PATTERN})\s+(?:is|was)\s+(?:the\s+)?"
            rf"(?:federal\s+)?capital\b",
            rf"\bcapital\b[^.]{{0,60}}?\bis\s+"
            rf"({_SPAN_PATTERN})",
            # Negated assertions still assert a capital
            # ("the capital is not Paris but Lyon"): the
            # gate passes them so contest/disagreement
            # machinery can judge them.
            rf"\bcapital\b[^.]{{0,80}}?\bis\s+not\s+"
            rf"(?:{_SPAN_PATTERN})\s+but\s+({_SPAN_PATTERN})",
            rf"\bcapital\b[^.]{{0,80}}?\bis\s+not\s+"
            rf"({_SPAN_PATTERN})",
        )
        for pattern in patterns:
            for m in re.finditer(pattern, haystack):
                if _place_span_ok(m.group(1), entity):
                    return True
        return False
    patterns = (
        rf"\b(?:located|situated|based|housed|displayed|"
        rf"stands|hangs|lies|sits|found)\s+(?:in|at|near)\s+"
        rf"({_SPAN_PATTERN})",
        rf"\b(?:is|are|was|were)\s+(?:in|at|near)\s+"
        rf"({_SPAN_PATTERN})",
        rf"\bcity of\s+({_SPAN_PATTERN})",
        rf"\b({_SPAN_PATTERN})\s+(?:is|was)\s+(?:the\s+)?"
        rf"(?:capital|located|situated)\b",
    )
    for pattern in patterns:
        for m in re.finditer(pattern, haystack):
            if _place_span_ok(m.group(1), entity):
                return True
    # Structured-ish prose rendering: "Eiffel Tower: Paris,
    # France" — entity, colon, place span.
    for sentence in re.split(r"[.!?]+", haystack):
        if ":" not in sentence:
            continue
        head, _sep, tail = sentence.partition(":")
        if entity and not (set(tokenize(head)) & entity):
            continue
        for m in re.finditer(rf"\b({_SPAN_PATTERN})", tail):
            if _place_span_ok(m.group(1), entity):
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


def _has_definition(shape_info: dict, text: str,
                    subject: str = "", predicate: str = "") -> bool:
    """A definition claim defines the entity: a definitional
    sentence (entity + definition cue in one sentence), or a
    structured description/definition field for the entity.
    Topical mention is not a definition — "frigate bird
    appears on the national Flag of Kiribati" mentions a
    national bird without defining "national bird" (found
    live at the v1.5.4 gate)."""
    entity = set(shape_info.get("entity_tokens") or [])
    tokens = [t for t in tokenize(text or "")
              if t not in _GENERIC and len(t) >= 3]
    if entity and not (set(tokens) & entity):
        return False
    novel = [t for t in tokens if t not in entity]
    if len(novel) < 2:
        return False
    if is_definitional(shape_info, text):
        return True
    # Structured description field whose subject IS the
    # entity (Wikidata "national bird: bird that is a
    # symbol of a nation"). Exact subject match: a
    # superset subject ("National Bird-Feeding Month:
    # United States heritage month") describes a
    # different entity that merely shares the words.
    pred = _norm(predicate)
    if pred in ("description", "definition") and entity:
        subject_tokens = set(tokenize(subject or ""))
        if entity == subject_tokens:
            # A description opening with a year or naming a
            # work's creator describes a work that shares
            # the name ("National Bird: 2016 film by ..."),
            # not the category the question asks about.
            value_text = str(text or "").split(":", 1)[-1] \
                .strip().lower()
            if re.match(r"\d{4}\b", value_text):
                return False
            if re.search(r"\b(film|book|song|album|novel|"
                         r"series|painting) by\b", value_text):
                return False
            return True
    return False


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
        return _has_definition(shape_info, claim_text,
                               subject, predicate)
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
        if shape_info.get("attribute") == "founding":
            return founding_years(text)
        event = shape_info.get("event") or ""
        if event:
            return _event_years(text, event)
        return _date_values(text)
    if shape == "quantity":
        attribute = shape_info.get("attribute", "")
        if attribute == "version":
            return _version_values(text)
        return {str(int(v)) if float(v).is_integer() else repr(v)
                for v in quantity_values(shape_info, text)}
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
    "credited", "led", "won", "owns", "owned", "hosts",
    "hosted", "plays", "played", "sang", "sings", "performed",
    "starred", "stars",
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
    (("owns", "owned", "owner"), ("owns", "owned")),
    (("hosts", "hosted", "host"), ("hosts", "hosted")),
    (("plays", "played", "actor", "actress"),
     ("plays", "played", "starred", "stars")),
    (("sang", "sings", "singer", "performed"),
     ("sang", "sings", "performed")),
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
                      "director", "discoverer", "owner", "host")
_ATTRIBUTION_WINDOW = 70


# Capitalized spans that are not persons: "Cold War, the
# president was often called..." bound "Cold War" as a
# person through the appositive office pattern (v1.5.4
# live gate). A span carrying one of these tokens is a
# place, event, institution, or abstraction — not a name.
_NON_PERSON_SPAN_TOKENS = {
    "war", "wars", "world", "states", "state", "republic",
    "kingdom", "empire", "union", "party", "council",
    "congress", "senate", "house", "court", "university",
    "school", "church", "army", "navy", "ocean", "sea",
    "river", "mountain", "city", "county", "district",
    "era", "age", "century", "dynasty", "revolution",
    "crisis", "depression", "recession", "pandemic",
    "island", "islands", "peninsula", "continent", "desert",
    "forest", "valley", "bay", "gulf", "cape", "lake",
    "people", "nation", "national", "country", "government",
    "office", "capital", "history", "nature", "day", "year",
    "god", "lord", "president", "senator", "minister",
    "secretary", "general", "major", "captain", "king",
    "queen", "prince", "princess", "pope", "saint",
    "commission", "military", "ministry", "department",
    "agency", "bureau", "administration", "assembly",
    "parliament", "institute", "institution", "foundation",
    "museum", "library", "league",
    "committee", "forces", "force", "services", "service",
    # Not stoplisted: corporation/company/bank — owner
    # questions legitimately answer with organizations
    # ("Fox News is owned by Fox Corporation").
}


def _person_record(span: str, entity: set) -> dict | None:
    tokens = [t for t in tokenize(span) if t not in entity]
    if not tokens:
        return None
    if set(tokens) & _NON_PERSON_SPAN_TOKENS:
        return None
    # A lone demonym is a population, not a person:
    # "elected ... by Iranians" bound "Iranians" as the
    # office-holder through the byline pattern (v1.5.4
    # live gate).
    if len(tokens) == 1 and tokens[0].endswith(
            ("ians", "eans", "icans", "ese")):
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
    # Office-holder binding (v1.5.4): a person bound to the
    # asked office by copula/title/appositive attributes
    # the office role.
    records.extend(_office_bound_persons(shape_info, text))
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
    # Counted-noun binding (v1.5.4): "how many moons" binds
    # numbers to the moons noun, so a diameter figure is
    # not a moons assertion.
    nouns = _asked_quantity_nouns(shape_info)
    if nouns and attribute not in ("exchange rate", "rate"):
        context = context | nouns
    for number, start, end, is_word in _quantity_candidates(haystack):
        raw = haystack[start:end]
        if not is_word and 1000 <= number <= 2099 \
                and number == int(number) and "." not in raw:
            continue  # a year, not the quantity
        if not is_word:
            tail = lowered[end:end + 14].lstrip()
            for word, scale in magnitudes.items():
                if tail.startswith(word):
                    number *= scale
                    break
        if context:
            # The context word must share the number's clause:
            # "26 states ... population of 214 million" does
            # not make 26 a population assertion.
            lo = max(0, start - 30)
            hi = end + 30
            window = lowered[lo:hi]
            clause = window
            clause_start = 0
            for boundary in (".", ";"):
                if boundary in window:
                    before = window.rfind(boundary, 0, start - lo)
                    after = window.find(boundary, end - lo)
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
                            lowered[end:end + 14]):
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
