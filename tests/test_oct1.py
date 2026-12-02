import unittest

from rhi_mynd.oct1 import compute


class TestOct1(unittest.TestCase):
    def test_known_counts(self):
        state = compute({"a": 3, "b": 1})
        self.assertEqual(state.C, 10.0)
        self.assertEqual(state.M, 2)
        self.assertAlmostEqual(state.drag, 0.2)
        self.assertFalse(state.collapsed)

    def test_collapse_boundary(self):
        # C = 9+4+1+1 = 15 -> not collapsed (collapse is C > T, strict)
        state = compute({"a": 3, "b": 2, "c": 1, "d": 1})
        self.assertEqual(state.C, 15.0)
        self.assertFalse(state.collapsed)
        # C = 16 -> collapsed
        state = compute({"a": 4})
        self.assertEqual(state.C, 16.0)
        self.assertTrue(state.collapsed)

    def test_all_unique_drag_is_one(self):
        counts = {f"t{i}": 1 for i in range(10)}
        state = compute(counts)
        self.assertEqual(state.C, 10.0)
        self.assertEqual(state.M, 10)
        self.assertEqual(state.drag, 1.0)
        self.assertFalse(state.collapsed)

    def test_empty(self):
        state = compute({})
        self.assertEqual(state.C, 0.0)
        self.assertEqual(state.M, 0)
        self.assertEqual(state.drag, 1.0)
        self.assertFalse(state.collapsed)

    def test_invariant_c_ge_m(self):
        # The sim-octet failure mode: C < M must be impossible here.
        for counts in [
            {"a": 1},
            {"a": 5, "b": 5, "c": 1},
            {f"t{i}": (i % 7) + 1 for i in range(50)},
        ]:
            state = compute(counts)
            self.assertGreaterEqual(state.C, state.M)


if __name__ == "__main__":
    unittest.main()
