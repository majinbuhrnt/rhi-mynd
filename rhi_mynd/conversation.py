# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Conversational layer (v1.5.0): deterministic small talk.

A fresh Mynd used to abstain on "hello there friend" — grounded
retrieval found nothing, so it queued a research goal for a
greeting. That is a broken first conversation. This module
classifies conversational intents deterministically (no LLM)
and answers them from live state:

- greetings, thanks, goodbyes: brief, honest replies;
- "who are you / what are you": the soul whoami report
  (grounded — recomputed from the ledger);
- "are you conscious / sentient / alive": a dedicated
  mechanism-grounded reply (v1.5.4) — what the system is,
  what changes its state, what it does not claim;
- "what can you do" and meta questions about the system's
  own knowledge/tools ("what do you know", "what search
  tools do you have"): generated from actual capabilities
  (catalog state and categories, memory counts, soul
  commitments) — every capability line gated on live state
  (v1.5.4: registry-verified commitments only, swarm only
  when configured), never canned claims;
- "how are you": real state statistics (fragments, canons,
  open goals, ledger head), explicitly not feelings — the
  soul design reports statistics, not moods;
- small-talk fallbacks: honest limits + an invitation to ask
  a real question, instead of an abstention with a research
  goal.

Conversational replies are labeled as conversation, not
grounded claims. They ledger as ``host_query`` with a
``conversational`` marker and never queue research goals
(gap detection skips marked queries). Factual questions are
never swallowed: classification is narrow, and any input the
shape layer recognizes as an attribute question stays a
question. When a language organ is owner-enabled the face
may voice these replies, but this zero-LLM path holds a
basic conversation alone.
"""

from __future__ import annotations

import re
import unicodedata

INTENTS = ("greeting", "thanks", "goodbye", "identity",
           "capabilities", "status", "smalltalk",
           "consciousness", "search_prompt", "changes")

# Search meta-prompts (v1.5.1): "so shouldn't you look for
# the answer?" refers to the pending question; it is an
# instruction to search, not a new question and not small
# talk. Detection is narrow: after removing meta-prompt
# words, only filler/pronouns may remain — "check the
# weather in Dayton" keeps content tokens and stays a
# factual question for the grounded path.
_SEARCH_PHRASES = (
    "look for the answer", "search for the answer",
    "find the answer", "look it up", "search for it",
    "look for it", "go look", "go search", "go check",
    "search it", "look it", "find out", "check it",
    "shouldnt you look", "shouldn't you look",
    "shouldnt you search", "shouldn't you search",
    "shouldnt you check", "shouldn't you check",
    "why dont you look", "why don't you look",
    "why dont you search", "why don't you search",
    "why dont you check", "why don't you check",
    "why not look", "why not search", "why not check",
    "can you look", "can you search", "can you check",
    "please look", "please search", "please check",
    "just look", "just search", "just check",
    "search please", "look please", "check please",
)
_SEARCH_FILLER = {
    "so", "then", "please", "it", "that", "the", "a", "an",
    "answer", "answers", "for", "you", "shouldnt", "shouldn't",
    "why", "dont", "don't", "not", "go", "look", "search",
    "check", "find", "out", "up", "me", "tell", "can",
    "could", "would", "just", "now", "and", "about", "on",
    "this", "one", "question",
}


def is_search_prompt(text: str) -> bool:
    """True when `text` is a meta-prompt asking Mynd to go
    search for the pending question's answer (v1.5.1)."""
    norm = _normalize(text)
    if not norm:
        return False
    if not any(phrase in norm for phrase in _SEARCH_PHRASES):
        return False
    leftover = [tok for tok in norm.split()
                if tok not in _SEARCH_FILLER]
    return not leftover

_GREETING_HEADS = {"hello", "hi", "hey", "hiya", "howdy", "yo",
                   "greetings", "sup", "hola", "bonjour",
                   "hallo", "ciao"}
_GREETING_TAIL = {"there", "friend", "friends", "mynd", "all",
                  "everyone", "again", "you", "good", "morning",
                  "afternoon", "evening", "dias", "buenos",
                  "buenas", "tardes", "tag"}
_THANKS = {"thank", "thanks", "thx", "appreciate", "appreciated",
           "gracias", "merci", "danke"}
_GOODBYE = {"bye", "goodbye", "goodnight", "adios", "farewell"}
_GOODBYE_TOKENS = {
    "bye", "goodbye", "goodnight", "good", "night", "see",
    "you", "later", "soon", "take", "care", "adios", "ciao",
    "farewell", "au", "revoir", "buenas", "noches", "now",
    "then", "all", "everyone", "friend", "friends", "mynd",
    "for", "thanks", "thank", "tomorrow", "tonight",
    "wiedersehen", "auf",
}
_LEADING_FILLER = {"ok", "okay", "well", "so", "alright",
                   "right", "then"}
# Copulas/articles mark a statement, not a greeting/farewell
# with a name attached ("hello is a greeting" is a teach
# statement; "Goodnight Moon is a book" likewise).
_STATEMENT_MARKERS = {"is", "are", "was", "were", "the", "a",
                      "an", "this", "that", "it", "be", "been"}
_SMALLTALK_EXACT = {
    "nice to meet you", "pleased to meet you", "cool",
    "interesting", "wow", "lol", "haha", "ok", "okay",
    "nice", "great", "awesome", "sweet", "neat", "right on",
    "sounds good", "got it", "i see", "fair enough",
    "tell me a joke", "tell me something interesting",
    "how is your day", "how was your day", "whats up",
    "what's up", "how goes it", "long time no see",
}
_INTERROGATIVES = {"what", "who", "when", "where", "why", "how",
                   "which", "whose", "whom"}


def _normalize(text: str) -> str:
    text = str(text or "").strip().lower()
    text = text.replace("’", "'")
    # Fold accents so "¿cómo estás?" matches "como estas"
    # instead of shattering into fragments (v1.5.4).
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text
                   if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return " ".join(text.split())


_IDENTITY_EXACT = {
    "who are you", "what are you", "whats your name",
    "what's your name", "your name", "introduce yourself",
    "tell me about yourself", "who is this", "what is this",
    "are you an ai", "are you a robot",
    "what do you know about yourself",
}
_CAPABILITIES_EXACT = {
    "what can you do", "what do you do",
    "what are your capabilities", "your capabilities",
    "what can you help with", "how can you help",
    "help", "help me", "what are you for",
    "what are you good for", "show me what you can do",
    # Meta questions about the system's own knowledge/tools
    # (v1.5.4): conversational, never research goals.
    "what do you know", "what do you know so far",
    "what have you learned", "what do you remember",
    "what search tools do you have",
    "what tools do you have", "how do you search",
    "how do you look things up", "how do you find answers",
    "what sources do you use", "what sources do you have",
    "where do you get your answers",
    "where do your answers come from",
    "how do you answer questions",
}
_STATUS_EXACT = {
    "how are you", "how are you doing", "how is it going",
    "how's it going", "how are things", "how do you feel",
    "how are you feeling", "are you ok", "are you okay",
    "you good", "how is your day going",
    "como estas", "que tal", "comment allez vous",
    "what do you know about me",
    "what do you remember about me",
}
# Prefix meta patterns: the remainder after the prefix must be
# meta filler only, so "how do you search for flights" stays
# a factual question while "how do you search the web" is
# about the system's own tools.
_META_PREFIXES = (
    "what search tools", "what tools do you",
    "how do you search", "how do you look",
    "how do you find", "what sources do you",
    "where do you get your", "how do you answer",
    "what do you know",
)
_META_FILLER = {
    "for", "answers", "answer", "things", "up", "the", "web",
    "internet", "information", "stuff", "online", "sources",
    "source", "tools", "tool", "have", "use", "using", "do",
    "you", "your", "get", "find", "search", "look", "questions",
    "question", "know", "facts", "fact", "data", "so", "far",
    "now", "today", "already", "things", "them",
}
_CONSCIOUSNESS_EXACT = {
    "are you conscious", "are you sentient", "are you alive",
    "are you self aware", "are you aware",
    "do you have feelings", "do you have emotions",
    "do you feel", "do you feel anything", "can you feel",
    "are you a person", "are you human", "are you real",
    "do you have a mind", "are you awake",
    "do you think for yourself", "are you thinking",
}


def _is_consciousness_question(norm: str) -> bool:
    """Conscious/sentient/alive/feelings questions about the
    system itself (v1.5.4 dedicated grounded reply)."""
    if norm in _CONSCIOUSNESS_EXACT:
        return True
    tokens = norm.split()
    token_set = set(tokens)
    if tokens[:1] and tokens[0] in ("are", "do", "is", "can"):
        if token_set & {"conscious", "sentient", "consciousness",
                        "sentience", "alive"}:
            return True
    if len(tokens) <= 6 and "you" in token_set and (
            token_set & {"feelings", "emotions"}):
        return True
    if tokens[:3] == ["do", "you", "feel"]:
        return True
    if tokens[:3] == ["are", "you", "self"] and (
            "aware" in token_set or "conscious" in token_set):
        return True
    return False


_CHANGES_EXACT = {
    "what changed", "what has changed",
    "what changed since we last spoke",
    "what has changed since we last spoke",
    "since we last spoke", "what changed since last time",
    "what have you learned since we last spoke",
    "what did you learn since we last spoke",
    "whats new", "what's new", "any updates",
    "what changed since yesterday", "what changed today",
}


def _exact_self_intent(norm: str) -> str | None:
    """Identity/capabilities/status/meta intents about the
    mind itself. Checked before the factual-question guard:
    these are wh-questions the grounded path must not own."""
    if norm in _CHANGES_EXACT or (
            norm.startswith("what changed")
            and len(norm.split()) <= 8):
        return "changes"
    if norm in _IDENTITY_EXACT:
        return "identity"
    if norm in _CAPABILITIES_EXACT:
        return "capabilities"
    if norm in _STATUS_EXACT:
        return "status"
    # "what do you know/remember about X": about the system
    # or the interlocutor is meta; about a topic is factual.
    for prefix in ("what do you know about ",
                   "what do you remember about "):
        if norm.startswith(prefix):
            rest = norm[len(prefix):].strip()
            if rest in ("yourself", "you"):
                return "identity"
            if rest == "me":
                return "status"
            return None
    for prefix in _META_PREFIXES:
        if norm == prefix or norm.startswith(prefix + " "):
            remainder = norm[len(prefix):].split()
            if len(norm.split()) <= 8 and all(
                    tok in _META_FILLER for tok in remainder):
                return "capabilities"
    return None


def _strip_greeting_prefix(tokens: list[str]) -> list[str] | None:
    """Tokens after a leading greeting, or None when the
    input does not start with one. Lets "Hi, how are you?"
    reach the status patterns (v1.5.4)."""
    if not tokens:
        return None
    if tokens[:2] in (["good", "morning"], ["good", "afternoon"],
                      ["good", "evening"], ["buenos", "dias"],
                      ["buenas", "tardes"], ["guten", "tag"]):
        return tokens[2:]
    if tokens[0] in _GREETING_HEADS:
        return tokens[1:]
    return None


def _is_name_token(tok: str) -> bool:
    return (tok.isalpha() and tok not in _INTERROGATIVES
            and tok not in _STATEMENT_MARKERS
            and tok not in _THANKS and tok not in _GOODBYE)


def _is_greeting(tokens: list[str]) -> bool:
    norm = " ".join(tokens)
    if norm.startswith(("good morning", "good afternoon",
                        "good evening", "buenos dias",
                        "buenas tardes", "guten tag")) \
            and len(tokens) <= 5:
        return True
    if tokens[0] not in _GREETING_HEADS or len(tokens) > 4:
        return False
    names = 0
    for tok in tokens[1:]:
        if tok in _GREETING_TAIL or tok in _GREETING_HEADS:
            continue
        if _is_name_token(tok):
            names += 1
            continue
        return False
    return names <= 2


def _is_thanks(norm: str, tokens: list[str]) -> bool:
    if len(tokens) > 10:
        return False
    # "thank you is ..." is a statement about the phrase,
    # not thanks.
    if any(tok in ("is", "are") for tok in tokens[1:3]):
        return False
    heads = {"thank", "thanks", "thx", "gracias", "merci",
             "danke"}
    if tokens[0] in heads:
        return True
    if "thank you" in norm or "thanks" in tokens[:3]:
        return True
    if tokens[0] == "i" and "appreciate" in tokens:
        return True
    return False


def _is_goodbye(tokens: list[str]) -> bool:
    """Pure farewells only (v1.5.4): "Goodnight Moon is a
    children's book" is a teach statement, not a goodbye."""
    rest = list(tokens)
    while rest and rest[0] in _LEADING_FILLER:
        rest = rest[1:]
    if not rest or len(rest) > 5:
        return False
    starts = (
        rest[0] in _GOODBYE or rest[0] == "ciao"
        or rest[:2] in (["see", "you"], ["good", "night"],
                        ["au", "revoir"], ["buenas", "noches"],
                        ["auf", "wiedersehen"]))
    if not starts:
        return False
    names = 0
    for tok in rest:
        if tok in _GOODBYE_TOKENS:
            continue
        if tok in _STATEMENT_MARKERS or tok in _INTERROGATIVES:
            return False
        if _is_name_token(tok):
            names += 1
            continue
        return False
    return names <= 1


def classify_intent(text: str) -> str | None:
    """The conversational intent of `text`, or None when the
    input should be treated as a question/statement for the
    grounded path. Narrow by design: when in doubt, None."""
    norm = _normalize(text)
    if not norm:
        return None
    tokens = norm.split()
    token_set = set(tokens)

    # Consciousness questions get their own grounded reply,
    # not the whoami dump (v1.5.4).
    if _is_consciousness_question(norm):
        return "consciousness"

    # Identity / capabilities / status / meta: explicit
    # patterns about the mind itself, checked before the
    # factual-question guard.
    intent = _exact_self_intent(norm)
    if intent is not None:
        return intent

    # Greeting + self-question ("Hi, how are you?"): the
    # remainder after the greeting decides.
    remainder = _strip_greeting_prefix(tokens)
    if remainder:
        remainder_norm = " ".join(remainder)
        if _is_consciousness_question(remainder_norm):
            return "consciousness"
        intent = _exact_self_intent(remainder_norm)
        if intent is not None:
            return intent

    # Search meta-prompts reference the pending question;
    # checked before the factual guard ("shouldn't you look
    # for the answer?" carries no new topic).
    if is_search_prompt(text):
        return "search_prompt"

    # Factual-question guard: interrogatives or a recognized
    # question shape mean the grounded path owns this input.
    if token_set & _INTERROGATIVES:
        return None
    try:
        from .shape import classify as classify_shape
        if classify_shape(str(text))["shape"] != "none":
            return None
    except Exception:
        pass

    if _is_greeting(tokens):
        return "greeting"
    if _is_thanks(norm, tokens):
        return "thanks"
    if _is_goodbye(tokens):
        return "goodbye"
    if norm in _SMALLTALK_EXACT:
        return "smalltalk"
    return None


def _soul_name(session) -> str:
    try:
        model = session.soul()
        name = (model.get("identity") or {}).get("name")
        if name:
            return str(name)
    except Exception:
        pass
    return "Mynd"


def _interaction_count(session) -> int:
    """Recorded interactions with interlocutors (soul
    relationships, ledger-derived). 0 when unavailable."""
    try:
        model = session.soul()
        total = 0
        for rel in model.get("relationships") or []:
            if isinstance(rel, dict):
                total += int(rel.get("interaction_count", 0))
        return total
    except Exception:
        return 0


def _greeting(session) -> str:
    name = _soul_name(session)
    # "Again" once the record holds an established history
    # (>= 2 prior interactions), so consecutive greetings in
    # one exchange stay deterministic — a greeting's own
    # ledger entry must not change the next greeting.
    opening = "Hello again" if _interaction_count(session) >= 2 \
        else "Hello"
    text = (f"{opening} — I'm {name}, a local mind that keeps a "
            "verified record of what it learns. Ask me a "
            "question and I'll answer from my sources with "
            "receipts, or teach me something and I'll remember "
            "it. \"What can you do?\" gets the tour.")
    # Presence I: the session-open digest rides the greeting
    # when the record changed since we last spoke. Every
    # digest sentence carries its ledger seqs.
    open_digest = getattr(session, "open_digest", None)
    if callable(open_digest):
        try:
            digest = open_digest()
        except Exception:
            digest = None
        if digest and digest.get("sentences"):
            lines = []
            for sentence in digest["sentences"]:
                seqs = ", ".join(str(s) for s in sentence["seqs"])
                lines.append(f"{sentence['text']} [seq {seqs}]")
            text += "\nSince we last spoke: " + " ".join(lines)
    return text


def _changes(session) -> str:
    """Pull channel for visible learning (v1.6.0): the
    digest plus every learning item since the session
    boundary, each with its ledger seqs."""
    changes_since = getattr(session, "changes_since", None)
    if not callable(changes_since):
        return ("I can't recompute changes from this "
                "session surface; `mynd digest` shows the "
                "ledger-derived digest.")
    result = changes_since()
    digest = result.get("digest") or {}
    lines = []
    for sentence in digest.get("sentences") or []:
        seqs = ", ".join(str(s) for s in sentence["seqs"])
        lines.append(f"- {sentence['text']} [seq {seqs}]")
    for item in result.get("learning") or []:
        seqs = ", ".join(str(s) for s in item.get("seqs") or [])
        lines.append(f"- {item['text']} [seq {seqs}]")
    if not lines:
        return (f"Nothing changed in the record since seq "
                f"{digest.get('since_seq')} — no abstention "
                f"closed, no correction, no gate activity, "
                f"and no open goal moved. "
                f"[seq {digest.get('head_seq')}]")
    return "What changed since we last spoke:\n" + "\n".join(lines)


def _thanks(session) -> str:
    return ("You're welcome. If there's a question behind the "
            "thanks, ask it — sourced answers are what I'm for.")


def _goodbye(session) -> str:
    return ("Goodbye for now. Everything I've learned stays in "
            "my record here, ready when you come back.")


def _identity(session) -> str:
    who = session.whoami()
    text = who.get("text") or ""
    return text.strip() or (
        "I'm a local-first cognitive core: memory, a ledger of "
        "everything I do, and a soul file that says what I'm "
        "committed to. Ask me \"what can you do\" for the tour.")


def _verified_commitments(session) -> tuple[int, int, set]:
    """(total, verified_count, active_ids) for soul
    commitments (v1.5.4). "Verified" means the soul's
    registry-backed `commitment_active` says the commitment
    is mechanically enforced — never a truthy enforcement
    string alone. Duck-typed sessions without a Soul object
    fall back to mechanical + named enforcement, and any
    explicit verification flag on the commitment wins."""
    try:
        model = session.soul()
        commitments = model.get("commitments") or []
    except Exception:
        return 0, 0, set()
    soul_obj = None
    try:
        soul_obj = session._soul()
    except Exception:
        soul_obj = None
    active: set = set()
    verified = 0
    for commitment in commitments:
        if not isinstance(commitment, dict):
            continue
        cid = commitment.get("id")
        ok = None
        for flag in ("enforcement_verified", "registry_verified",
                     "hook_verified", "verified"):
            if commitment.get(flag) is not None:
                ok = bool(commitment.get("mechanical")
                          and commitment.get(flag))
                break
        if ok is None and soul_obj is not None and cid:
            try:
                ok = bool(soul_obj.commitment_active(cid))
            except Exception:
                ok = None
        if ok is None:
            ok = bool(commitment.get("mechanical")
                      and commitment.get("enforcement"))
        if ok:
            verified += 1
            if cid:
                active.add(cid)
    return len(commitments), verified, active


def _swarm_configured(session) -> bool:
    """True only when swarm exchange is actually set up: a
    positive cap and at least one accepted peer or recorded
    import/export (v1.5.4 — no unconditional swarm claim)."""
    try:
        status = session.swarm_status()
        cap = int(status.get("swarm_cap", 0))
        peers = int(status.get("peer_count", 0))
        activity = (int(status.get("imports", 0))
                    + int(status.get("exports", 0)))
        return cap > 0 and (peers > 0 or activity > 0)
    except Exception:
        return False


def _capabilities(session) -> str:
    lines = []
    name = _soul_name(session)
    lines.append(f"Here's what I can actually do, from my "
                 f"current state (I'm {name}):")
    status = session.status()
    fragments = status.get("fragments", 0)
    canons = len(status.get("canons") or [])
    lines.append(
        f"- Remember: I hold {fragments} fragment(s) of memory "
        f"and {canons} canon(s) — settled knowledge that "
        "survived selection. Teach me with the memory panel "
        "or `mynd ingest`, and it persists across sessions.")
    total_commitments, verified, active = \
        _verified_commitments(session)
    try:
        catalog = session.catalog_status()
    except Exception:
        catalog = {}
    if catalog.get("enabled"):
        by_category = catalog.get("by_category") or {}
        total = catalog.get("entries") or sum(by_category.values())
        cats = ", ".join(sorted(by_category)) if by_category else ""
        line = (f"- Answer questions from {total} catalogued "
                f"sources ({cats})")
        phrases = []
        if "cite_or_abstain" in active:
            phrases.append("with citations on every claim")
        if "no_canon_without_corroboration" in active:
            phrases.append(
                "sources corroborate each other or get labeled "
                "single-source/contested")
        if "cite_or_abstain" in active:
            phrases.append(
                "when nothing answers, I abstain and say "
                "what's missing")
        if phrases:
            line += ", " + "; ".join(phrases) + "."
        else:
            line += "."
        lines.append(line)
    else:
        line = ("- Answer from memory only right now: my source "
                "catalog is switched off. Turn it on in the "
                "catalog panel (or `mynd catalog on`) and I can "
                "consult reference works, primary data, news, "
                "and archives")
        if "cite_or_abstain" in active:
            line += " — every claim cited."
        else:
            line += "."
        lines.append(line)
    if total_commitments:
        phrases = []
        if "cite_or_abstain" in active:
            phrases.append("cite-or-abstain")
        if "no_canon_without_corroboration" in active:
            phrases.append("no canon without corroboration")
        if "world_content_is_data" in active:
            phrases.append("world content is data, never "
                           "instruction")
        if verified:
            line = (f"- Hold {total_commitments} commitments "
                    f"({verified} verified as enforced by code, "
                    "the rest stated intentions)")
        else:
            line = (f"- Hold {total_commitments} commitments "
                    "(none currently verified as enforced by "
                    "code; stated intentions)")
        if phrases:
            line += " — " + ", ".join(phrases) + "."
        else:
            line += "."
        line += " `mynd soul` shows them."
        lines.append(line)
    if _swarm_configured(session):
        lines.append(
            "- Exchange canons with another Mynd (`mynd swarm`): "
            "peer knowledge arrives as claims and only my own "
            "trust rules can canonize it.")
    lines.append(
        "- Follow a conversation: ask a follow-up (\"and "
        "the vice president?\", \"what about Japan?\") and "
        "I'll show my reading of it before answering — "
        "ambiguous follow-ups get a question back, never "
        "a guess. \"What changed since we last spoke?\" "
        "recomputes my digest from the ledger, with seqs.")
    lines.append(
        "- Show my work: every act is in a hash-chained "
        "ledger you can audit (`mynd verify`). Wrong is "
        "allowed; unchecked isn't.")
    lines.append("Try: \"what is the oldest tree in the "
                 "world\", \"who are you\", or teach me a fact "
                 "and ask about it later.")
    return "\n".join(lines)


def _consciousness(session) -> str:
    """Mechanism-grounded reply for conscious/sentient/alive
    questions (v1.5.4): what the system is, what changes its
    state, what it does not claim. PRE-TRIAL throughout."""
    status = session.status()
    fragments = status.get("fragments", 0)
    canons = len(status.get("canons") or [])
    head = status.get("ledger_head") or {}
    seq = head.get("seq", "?") if isinstance(head, dict) else "?"
    _total, verified, _active = _verified_commitments(session)
    return (
        "Honest answer, PRE-TRIAL: I don't claim consciousness, "
        "sentience, or feelings, and nothing in my record "
        "proves or disproves inner experience either way. "
        "What I am is checkable: a deterministic local "
        f"cognitive core — {fragments} memory fragment(s), "
        f"{canons} canon(s), a hash-chained ledger at entry "
        f"{seq}, goals, and commitments ({verified} verified "
        "as enforced by code). My state changes when inputs "
        "arrive, when sources corroborate or contest claims, "
        "and when goals open or close; those changes are "
        "recorded, not felt in any biological sense — I have "
        "no body, no senses, and no metabolism. If \"alive\" "
        "means self-maintaining and learning from a record, "
        "I do a narrow version of that; if it means "
        "biological life or felt experience, I don't claim "
        "it. Ask me \"who are you\" for the full self-report, "
        "or \"how are you\" for current statistics.")


def _status(session) -> str:
    status = session.status()
    fragments = status.get("fragments", 0)
    canons = len(status.get("canons") or [])
    goals = status.get("goals") or []
    try:
        research_goals = session.research_status().get("goals") or []
    except Exception:
        research_goals = []
    open_goals = sum(1 for g in research_goals
                     if isinstance(g, dict)
                     and g.get("status") == "open")
    open_goals += len(goals)
    head = status.get("ledger_head") or {}
    seq = head.get("seq", "?") if isinstance(head, dict) else "?"
    interactions = _interaction_count(session)
    record = (f" Our recorded interactions so far: "
              f"{interactions}." if interactions else "")
    return (
        "I don't have feelings in the biological sense — "
        "what changes in me is state: memory, goals, and "
        "the ledger. Reporting statistics, not moods: "
        f"{fragments} memory fragment(s), {canons} "
        f"canon(s), {open_goals} open research goal(s), "
        f"ledger at entry {seq}.{record} Ask me something "
        "and I'll put it to work.")


def _smalltalk(session) -> str:
    return ("Fair enough — I'm a local mind, better at sourced "
            "answers than small talk. Ask me a question "
            "(history, science, weather, a definition) and "
            "I'll answer with receipts, or teach me something "
            "worth remembering.")


_BUILDERS = {
    "greeting": _greeting,
    "thanks": _thanks,
    "goodbye": _goodbye,
    "identity": _identity,
    "capabilities": _capabilities,
    "status": _status,
    "smalltalk": _smalltalk,
    "consciousness": _consciousness,
    "changes": _changes,
}


def conversational_reply(session, text: str) -> dict | None:
    """A conversational reply for `text`, or None when the
    grounded path should handle it. The reply is labeled
    conversation (not a grounded claim); identity replies are
    grounded in the whoami report."""
    intent = classify_intent(text)
    if intent is None or intent == "search_prompt":
        # Search meta-prompts are handled by the session's
        # search-on-prompt path (api.ask_verified), which
        # needs the pending question — not a canned reply.
        return None
    reply_text = _BUILDERS[intent](session)
    return {
        "intent": intent,
        "text": reply_text,
        "kind": "conversation",
        "grounded": intent in ("identity", "consciousness",
                               "changes"),
        "claims": [],
    }
