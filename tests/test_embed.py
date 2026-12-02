import unittest

from rhi_mynd import embed as E


class TestEmbed(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(E.embed("quartz lantern"), E.embed("quartz lantern"))

    def test_self_similarity(self):
        self.assertAlmostEqual(E.similarity("quartz lantern flickers", "quartz lantern flickers"), 1.0, places=6)

    def test_similar_beats_dissimilar(self):
        near = E.similarity("quartz lantern flickers beside harbor", "quartz lantern glows beside harbor")
        far = E.similarity("quartz lantern flickers beside harbor", "velvet compass points toward orchards")
        self.assertGreater(near, far)

    def test_nearest_ranks(self):
        ranked = E.nearest("iron key unlocks door", ["iron key opens door", "paper crane drifts"], k=2)
        self.assertEqual(ranked[0][0], "iron key opens door")

    def test_farthest_pair(self):
        pair = E.farthest_pair(["alpha bravo", "alpha bravo charlie", "zulu yankee xray"])
        self.assertIn("zulu yankee xray", pair)


if __name__ == "__main__":
    unittest.main()
