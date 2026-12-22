import tempfile
import unittest
from pathlib import Path
from eastfin.runtime.cache import SemanticCache, SemanticCacheService, SemanticKey
class TestSemanticCache(unittest.TestCase):
    def test_key_stable_and_scope_sensitive(self):
        key1 = SemanticKey(metric="revenue", entity="POWERCO_NORTH", period="2026-12-01", segment="power").to_key()
        key2 = SemanticKey(metric="revenue", entity="POWERCO_NORTH", period="2026-12-01", segment="power").to_key()
        key3 = SemanticKey(metric="revenue", entity="POWERCO_NORTH", period="2026-12-01", segment="water").to_key()
        self.assertEqual(key1, key2)
        self.assertNotEqual(key1, key3)
    def test_cache_store_lookup_hit_and_invalidated_stats(self):
        cache = SemanticCache.in_memory()
        key = SemanticKey(metric="revenue", entity="POWERCO_NORTH", period="2026-12-01", segment="power").to_key()
        payload = {"case_id": "case-x", "status": "new"}
        expected_hash = SemanticCache.content_hash(payload)
        self.assertIsNone(cache.lookup(key, expected_hash=expected_hash))
        cache.store(key, expected_hash, "run-1", payload)
        self.assertEqual(cache.lookup(key, expected_hash=expected_hash), payload)
        self.assertIsNone(cache.lookup(key, expected_hash="not-the-hash"))
        stats = cache.stats()
        self.assertEqual(stats["entries"], 1)
        self.assertEqual(stats["hits"], 1)
        self.assertEqual(stats["invalidated"], 0)
        cache.invalidate(key)
        self.assertEqual(cache.stats()["invalidated"], 1)
        self.assertIsNone(cache.lookup(key, expected_hash=expected_hash))
        cache.close()
    def test_service_first_run_new_second_run_hit(self):
        cache = SemanticCache.in_memory()
        service = SemanticCacheService(cache)
        key = SemanticKey(metric="revenue", entity="POWERCO_NORTH", period="2026-12-01", segment="power").to_key()
        payload = {"case_id": "case-x", "status": "new"}
        expected_hash = SemanticCache.content_hash(payload)
        first, info1 = service.get_or_compute(key, expected_hash, "run-1", lambda: payload)
        second, info2 = service.get_or_compute(key, expected_hash, "run-2", lambda: payload)
        self.assertEqual(first, payload)
        self.assertEqual(second, payload)
        self.assertFalse(info1["hit"])
        self.assertTrue(info1["new"])
        self.assertTrue(info2["hit"])
        self.assertFalse(info2["new"])
        cache.close()
if __name__ == "__main__":
    unittest.main()
