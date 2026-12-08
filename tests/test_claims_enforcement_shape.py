"""Claims-versus-enforcement suite: shape gate + routing
(v1.5.4, Claude Packet 1).

The organizing fix from the 2026-12-04 external review:
guarantees were stated at label level and checked by token
presence, not mechanism. Each test here is adversarial —
a claim the old presence check accepted and the mechanism
must reject (wrong-role claims, fake corroboration,
starved guarantee), or a correct answer the old check
rejected and the mechanism must accept (number words,
unit "m", BC years, one-token teams).

Fully offline: pure shape/routing functions plus an
injected-fetcher catalog organ.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from rhi_mynd.catalog import (
    CatalogOrgan,
    _news_unlock,
    _withhold_guarantee,
    load_seed_entries,
    route,
    route_score,
    search_query,
)
from rhi_mynd.lattice import WorldPolicy
from rhi_mynd.research import ResearchOrgan
from rhi_mynd.shape import claim_answers_shape, classify
from rhi_mynd.store import Store
from rhi_mynd.world import WorldInterface

ALL_HOSTS = sorted({e.host for e in load_seed_entries() if e.host})
ENTRIES = {e.id: e for e in load_seed_entries()}


def gate(question, claim, **kw):
    return claim_answers_shape(classify(question), claim, **kw)


class WrongRoleCorpusTest(unittest.TestCase):
    """Adjacent-wrong claims: sourced, on-topic, and not
    answers. The gate must reject every one."""

    def assertRejects(self, question, claim, **kw):
        self.assertFalse(gate(question, claim, **kw),
                         f"{question!r} + {claim!r}")

    def assertAccepts(self, question, claim, **kw):
        self.assertTrue(gate(question, claim, **kw),
                        f"{question!r} + {claim!r}")

    # -- person: role verb / office binding, not presence --

    def test_person_wrong_role(self):
        cases = [
            ("who painted the Mona Lisa",
             "The Mona Lisa is housed in the Louvre Museum"),
            # v1.5.4 live-gate find: "the People's Republic"
            # is not a person named People; an office
            # description with no incumbent named must not
            # pass a current-office-holder question.
            ("who is the current president",
             "The president of the People's Republic of "
             "China is the state representative of the "
             "People's Republic of China. On its own, it "
             "is a ceremonial office and nominal head of "
             "state."),
            # v1.5.4 live-gate find: "Cold War, the
            # president was often called..." bound "Cold
            # War" as a person through the appositive
            # office pattern. Events are not persons.
            ("who is the current president",
             "During the Cold War, the president was "
             "often called \"the leader of the free "
             "world\"."),
            # v1.5.4 live-gate find: "Constitution of
            # Mexico, the president heads..." bound
            # "Mexico" as a person (single-token
            # appositive), and "is the commander in chief"
            # counted as currency. Places are not persons;
            # office descriptions name no incumbent.
            ("who is the current president",
             "Under the Constitution of Mexico, the "
             "president heads the executive branch of "
             "the federal government and is the "
             "commander in chief of the Mexican Armed "
             "Forces."),
            # Demonym bylines and place possessives are
            # not persons either (same live gate).
            ("who is the current president",
             "The president is elected for a four-year "
             "term in a national election by universal "
             "adult suffrage by Iranians of at least 18 "
             "years of age."),
            ("who is the current president",
             "On its own, it is a ceremonial office and "
             "has no real power in China's political "
             "system, though since 1993, the post has "
             "been concurrently held by the general "
             "secretary of the Chinese Communist Party."),
            ("who wrote the Declaration of Independence",
             "The Continental Congress adopted the "
             "Declaration of Independence"),
            ("who invented the telephone",
             "The telephone exchange in New Haven opened "
             "in 1878 with 21 subscribers."),
            ("who composed the Moonlight Sonata",
             "The Moonlight Sonata is a piano sonata in "
             "C-sharp minor, published in 1802."),
            ("who founded Microsoft",
             "Microsoft is headquartered in Redmond, "
             "Washington, and employs 221,000 people."),
            ("who is the current president of the United States",
             "The president of the United States is the "
             "head of state and head of government."),
            ("who is the current president of the United States",
             "The president met with German Chancellor "
             "Olaf Scholz in Berlin."),
        ]
        for question, claim in cases:
            self.assertRejects(question, claim)

    def test_person_correct_role(self):
        cases = [
            ("who painted the Mona Lisa",
             "The Mona Lisa was painted by Leonardo da Vinci."),
            ("who wrote the Declaration of Independence",
             "Thomas Jefferson wrote the Declaration of "
             "Independence."),
            ("who invented the telephone",
             "Alexander Graham Bell invented the telephone."),
            ("who wrote Pride and Prejudice?",
             "Pride and Prejudice is an 1813 novel by Jane Austen."),
            ("who wrote Pride and Prejudice?",
             "Jane Austen was an English novelist known for "
             "Pride and Prejudice."),
            ("who owns Fox News",
             "Fox News is owned by Fox Corporation."),
            ("who is the current president of the United States",
             "Donald Trump is the 47th and current president "
             "of the United States."),
        ]
        for question, claim in cases:
            self.assertAccepts(question, claim)

    # -- quantity: attribute-bound values --

    def test_quantity_wrong_role(self):
        cases = [
            ("how many moons does Mars have",
             "Mars has a diameter of 6,779 km"),
            ("how many moons does Mars have",
             "Mars is the fourth planet from the Sun."),
            ("how tall is Mount Everest",
             "Mount Everest was first climbed in 1953."),
            ("what is the population of Brazil?",
             "Brazil covers 8,515,767 square kilometers."),
            ("how many people live in Tokyo",
             "Tokyo was founded in 1457 as a fishing village."),
            ("how much does the ticket cost",
             "The ticket office opened in 1998."),
        ]
        for question, claim in cases:
            self.assertRejects(question, claim)

    def test_quantity_correct_answers(self):
        cases = [
            ("how many moons does Mars have", "Mars has two moons"),
            ("how many moons does Mars have", "Mars has 2 moons"),
            ("how many moons does Mars have",
             "Phobos and Deimos are the two moons of Mars."),
            ("how tall is Mount Everest", "Everest is 8,849 m"),
            ("how tall is Mount Everest",
             "Everest rises 8,849 metres above sea level."),
            ("how many people live in Tokyo",
             "Tokyo has 14 million people."),
            ("what is the population of Brazil?",
             "Brazil population 216422446 (2024)"),
        ]
        for question, claim in cases:
            self.assertAccepts(question, claim)

    # -- date: event-bound years, BC years --

    def test_date_wrong_role(self):
        cases = [
            ("when was Jane Austen born",
             "Jane Austen published Pride and Prejudice "
             "in 1813."),
            ("when did World War II end",
             "World War II began in 1939."),
            ("when did the Roman Republic fall",
             "The Roman Republic was founded in 509 BC."),
            ("when was Pride and Prejudice published",
             "Jane Austen was born in 1775 and wrote Pride "
             "and Prejudice."),
            ("when was the Eiffel Tower built",
             "The Eiffel Tower was repainted in 2020."),
        ]
        for question, claim in cases:
            self.assertRejects(question, claim)

    def test_date_correct_answers(self):
        cases = [
            ("when did the Roman Republic fall",
             "The Roman Republic fell in 27 BC"),
            ("when was Jane Austen born",
             "Jane Austen was born in 1775."),
            ("when did World War II end",
             "World War II lasted from 1939 to 1945."),
            ("when was Rome founded",
             "Rome was founded in 753 BC."),
            ("when did World War II end",
             "World War II ended in 1945."),
        ]
        for question, claim in cases:
            self.assertAccepts(question, claim)

    # -- place: capital/location role binding --

    def test_definition_topical_mention_rejected(self):
        # v1.5.4 live-gate find: mentioning a national bird
        # is not defining "national bird". A topical claim
        # about one country's bird must not answer the
        # category question; the structured description
        # and the definitional sentence do.
        info = classify("what is the national bird")
        topical = ("Frigatebird: frigate bird appears on "
                   "the national Flag of Kiribati. The "
                   "design is based on its former colonial "
                   "Gilbert and Ellice Islands coat of arms.")
        self.assertFalse(claim_answers_shape(
            info, topical, subject="Frigatebird",
            predicate="summary", value=topical))
        generic = ("national bird: bird that is a symbol "
                   "of a nation/organisation")
        self.assertTrue(claim_answers_shape(
            info, generic, subject="national bird",
            predicate="description",
            value="bird that is a symbol of a "
                  "nation/organisation"))
        # Same-name works and superset subjects describe
        # other entities, not the category.
        for subject, value in (
                ("National Bird-Feeding Month",
                 "United States heritage month"),
                ("National Bird",
                 "2016 film by Sonia Kennebeck")):
            self.assertFalse(claim_answers_shape(
                info, f"{subject}: {value}", subject=subject,
                predicate="description", value=value),
                subject)
        entropy = classify("what is entropy")
        self.assertTrue(claim_answers_shape(
            entropy,
            "Entropy: Entropy is a scientific concept "
            "associated with disorder and uncertainty.",
            subject="Entropy", predicate="summary",
            value="Entropy is a scientific concept "
                  "associated with disorder."))

    def test_place_wrong_role(self):
        cases = [
            ("what is the capital of France?",
             "France borders Belgium and Germany."),
            ("what is the capital of Japan",
             "Tokyo is the largest city in Japan."),
            ("what is the capital of Australia",
             "Sydney is Australia's largest city."),
            ("where is the Eiffel Tower",
             "The Eiffel Tower was designed by Gustave Eiffel."),
            ("where is the Mona Lisa",
             "The Mona Lisa was painted by Leonardo da Vinci."),
        ]
        for question, claim in cases:
            self.assertRejects(question, claim)

    def test_place_correct_answers(self):
        cases = [
            ("what is the capital of France?",
             "Paris is the capital and largest city of France."),
            ("what is the capital of Japan",
             "The capital of Japan is Tokyo."),
            ("where is the Eiffel Tower",
             "The Eiffel Tower is located in Paris."),
            ("what is the capital of France?",
             "France: capital Paris, region Europe & Central Asia"),
        ]
        for question, claim in cases:
            self.assertAccepts(question, claim)

    # -- correct-answer repairs (Packet 1.9) --

    def test_one_token_team(self):
        self.assertAccepts("who won the 2022 World Cup",
                           "Argentina won the 2022 World Cup")
        self.assertAccepts("who won the 2022 World Cup",
                           "The 2022 World Cup was won by Argentina.")


class NewsGatingTest(unittest.TestCase):
    """News split (Packet 1.6/1.7): five false negatives
    route to news; two false positives never revoke the
    guarantee."""

    FALSE_NEGATIVES = [
        "what's going on in Ukraine right now",
        "did the Fed cut rates",
        "is the port strike over",
        "any updates on the hurricane",
        "what happened last night in the Senate",
    ]
    FALSE_POSITIVES = [
        "where does the word headline come from",
        "what's today's date",
    ]

    def test_false_negatives_unlock_news(self):
        for question in self.FALSE_NEGATIVES:
            info = classify(question)
            self.assertTrue(_news_unlock(question, info), question)
            news = ENTRIES["bbc_news"]
            row = route_score(news, question, 1.0, shape_info=info)
            self.assertTrue(row["eligible"], question)

    def test_false_positives_keep_guarantee(self):
        for question in self.FALSE_POSITIVES:
            info = classify(question)
            self.assertFalse(_news_unlock(question, info), question)
            self.assertFalse(_withhold_guarantee(question, info),
                             question)

    def test_etymology_keeps_guaranteed_slot(self):
        question = "where does the word headline come from"
        rows = route(question, list(ENTRIES.values()), {}, 5)
        guaranteed = [r for r in rows if r.get("guaranteed")]
        self.assertTrue(guaranteed)
        self.assertEqual(rows[0]["catalog_id"],
                         guaranteed[0]["catalog_id"])


class RoutingTest(unittest.TestCase):
    def test_domain_single_token_no_fire(self):
        arxiv = ENTRIES["arxiv"]  # domain "computer science"
        row = route_score(arxiv, "what is computer memory", 1.0)
        self.assertEqual(row["domain_hits"], [])
        self.assertEqual(row["score"], 0.0)
        row = route_score(arxiv, "computer science paper", 1.0)
        self.assertIn("computer science", row["domain_hits"])

    def test_guarantee_first_and_allowlist(self):
        entries = list(ENTRIES.values())
        for question in ("what is entropy",
                         "how tall is Mount Everest",
                         "who wrote Pride and Prejudice",
                         "what is the oldest tree in the world"):
            rows = route(question, entries, {}, 5)
            self.assertTrue(rows, question)
            self.assertTrue(rows[0].get("guaranteed"), question)
            self.assertEqual(rows[0]["catalog_id"],
                             "wikipedia_search", question)

    def test_search_query_preserves_entities(self):
        self.assertIn("Today show",
                      search_query("who hosts the Today show"))
        self.assertIn("The Who",
                      search_query("when did The Who form"))
        self.assertIn("Capital One",
                      search_query("Capital One stock price"))
        self.assertIn("Fox News",
                      search_query("who owns Fox News"))
        self.assertEqual(
            search_query("what is the oldest tree in the world"),
            "oldest tree")


class CorroborationSourceChainTest(unittest.TestCase):
    """Source-chain rule (Packet 1.4): an encyclopedia
    claim and the source it cites are one chain, not two
    independent sources. Encyclopedia domains never count
    toward independent-domain corroboration."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.store = Store(self.home)
        self.mind = self.store.open()
        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True, http_allowlist=[])
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        self.research = ResearchOrgan(self.mind, world, config={})

    def tearDown(self):
        self.store.release_lock()
        self._tmp.cleanup()

    def _ingest(self, text, url, catalog_tier):
        return self.research.ingest_claim_text(
            text, url, 0, extra_provenance={
                "catalog_tier": catalog_tier,
                "catalog_subject": "France",
                "catalog_predicate": "capital",
                "catalog_value": "Paris",
            })

    def _promoted(self, outcomes):
        return {o["hash"] for o in outcomes if o.get("promoted")}

    def test_reference_only_does_not_promote(self):
        wiki = self._ingest(
            "Paris is the capital of France city",
            "https://en.wikipedia.org/wiki/France", "reference")
        wikidata = self._ingest(
            "The capital of France is Paris",
            "https://www.wikidata.org/wiki/Q142", "reference")
        outcomes = self.research.evaluate_claims()
        promoted = self._promoted(outcomes)
        self.assertNotIn(wiki[0]["hash"], promoted)
        self.assertNotIn(wikidata[0]["hash"], promoted)

    def test_encyclopedia_plus_cited_source_is_one_chain(self):
        wiki = self._ingest(
            "Paris is the capital of France city",
            "https://en.wikipedia.org/wiki/France", "reference")
        primary = self._ingest(
            "France capital city Paris official record",
            "https://api.worldbank.org/country/FRA",
            "primary_data")
        outcomes = self.research.evaluate_claims()
        promoted = self._promoted(outcomes)
        # One chain: neither side promotes on the pair.
        self.assertNotIn(wiki[0]["hash"], promoted)
        self.assertNotIn(primary[0]["hash"], promoted)

    def test_independent_sources_promote(self):
        wiki = self._ingest(
            "Paris is the capital of France city",
            "https://en.wikipedia.org/wiki/France", "reference")
        primary = self._ingest(
            "France capital city Paris official record",
            "https://api.worldbank.org/country/FRA",
            "primary_data")
        scholarly = self._ingest(
            "Paris capital France government seat",
            "https://api.crossref.org/works/france",
            "scholarly")
        outcomes = self.research.evaluate_claims()
        promoted = self._promoted(outcomes)
        # Two independent non-encyclopedia domains agree:
        # every claim in the set now has genuine
        # corroboration.
        self.assertIn(wiki[0]["hash"], promoted)
        self.assertIn(primary[0]["hash"], promoted)
        self.assertIn(scholarly[0]["hash"], promoted)


class BudgetAndGuaranteeOrganTest(unittest.TestCase):
    """No daily budget denial across a heavy session; the
    guaranteed slot is exempt from the per-ask cap."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.store = Store(self.home)
        self.mind = self.store.open()
        self.clock = [1000.0]

    def tearDown(self):
        self.store.release_lock()
        self._tmp.cleanup()

    def make_organ(self):
        france = json.dumps({"data": {"objects": [{
            "names": {"common": "France"},
            "capitals": [{"name": "Paris"}],
            "population": 68000000, "region": "Europe"}]}})

        def fetch(url, triggered_by):
            if "api.restcountries.com" in url:
                return True, france, "fixture"
            return False, None, "no fixture for host"

        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True, http_allowlist=list(ALL_HOSTS))
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        # Old day limit at zero: under v1.5.3 every fetch
        # after the first day-count would deny budget_day.
        research = ResearchOrgan(
            self.mind, world, config={"max_fetches_per_day": 0})
        organ = CatalogOrgan(
            self.mind, world, research, self.home,
            config={"enabled": True, "top_k": 5,
                    "max_fetches_per_ask": 20},
            fetcher=fetch, now_fn=lambda: self.clock[0])
        os.environ.setdefault("RESTCOUNTRIES_API_KEY", "test-key")
        organ.set_enabled("rest_countries", True)
        return organ

    def test_heavy_session_no_budget_day_denials(self):
        organ = self.make_organ()
        for _ in range(8):
            self.clock[0] += 3600.0  # clear rate limits
            result = organ.ask_catalog(
                "what is the capital of France?")
            self.assertFalse(result["abstained"])
        fetches = [e for e in self.mind.ledger.entries()
                   if e["event"] == "catalog_fetch"]
        self.assertGreater(len(fetches), 20)
        day_denials = [e for e in self.mind.ledger.entries()
                       if e["event"] == "catalog_fetch_denied"
                       and e["data"].get("reason") == "budget_day"]
        self.assertEqual(day_denials, [])

    def test_guaranteed_exempt_from_ask_cap(self):
        organ = self.make_organ()
        guaranteed = organ.catalog.entries["wikipedia_search"]
        other = organ.catalog.entries["rest_countries"]
        ask_state = {"fetches": 99, "entries_fetched": set(),
                     "guaranteed_id": "wikipedia_search"}
        self.assertIsNone(organ._admit_fetch(
            guaranteed, "https://api.wikimedia.org/x", None,
            ask_state))
        self.assertEqual(organ._admit_fetch(
            other, "https://api.restcountries.com/x", None,
            ask_state), "budget_ask")


class GoalBackoffTest(unittest.TestCase):
    """Background goal retries pace with exponential
    backoff per goal (ledgered) and never block eligible
    goals."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.store = Store(self.home)
        self.mind = self.store.open()
        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True, http_allowlist=[])
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        self.research = ResearchOrgan(self.mind, world, config={})

    def tearDown(self):
        self.store.release_lock()
        self._tmp.cleanup()

    def test_backoff_delays_grow_and_skip(self):
        goal = self.research._create_goal("unanswerable topic",
                                          "owner", None)
        summary = {"goals_deferred": []}
        self.research._defer_goal(goal["id"], summary, "test")
        self.research._defer_goal(goal["id"], summary, "test")
        events = [e for e in self.mind.ledger.entries()
                  if e["event"] == "research_goal_deferred"]
        self.assertEqual([e["data"]["delay_pulses"] for e in events],
                         [1, 2])
        # Deferred goal is skipped; a fresh goal is eligible.
        other = self.research._create_goal("fresh topic",
                                           "owner", None)
        open_goals = [g for g in self.research.goals()
                      if g["status"] == "open"]
        eligible = self.research._eligible_goals(
            open_goals, {"goals_deferred": []})
        eligible_ids = {g["id"] for g in eligible}
        self.assertIn(other["id"], eligible_ids)
        self.assertNotIn(goal["id"], eligible_ids)


if __name__ == "__main__":
    unittest.main()
