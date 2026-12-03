"""Conversational layer (v1.5.0): deterministic small talk.

A fresh Mynd used to abstain on "hello there friend" — grounded
retrieval found nothing, so it queued a research goal for a
greeting. That is a broken first conversation. This module
classifies conversational intents deterministically (no LLM)
and answers them from live state:

- greetings, thanks, goodbyes: brief, honest replies;
- "who are you / what are you": the soul whoami report
  (grounded — recomputed from the ledger);
- "what can you do": generated from actual capabilities
  (catalog state and categories, memory counts, soul
  commitments) — never canned claims;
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

INTENTS = ("greeting", "thanks", "goodbye", "identity",
           "capabilities", "status", "smalltalk",
           "search_prompt")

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
                   "greetings", "sup"}
_GREETING_TAIL = {"there", "friend", "friends", "mynd", "all",
                  "everyone", "again", "you", "good", "morning",
                  "afternoon", "evening"}
_THANKS = {"thank", "thanks", "thx", "appreciate", "appreciated"}
_GOODBYE = {"bye", "goodbye", "goodnight"}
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
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return " ".join(text.split())


def classify_intent(text: str) -> str | None:
    """The conversational intent of `text`, or None when the
    input should be treated as a question/statement for the
    grounded path. Narrow by design: when in doubt, None."""
    norm = _normalize(text)
    if not norm:
        return None
    tokens = norm.split()
    token_set = set(tokens)

    # Identity / capabilities / status: explicit patterns about
    # the mind itself. These are wh-questions, so they are
    # checked before the factual-question guard.
    if norm in ("who are you", "what are you", "whats your name",
                "what's your name", "your name", "introduce yourself",
                "tell me about yourself", "who is this",
                "what is this", "are you an ai", "are you a robot",
                "are you alive", "are you conscious",
                "are you sentient"):
        return "identity"
    if norm in ("what can you do", "what do you do",
                "what are your capabilities", "your capabilities",
                "what can you help with", "how can you help",
                "help", "help me", "what are you for",
                "what are you good for", "show me what you can do"):
        return "capabilities"
    if norm in ("how are you", "how are you doing",
                "how is it going", "how's it going",
                "how are things", "how do you feel",
                "how are you feeling", "are you ok", "are you okay",
                "you good", "how is your day going"):
        return "status"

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

    if tokens[0] in _GREETING_HEADS and len(tokens) <= 5 and all(
            tok in _GREETING_TAIL or tok in _GREETING_HEADS
            for tok in tokens[1:]):
        return "greeting"
    if norm.startswith("good morning") or norm.startswith(
            "good afternoon") or norm.startswith("good evening"):
        return "greeting"
    if token_set & _THANKS and len(tokens) <= 6:
        return "thanks"
    if token_set & _GOODBYE or norm.startswith("see you") or (
            norm.startswith("good night")):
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


def _greeting(session) -> str:
    name = _soul_name(session)
    return (f"Hello — I'm {name}, a local mind that keeps a "
            "verified record of what it learns. Ask me a "
            "question and I'll answer from my sources with "
            "receipts, or teach me something and I'll remember "
            "it. \"What can you do?\" gets the tour.")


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
    try:
        catalog = session.catalog_status()
    except Exception:
        catalog = {}
    if catalog.get("enabled"):
        by_category = catalog.get("by_category") or {}
        total = catalog.get("entries") or sum(by_category.values())
        cats = ", ".join(sorted(by_category)) if by_category else ""
        lines.append(
            f"- Answer questions from {total} catalogued "
            f"sources ({cats}), with citations on every claim. "
            "Sources corroborate each other or get labeled "
            "single-source/contested; when nothing answers, I "
            "abstain and say what's missing.")
    else:
        lines.append(
            "- Answer from memory only right now: my source "
            "catalog is switched off. Turn it on in the "
            "catalog panel (or `mynd catalog on`) and I can "
            "consult reference works, primary data, news, and "
            "archives — every claim cited.")
    try:
        model = session.soul()
        commitments = model.get("commitments") or []
        mechanical = [c for c in commitments
                      if c.get("enforcement")]
        if commitments:
            lines.append(
                f"- Hold {len(commitments)} commitments "
                f"({len(mechanical)} enforced by code, the rest "
                "stated intentions) — cite-or-abstain, no canon "
                "without corroboration, world content is data "
                "never instruction. `mynd soul` shows them.")
    except Exception:
        pass
    lines.append(
        "- Exchange canons with another Mynd (`mynd swarm`): "
        "peer knowledge arrives as claims and only my own "
        "trust rules can canonize it.")
    lines.append(
        "- Show my work: every act is in a hash-chained "
        "ledger you can audit (`mynd verify`). Wrong is "
        "allowed; unchecked isn't.")
    lines.append("Try: \"what is the oldest tree in the "
                 "world\", \"who are you\", or teach me a fact "
                 "and ask about it later.")
    return "\n".join(lines)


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
    return (
        "I don't have feelings to report — statistics, not "
        f"moods. Current state: {fragments} memory "
        f"fragment(s), {canons} canon(s), {open_goals} open "
        f"research goal(s), ledger at entry {seq}. Ask me "
        "something and I'll put it to work.")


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
        "grounded": intent == "identity",
        "claims": [],
    }
