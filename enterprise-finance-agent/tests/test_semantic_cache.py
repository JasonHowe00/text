from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from eastfin.demo import restore_cases_from_payload, run_demo
from eastfin.runtime.cache import (
    SemanticCache,
    SemanticCacheService,
    SemanticKey,
)


def _high_risk_case(cases):
    return next((case for case in cases if case.high_risk), None)


class SemanticCacheTests(unittest.TestCase):
    def test_first_miss_second_hit_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "demo-data"
            payload = run_demo(
                seed=20261221,
                data_dir=data_dir,
                keep_data=True,
            )
            cases = restore_cases_from_payload(payload)
            case = _high_risk_case(cases)
            self.assertIsNotNone(case)
            key = SemanticKey(
                metric=case.metric,
                entity=case.entity,
                period=case.period,
                segment=case.segment,
                seed=20261221,
                strategy="plan_and_solve_react_reflection",
            ).to_key()
            cached = {
                "case_id": case.case_id,
                "key": key,
                "root_cause": case.primary_root_cause,
                "confidence": case.confidence_score,
            }
            expected_hash = SemanticCache.content_hash(cached)
            db_path = Path(tmp) / "semantic_cache.sqlite"
            cache = SemanticCache(db_path)
            service = SemanticCacheService(cache)
            try:
                first, first_info = service.get_or_compute(
                    key,
                    expected_hash,
                    payload["run"]["run_id"],
                    lambda: cached,
                )
                second, second_info = service.get_or_compute(
                    key,
                    expected_hash,
                    payload["run"]["run_id"],
                    lambda: cached,
                )
                stats = cache.stats()
            finally:
                cache.close()
            self.assertTrue(first_info["new"])
            self.assertFalse(first_info["hit"])
            self.assertTrue(second_info["hit"])
            self.assertEqual(first, second)
            self.assertEqual(stats["entries"], 1)
            self.assertEqual(stats["hits"], 1)
            self.assertEqual(stats["invalidated"], 0)
            self.assertTrue(db_path.exists())
            self.assertGreater(db_path.stat().st_size, 0)

    def test_semantic_key_is_deterministic_and_normalizes(self):
        first = SemanticKey(
            metric="Revenue",
            entity="POWERCO_NORTH",
            period="2026-12-01",
            segment="Power",
            seed=20261221,
            strategy="Plan_and_Solve",
        ).to_key()
        second = SemanticKey(
            metric="revenue",
            entity="powerco_north",
            period="2026-12-01",
            segment="power",
            seed=20261221,
            strategy="plan_and_solve",
        ).to_key()
        self.assertEqual(first, second)

    def test_expected_hash_change_replaces_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "demo-data"
            payload = run_demo(
                seed=20261221,
                data_dir=data_dir,
                keep_data=True,
            )
            cases = restore_cases_from_payload(payload)
            case = _high_risk_case(cases)
            self.assertIsNotNone(case)
            key = SemanticKey(
                metric=case.metric,
                entity=case.entity,
                period=case.period,
                segment=case.segment,
                seed=20261221,
                strategy="plan_and_solve_react_reflection",
            ).to_key()
            first = {
                "case_id": case.case_id,
                "key": key,
                "generation": 1,
            }
            second = {
                "case_id": case.case_id,
                "key": key,
                "generation": 2,
            }
            first_hash = SemanticCache.content_hash(first)
            second_hash = SemanticCache.content_hash(second)
            db_path = Path(tmp) / "semantic_cache.sqlite"
            cache = SemanticCache(db_path)
            service = SemanticCacheService(cache)
            try:
                service.get_or_compute(
                    key,
                    first_hash,
                    payload["run"]["run_id"],
                    lambda: first,
                )
                result, info = service.get_or_compute(
                    key,
                    second_hash,
                    payload["run"]["run_id"],
                    lambda: second,
                )
                stats = cache.stats()
                row = cache._conn.execute(
                    "SELECT status, content_hash FROM semantic_cache "
                    "WHERE semantic_key = ?",
                    (key,),
                ).fetchone()
            finally:
                cache.close()
            self.assertTrue(info["new"])
            self.assertEqual(result, second)
            self.assertEqual(stats["entries"], 1)
            self.assertEqual(stats["hits"], 0)
            self.assertEqual(stats["invalidated"], 0)
            self.assertEqual(row["status"], "replaced")
            self.assertEqual(row["content_hash"], second_hash)


if __name__ == "__main__":
    unittest.main()
