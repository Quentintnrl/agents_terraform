#!/usr/bin/env python3
"""Tests hors ligne de la logique des paliers et de la requête de session."""

import os
import sys
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from credit_guard import compute_state  # noqa: E402
from run_spec import build_request  # noqa: E402

NOW = datetime(2026, 12, 10, tzinfo=timezone.utc)
START = "2026-12-01T00:00:00Z"


def state(spent_usd, expires=None, total=500):
    return compute_state(total, START, expires, spent_cents=spent_usd * 100, now=NOW)


class Tiers(unittest.TestCase):
    def test_paliers(self):
        self.assertEqual(state(0)["tier"], "normal")
        self.assertEqual(state(260)["tier"], "econome")   # 235/500 restant après marge
        self.assertEqual(state(410)["tier"], "survie")
        self.assertEqual(state(480)["tier"], "arret")
        self.assertEqual(state(9999)["remaining_usd"], 0)

    def test_nightly(self):
        self.assertTrue(state(0)["nightly_enabled"])
        self.assertFalse(state(410)["nightly_enabled"])

    def test_expiration_plafonne_le_budget(self):
        # 495 $ restants sur 1 jour : pas de plafond ; sur 99 jours : 5 $/jour -> 1,25 $
        loose = state(0, "2026-12-11T00:00:00Z")
        tight = state(0, "2027-03-19T00:00:00Z")
        self.assertEqual(loose["session_budget_cents"], 500)
        self.assertLess(tight["session_budget_cents"], 200)
        self.assertGreaterEqual(tight["session_budget_cents"], 50)

    def test_expire(self):
        self.assertEqual(state(0, "2026-12-09T00:00:00Z")["tier"], "arret")


class Request(unittest.TestCase):
    def test_body(self):
        lab = {"agent_id": "agent_x", "environment_id": "env_x", "vault_id": "vlt_x"}
        body = build_request(lab, state(260), "https://github.com/o/r", "specs/001.md",
                             "main", "tok", 3)
        self.assertEqual(body["agent"]["type"], "agent_with_overrides")
        self.assertEqual(body["agent"]["model"], "claude-sonnet-5-5")
        self.assertEqual(body["budget"]["max_list_cost"]["amount"], "300")
        ev = body["initial_events"][0]
        self.assertEqual(ev["type"], "user.define_outcome")
        self.assertIn("Critères d'acceptation", ev["rubric"]["content"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
