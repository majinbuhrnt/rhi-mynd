import threading
import unittest

from rhi_mynd.memory import SymbolicMemory, content_hash


class TestMemory(unittest.TestCase):
    def test_add_and_tallies(self):
        mem = SymbolicMemory()
        mem.add("the pattern holds")
        mem.add("the pattern breaks")
        counts = mem.pattern_counts()
        self.assertEqual(counts["the"], 2)
        self.assertEqual(counts["pattern"], 2)
        self.assertEqual(counts["holds"], 1)
        self.assertEqual(counts["breaks"], 1)
        self.assertEqual(len(mem), 2)

    def test_same_content_increments_count_not_duplicate(self):
        mem = SymbolicMemory()
        mem.add("rare fragment one")
        frag = mem.add("rare fragment one")
        self.assertEqual(len(mem), 1)
        self.assertEqual(frag.count, 2)
        self.assertEqual(mem.pattern_counts()["rare"], 2)

    def test_normalization_unifies_case_and_spacing(self):
        mem = SymbolicMemory()
        mem.add("Hello   World")
        mem.add("hello world")
        self.assertEqual(len(mem), 1)
        self.assertEqual(mem.get(content_hash("HELLO WORLD")).count, 2)

    def test_json_roundtrip(self):
        mem = SymbolicMemory()
        mem.add("alpha beta gamma")
        mem.add("alpha delta")
        mem.add("alpha beta gamma")
        restored = SymbolicMemory.from_json(mem.to_json())
        self.assertEqual(restored.pattern_counts(), mem.pattern_counts())
        self.assertEqual(len(restored), 2)
        frag = restored.get(content_hash("alpha beta gamma"))
        self.assertEqual(frag.count, 2)

    def test_prune_rebuilds_tallies(self):
        mem = SymbolicMemory()
        keep = mem.add("keep these tokens")
        mem.add("drop those tokens")
        dropped = mem.prune({keep.hash})
        self.assertEqual(len(dropped), 1)
        counts = mem.pattern_counts()
        self.assertNotIn("drop", counts)
        self.assertEqual(counts["tokens"], 1)
        self.assertEqual(counts["keep"], 1)

    def test_concurrent_adds(self):
        mem = SymbolicMemory()

        def worker(n):
            for i in range(50):
                mem.add(f"thread {n} fragment {i}")

        threads = [threading.Thread(target=worker, args=(n,)) for n in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(mem), 200)
        self.assertEqual(mem.pattern_counts()["fragment"], 200)


if __name__ == "__main__":
    unittest.main()
