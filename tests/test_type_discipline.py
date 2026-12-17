# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Type discipline (build plan 2026-12-15, step 1).

Derived vs source typing, loop-echo exclusion, citation validity,
supersession-never-deletion -- pinned against existing APIs
(api.ask / teach / correct_claim, memory.SymbolicMemory,
actr.is_internal_derived, compaction.consolidate_archived,
soul.ground_claims). Companion to test_provenance_loop_echo_v207.

The three gaps this suite originally pinned as expectedFailure
(voicing:* answering eligibility, provenance-less summaries, and
loop-first text blocking source promotion) are fixed and now
asserted as passing behavior below.
"""
import os
import tempfile
import unittest

from rhi_mynd import actr
from rhi_mynd.api import MyndSession
from rhi_mynd.compaction import consolidate_archived
from rhi_mynd.memory import SymbolicMemory, content_hash
from rhi_mynd.soul import ground_claims

GARDEN = [
    f"the garden club planted tomatoes and basil in rich "
    f"soil bed {i} with watering notes {i}"
    for i in range(20)]
HARBOR = [
    f"the harbor crew checked boats tides anchors and "
    f"sails at dock {i} before dawn {i}"
    for i in range(20)]


class TypeDisciplineTest(unittest.TestCase):
    def _session(self, td):
        session = MyndSession.open(os.path.join(td, "home"))
        for chunk in GARDEN + HARBOR:
            session.ingest(chunk, source="benchmark:synthetic")
        return session

    # -- derived vs source typing ------------------------------------

    def test_derived_kinds_and_bare_summary_are_not_source(self):
        mem = SymbolicMemory()
        loop = mem.add("garden tomatoes basil soil", kind="loop:mirror")
        voicing = mem.add("garden tomatoes basil paraphrase",
                          kind="voicing:paraphrase")
        source = mem.add("garden tomatoes basil watering", kind="text")
        summary = mem.add("garden summary of beds", kind="summary")
        self.assertTrue(actr.is_internal_derived(loop))
        self.assertTrue(actr.is_internal_derived(voicing))
        self.assertFalse(actr.is_internal_derived(source))
        # Summaries stay eligible only because they carry summary_of
        # provenance (actr.is_internal_derived docstring); the bare
        # kind alone is not the credential.
        self.assertTrue(actr.is_internal_derived(summary))
        summary.provenance = {"summary_of": [source.hash]}
        self.assertFalse(actr.is_internal_derived(summary))

    def test_first_encoding_type_wins_source_not_retyped_by_loop(self):
        mem = SymbolicMemory()
        source = mem.add("alpha bravo charlie delta echo", kind="text")
        again = mem.add("alpha bravo charlie delta echo",
                        kind="loop:mirror")
        self.assertIs(again, source)
        self.assertEqual(again.kind, "text")
        self.assertFalse(actr.is_internal_derived(again))

    def test_loop_first_text_promoted_by_later_source_ingest(self):
        # Plan 2.2: tag at encoding; a loop echo that happens to
        # match later source text must not permanently block that
        # source from becoming citable record. Promotion runs
        # derived -> source only: a derived re-occurrence never
        # retypes source, and derived kinds never promote each
        # other (no laundering path).
        mem = SymbolicMemory()
        mem.add("foxtrot golf hotel india juliet", kind="loop:mirror")
        promoted = mem.add("foxtrot golf hotel india juliet",
                           kind="text")
        self.assertEqual(promoted.kind, "text")
        self.assertFalse(actr.is_internal_derived(promoted))
        self.assertEqual(
            promoted.provenance["kind_promotion"],
            {"from_kind": "loop:mirror", "to_kind": "text"})
        # Voicing-first promotes the same way; loop-over-voicing
        # does not (both derived).
        voiced = mem.add("kilo lima mike november oscar papa",
                         kind="voicing:paraphrase")
        mem.add("kilo lima mike november oscar papa",
                kind="loop:mirror")
        self.assertEqual(voiced.kind, "voicing:paraphrase")
        self.assertTrue(actr.is_internal_derived(voiced))
        mem.add("kilo lima mike november oscar papa", kind="owner")
        self.assertEqual(voiced.kind, "owner")
        self.assertFalse(actr.is_internal_derived(voiced))

    def test_source_promotion_is_ledgered_and_answers(self):
        with tempfile.TemporaryDirectory() as td:
            session = self._session(td)
            try:
                echo = session.mind.memory.add(
                    "garden tomatoes basil soil watering club "
                    "planted rich", kind="loop:mirror")
                self.assertNotIn(
                    echo.hash,
                    [h["hash"] for h in session.ask(echo.text, k=10)])
                session.ingest(echo.text, source="host")
                frag = session.mind.memory.get(echo.hash)
                self.assertEqual(frag.kind, "host")
                promotions = [
                    e for e in session.mind.ledger.entries()
                    if e["event"] == "kind_promotion"]
                self.assertEqual(len(promotions), 1)
                self.assertEqual(promotions[0]["data"]["hash"],
                                 echo.hash)
                self.assertEqual(promotions[0]["data"]["from_kind"],
                                 "loop:mirror")
                self.assertEqual(promotions[0]["data"]["to_kind"],
                                 "host")
                hits = session.ask(echo.text, k=10)
                self.assertIn(echo.hash, [h["hash"] for h in hits])
            finally:
                session.close()

    def test_derived_claim_alone_cannot_authorize_answer(self):
        result = ground_claims(
            [{"text": "garden tomatoes basil soil watering"}])
        self.assertTrue(result["abstained"])
        self.assertEqual(result["dropped_unsourced"], 1)
        sourced = ground_claims([{
            "text": "garden tomatoes basil soil watering",
            "source": "benchmark:synthetic"}])
        self.assertFalse(sourced["abstained"])

    # -- loop-echo exclusion ------------------------------------------

    def test_loop_echoes_active_and_archived_never_answer(self):
        with tempfile.TemporaryDirectory() as td:
            session = self._session(td)
            try:
                active = session.mind.memory.add(
                    "garden tomatoes basil soil watering club "
                    "planted rich", kind="loop:mirror")
                archived = session.mind.memory.add(
                    "harbor boats tides anchors sails dock crew "
                    "checked", kind="loop:break")
                session.mind.memory.archive_fragment(archived.hash)
                known = {content_hash(c) for c in GARDEN + HARBOR}
                for echo in (active, archived):
                    hits = session.ask(echo.text, k=10)
                    self.assertTrue(hits)
                    self.assertNotIn(echo.hash,
                                     [h["hash"] for h in hits])
                    self.assertTrue(all(h["hash"] in known
                                        for h in hits))
                    self.assertTrue(all(
                        not h["kind"].startswith("loop:")
                        for h in hits))
                # Excluded from answering, not deleted from memory.
                self.assertIsNotNone(
                    session.mind.memory.get(active.hash))
                self.assertIsNotNone(
                    session.mind.memory.get(archived.hash))
            finally:
                session.close()

    def test_voicing_paraphrase_kind_excluded_from_answering(self):
        # Plan gate rule 7: loop-echo exclusion extends to the
        # voicing organ -- a paraphrase artifact is derived type
        # and must never surface as an answering hit, active or
        # archived (archive recall included).
        # voicing_gate.py types artifacts this way.
        with tempfile.TemporaryDirectory() as td:
            session = self._session(td)
            try:
                para = session.mind.memory.add(
                    "garden tomatoes basil soil watering summary "
                    "paraphrase", kind="voicing:paraphrase")
                hits = session.ask(para.text, k=10)
                self.assertNotIn(para.hash, [h["hash"] for h in hits])
                session.mind.memory.archive_fragment(para.hash)
                hits = session.ask(para.text, k=10)
                self.assertNotIn(para.hash, [h["hash"] for h in hits])
                # Excluded from answering, not deleted from memory.
                self.assertIsNotNone(
                    session.mind.memory.get(para.hash))
            finally:
                session.close()

    def test_bare_summary_without_provenance_not_eligible(self):
        # A summary is citable because summary_of names its
        # sources, not because of its kind label. A "summary"
        # fragment with no provenance pointers is derived text
        # with no authority and must not answer, active or
        # archived; attaching summary_of makes it eligible.
        with tempfile.TemporaryDirectory() as td:
            session = self._session(td)
            try:
                bare = session.mind.memory.add(
                    "garden tomatoes basil soil watering orphan "
                    "summary", kind="summary")
                self.assertFalse(
                    (bare.provenance or {}).get("summary_of"))
                hits = session.ask(bare.text, k=10)
                self.assertNotIn(bare.hash, [h["hash"] for h in hits])
                session.mind.memory.archive_fragment(bare.hash)
                hits = session.ask(bare.text, k=10)
                self.assertNotIn(bare.hash, [h["hash"] for h in hits])
                # With summary_of provenance the same fragment is
                # eligible again (archive recall, flagged archived).
                bare.provenance = {"summary_of": [
                    content_hash(GARDEN[0])]}
                hits = session.ask(bare.text, k=10)
                self.assertIn(bare.hash, [h["hash"] for h in hits])
            finally:
                session.close()

    def test_recall_fallback_scan_excludes_derived(self):
        # Residual gap: api.recall()'s token-overlap fallback (when
        # ask() finds nothing) scanned all fragments with no derived
        # guard, so a loop echo / voicing artifact / bare summary
        # could surface as recalled source record.
        with tempfile.TemporaryDirectory() as td:
            session = MyndSession.open(os.path.join(td, "home"))
            try:
                derived = [
                    session.mind.memory.add(
                        "quixotic zephyr jamboree lantern festival",
                        kind="loop:mirror"),
                    session.mind.memory.add(
                        "quixotic zephyr jamboree paraphrase wording",
                        kind="voicing:paraphrase"),
                    session.mind.memory.add(
                        "quixotic zephyr jamboree orphan summary",
                        kind="summary"),
                ]
                query = "quixotic zephyr jamboree"
                # Nothing eligible exists, so ask() is empty and the
                # fallback scan is the only path that could answer.
                self.assertEqual(session.ask(query, k=10), [])
                self.assertEqual(session.recall(query, k=10), [])
                # Positive control: the fallback still recalls real
                # source. ask() is stubbed empty to isolate the
                # fallback unit (ask's widened exact-match channel
                # would otherwise answer first).
                source = session.mind.memory.add(
                    "quixotic zephyr jamboree source record",
                    kind="text")
                session.ask = lambda q, k=5: []
                hits = session.recall(query, k=10)
                self.assertEqual([h["hash"] for h in hits],
                                 [source.hash])
                self.assertTrue(hits[0]["recall_scan"])
                for frag in derived:
                    self.assertNotIn(frag.hash,
                                     [h["hash"] for h in hits])
            finally:
                session.close()

    def test_settled_scan_excludes_derived_even_when_canon(self):
        # Residual gap: api._settled_scan_hits() merged settled
        # shape-answering fragments with no derived guard, so a
        # derived fragment carrying canon / corroborated
        # canon_eligible standing could enter ask_verified hits.
        # Canon standing does not launder derived type.
        with tempfile.TemporaryDirectory() as td:
            session = MyndSession.open(os.path.join(td, "home"))
            try:
                loop = session.mind.memory.add(
                    "quixotic zephyr jamboree lantern",
                    kind="loop:mirror")
                loop.canon = True
                voicing = session.mind.memory.add(
                    "quixotic zephyr jamboree paraphrase",
                    kind="voicing:paraphrase")
                voicing.tier = "canon_eligible"
                voicing.corroborated_by = [{
                    "hash": loop.hash, "url": "",
                    "domain": "synthetic",
                    "source_tier": "primary"}]
                bare = session.mind.memory.add(
                    "quixotic zephyr jamboree summary",
                    kind="summary")
                bare.canon = True
                source = session.mind.memory.add(
                    "quixotic zephyr jamboree source record",
                    kind="text")
                source.canon = True
                summary = session.mind.memory.add(
                    "quixotic zephyr jamboree provenanced summary",
                    kind="summary")
                summary.canon = True
                summary.provenance = {"summary_of": [source.hash]}
                merged = session._settled_scan_hits(
                    {"shape": "none"}, [])
                self.assertEqual(
                    {h["hash"] for h in merged},
                    {source.hash, summary.hash})
                self.assertTrue(all(h["settled_scan"]
                                    for h in merged))
            finally:
                session.close()

    # -- citation validity ---------------------------------------------

    def test_every_hit_citation_resolves_to_source_record(self):
        with tempfile.TemporaryDirectory() as td:
            session = self._session(td)
            try:
                hits = session.ask(
                    "garden tomatoes basil soil watering", k=10)
                self.assertTrue(hits)
                for hit in hits:
                    # Hash is the content address of the cited text.
                    self.assertEqual(hit["hash"],
                                     content_hash(hit["text"]))
                    # And resolves to a stored fragment of the
                    # same kind -- no dangling citations.
                    frag = session.mind.memory.get(hit["hash"])
                    self.assertIsNotNone(frag)
                    self.assertEqual(frag.kind, hit["kind"])
                    self.assertFalse(hit["kind"].startswith("loop:"))
                # The ledgered host_query names exactly the hits
                # returned: the citation set is re-derivable.
                host_queries = [
                    e for e in session.mind.ledger.entries()
                    if e["event"] == "host_query"]
                ledgered = [h["hash"] for h in
                            host_queries[-1]["data"]["hits"]]
                self.assertEqual(ledgered, [h["hash"] for h in hits])
            finally:
                session.close()

    def test_summary_carries_source_pointers_sources_retained(self):
        mem = SymbolicMemory()
        texts = [
            "garden tomatoes basil soil watering sunlight harvest "
            "season",
            "garden tomatoes basil soil watering sunlight harvest "
            "beds",
            "garden tomatoes basil soil watering sunlight harvest "
            "rows",
            "garden tomatoes basil soil watering sunlight harvest "
            "plots",
        ]
        for text in texts:
            frag = mem.add(text, kind="text")
            mem.archive_fragment(frag.hash)
        report = consolidate_archived(mem, confirm=True)
        self.assertEqual(report["summaries_created"], 1)
        summaries = [f for f in mem.fragments() if f.kind == "summary"]
        self.assertEqual(len(summaries), 1)
        summary_of = (summaries[0].provenance or {}).get("summary_of")
        self.assertEqual(set(summary_of),
                         {content_hash(t) for t in texts})
        # Derived layer points at sources; sources stay archived
        # and reachable -- summarization never replaces raw.
        for text in texts:
            source = mem.get(content_hash(text))
            self.assertIsNotNone(source)
            self.assertTrue(source.archived)

    # -- supersession, never deletion -----------------------------------

    def test_correction_supersedes_without_deleting(self):
        with tempfile.TemporaryDirectory() as td:
            session = self._session(td)
            try:
                old = session.teach(
                    "the harbor gate code is alpha seven",
                    handle="owner")
                result = session.correct_claim(
                    old["hash"],
                    "the harbor gate code is bravo nine",
                    handle="owner")
                old_frag = session.mind.memory.get(old["hash"])
                new_frag = session.mind.memory.get(result["new_hash"])
                self.assertIsNotNone(old_frag)
                self.assertIsNotNone(new_frag)
                self.assertTrue(old_frag.contested)
                flag = (old_frag.provenance or {}).get(
                    "correction_propagation")
                self.assertEqual(flag["relation"], "superseded")
                self.assertEqual(flag["correcting_hash"],
                                 result["new_hash"])
                events = [e["event"] for e in
                          session.mind.ledger.entries()]
                self.assertIn("claim_correction", events)
                # Re-ask surfaces the correction first; the
                # superseded original remains visible below it,
                # flagged contested -- surfaced, not erased.
                hits = session.ask("harbor gate code", k=5)
                self.assertEqual(hits[0]["hash"], result["new_hash"])
                old_hits = [h for h in hits
                            if h["hash"] == old["hash"]]
                self.assertTrue(old_hits)
                self.assertTrue(old_hits[0]["contested"])
            finally:
                session.close()

    def test_archive_is_not_deletion_and_loop_cannot_revive(self):
        mem = SymbolicMemory()
        frag = mem.add("kilo lima mike november oscar", kind="text")
        self.assertTrue(mem.archive_fragment(frag.hash))
        self.assertIsNotNone(mem.get(frag.hash))
        self.assertIn(frag, mem.fragments(include_archived=True))
        self.assertNotIn(frag, mem.fragments())
        # Mynd talking to itself must not resurrect pruned memory.
        mem.add("kilo lima mike november oscar", kind="loop:mirror")
        self.assertTrue(mem.get(frag.hash).archived)
        # Live source re-occurrence revives; history stays ledgered
        # upstream, the fragment itself was never deleted.
        mem.add("kilo lima mike november oscar", kind="text")
        self.assertFalse(mem.get(frag.hash).archived)


if __name__ == "__main__":
    unittest.main()
