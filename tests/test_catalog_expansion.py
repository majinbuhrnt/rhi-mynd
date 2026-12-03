"""Catalog expansion v1.5.0 tests: the 15 new seed cards
validate, route on their topics, and the one live-probe
failure (Art Institute of Chicago, Cloudflare 403 from the
build sandbox on 2026-12-03) ships disabled with the reason
on the card."""

from __future__ import annotations

import json
import unittest

from rhi_mynd.catalog import load_seed_entries, route, validate_entry

NEW_IDS = {
    "data_gov_uk", "open_canada_ckan", "nasa_image_library",
    "bls_unemployment", "uk_national_archives", "obis_occurrences",
    "paleobiodb_taxa", "chembl_molecule", "uniprot_protein",
    "openfda_drug_label", "clinicaltrials_studies", "ensembl_gene",
    "ons_datasets", "open_meteo_air_quality", "artic_artworks",
}


class CatalogExpansionTests(unittest.TestCase):
    def test_seed_validates_and_contains_new_cards(self):
        with open("rhi_mynd/catalog_seed.json", encoding="utf-8") as fh:
            raw = json.load(fh)["entries"]
        self.assertEqual(len(raw), 82)
        for entry in raw:
            self.assertEqual(validate_entry(entry), [], entry["id"])
        ids = {e["id"] for e in raw}
        self.assertTrue(NEW_IDS <= ids)

    def test_probe_failure_ships_disabled_with_reason(self):
        entries = {e.id: e for e in load_seed_entries()}
        artic = entries["artic_artworks"]
        self.assertFalse(artic.enabled)
        self.assertIn("403", artic.terms_note)
        for card_id in NEW_IDS - {"artic_artworks"}:
            self.assertTrue(entries[card_id].enabled, card_id)

    def test_new_cards_route_on_topic(self):
        entries = load_seed_entries()
        weights = {e.id: 1.0 for e in entries}
        cases = {
            "what is the unemployment rate": "bls_unemployment",
            "air quality index in Dayton Ohio":
                "open_meteo_air_quality",
            "gene BRCA2 chromosome": "ensembl_gene",
            "protein BRCA1 uniprot": "uniprot_protein",
            "clinical trial diabetes": "clinicaltrials_studies",
            "fossil Tyrannosaurus dinosaur": "paleobiodb_taxa",
            "uk statistics population ons dataset": "ons_datasets",
            "canada open data climate dataset": "open_canada_ckan",
        }
        for question, card_id in cases.items():
            routed = [r["catalog_id"]
                      for r in route(question, entries, weights, 5)]
            self.assertIn(card_id, routed, question)


if __name__ == "__main__":
    unittest.main()
