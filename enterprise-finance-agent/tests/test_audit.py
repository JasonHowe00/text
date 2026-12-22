from __future__ import annotations

import unittest
from dataclasses import replace

from eastfin.audit.audit_trail import AuditTrail


class AuditTrailTests(unittest.TestCase):
    def test_integrity_passes(self):
        trail = AuditTrail()
        trail.record("case-1", "case_completed", "raw1", "canon1", {"rules": "1.0"})
        trail.record("case-2", "case_completed", "raw2", "canon2", {"rules": "1.0"})
        self.assertTrue(trail.verify_integrity())

    def test_tampering_fails_integrity(self):
        trail = AuditTrail()
        trail.record("case-1", "case_completed", "raw1", "canon1", {"rules": "1.0"})
        entry = replace(trail.entries[0], raw_snapshot_hash="tampered")
        trail.entries[0] = entry
        self.assertFalse(trail.verify_integrity())


if __name__ == "__main__":
    unittest.main()
