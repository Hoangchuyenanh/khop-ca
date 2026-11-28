import csv
import io
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event
from unittest.mock import patch

from fastapi.testclient import TestClient

from khopca.app import create_app
from khopca.matching import Matcher, ModelUnavailableError
from khopca.storage import store_import


ORDERS = (
    'order_id,created_at,amount_vnd,note\n'
    'A17,2026-11-28T11:30:00,120000,Hai suất chay\n'
    'B41,2026-11-28T11:31:00,120000,=1+1\n'
)
TRANSACTIONS = (
    'transaction_id,booked_at,direction,amount_vnd,memo\n'
    'T1,2026-11-28T11:38:00,credit,120000,Đơn A17\n'
    'T2,2026-11-28T11:39:00,credit,149000,Chưa rõ đơn\n'
    'T3,2026-11-28T11:40:00,credit,120000,Chuyển tiền\n'
)


class UnavailableMatcher(Matcher):
    def analyze(self, orders, transactions, method="hybrid"):
        if method == "hybrid":
            raise ModelUnavailableError("private diagnostic information")
        return super().analyze(orders, transactions, method=method)


class AppTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "test.sqlite"
        self.app = create_app(db_path=self.db, matcher=Matcher())
        self.client = TestClient(self.app)

    def upload(self, orders=ORDERS, tx=TRANSACTIONS, client=None, expected=None):
        client = client or self.client
        if expected is None:
            expected = client.get("/matches").json()["version"] or "new"
        return client.post("/imports", headers={"X-Khopca-Version": expected}, files={
            "orders": ("orders.csv", orders.encode("utf-8-sig"), "text/csv"),
            "transactions": ("transactions.csv", tx.encode("utf-8"), "text/csv"),
        })

    def decide(self, version, tx, order=None, action="confirm", client=None, expected_action=None):
        return (client or self.client).post("/decisions", json={
            "version": version, "transaction_id": tx, "order_id": order, "action": action,
            "expected_action": expected_action,
        })

    def test_input_reports_row_and_does_not_replace_previous_import_on_error(self):
        accepted = self.upload()
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.json()["orders"][0]["note"], "Hai suất chay")
        invalid = self.upload(tx=TRANSACTIONS.replace("149000", "149.000"))
        self.assertEqual(invalid.status_code, 422)
        self.assertIn("dòng 3", invalid.json()["detail"])
        self.assertEqual(self.client.get("/matches").json()["version"], accepted.json()["version"])

    def test_rejects_duplicate_case_insensitive_order_ids(self):
        invalid = self.upload(orders=ORDERS.replace("B41,", "a17,"))
        self.assertEqual(invalid.status_code, 422)
        self.assertIn("a17", invalid.json()["detail"])

    def test_confirm_is_idempotent_and_prevents_double_allocation(self):
        version = self.upload().json()["version"]
        self.assertEqual(self.decide(version, "T1", "A17").status_code, 200)
        repeat = self.decide(version, "T1", "A17")
        self.assertEqual(repeat.json()["decisions"], [
            {"transaction_id": "T1", "order_id": "A17", "action": "confirm"}
        ])
        self.assertEqual(self.decide(version, "T3", "A17").status_code, 409)
        self.assertEqual(self.decide(version, "T1", "A17", action="undo", expected_action="confirm").status_code, 200)
        self.assertEqual(self.decide(version, "T3", "A17").status_code, 200)

    def test_simultaneous_decisions_for_same_order_have_one_winner(self):
        version = self.upload().json()["version"]
        cookie = self.client.cookies.get("khopca_session")
        now = Barrier(2)

        def confirm(transaction):
            with TestClient(self.app, cookies={"khopca_session": cookie}) as client:
                now.wait(timeout=5)
                return self.decide(version, transaction, "A17", client=client).status_code

        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertEqual(sorted(workers.map(confirm, ["T1", "T3"])), [200, 409])

    def test_stale_browser_tab_cannot_apply_decision_to_reimport(self):
        original = self.upload().json()["version"]
        replacement = self.upload().json()["version"]
        self.assertNotEqual(original, replacement)
        self.assertEqual(self.decide(original, "T1", "A17").status_code, 409)

    def test_stale_undo_cannot_remove_new_pair_and_retry_is_idempotent(self):
        version = self.upload().json()["version"]
        self.decide(version, "T1", "A17")
        self.assertEqual(self.decide(version, "T1", "A17", "undo", expected_action="confirm").status_code, 200)
        self.assertEqual(self.decide(version, "T1", "A17", "undo", expected_action="confirm").status_code, 200)
        self.assertEqual(self.decide(version, "T1", "B41").status_code, 200)
        stale = self.decide(version, "T1", "A17", "undo", expected_action="confirm")
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(self.client.get("/matches").json()["decisions"][0]["order_id"], "B41")

    def test_stale_welcome_tab_and_delete_cannot_replace_newer_import(self):
        version = self.upload().json()["version"]
        self.decide(version, "T1", "A17")
        self.assertEqual(self.upload(expected="new").status_code, 409)
        self.assertEqual(self.client.delete("/sessions", headers={"X-Khopca-Version": "old-version"}).status_code, 409)
        self.assertEqual(self.client.get("/matches").json()["decisions"][0]["order_id"], "A17")

    def test_replacing_or_deleting_a_shift_requires_its_latest_decisions(self):
        initial = self.upload().json()["version"]
        confirmed = self.decide(initial, "T1", "A17").json()
        self.assertEqual(self.upload(expected=initial).status_code, 409)
        self.assertEqual(self.client.delete("/sessions", headers={"X-Khopca-Version": initial}).status_code, 409)
        self.assertEqual(self.client.get("/matches").json()["decisions"], confirmed["decisions"])
        repeated = self.decide(initial, "T1", "A17").json()
        self.assertEqual(repeated["version"], confirmed["version"])
        independent = self.decide(initial, "T2", action="defer").json()
        self.assertEqual(len(independent["decisions"]), 2)
        self.assertEqual(self.upload(expected=confirmed["version"]).status_code, 409)
        self.assertEqual(self.upload(expected=independent["version"]).status_code, 200)

    def test_in_flight_reimport_cannot_restore_deleted_session(self):
        version = self.upload().json()["version"]
        cookie = self.client.cookies.get("khopca_session")
        entered, released = Event(), Event()

        class SlowMatcher(Matcher):
            def analyze(self, orders, transactions, method="hybrid"):
                entered.set()
                if not released.wait(5):
                    raise RuntimeError("Reimport was not released")
                return super().analyze(orders, transactions, method=method)

        slow_app = create_app(db_path=self.db, matcher=SlowMatcher())
        with TestClient(slow_app, cookies={"khopca_session": cookie}) as other:
            with ThreadPoolExecutor(max_workers=1) as workers:
                pending = workers.submit(self.upload, client=other, expected=version)
                try:
                    self.assertTrue(entered.wait(5))
                    self.assertEqual(self.client.delete("/sessions", headers={"X-Khopca-Version": version}).status_code, 200)
                finally:
                    released.set()
                result = pending.result(5)
                self.assertEqual(result.status_code, 409)
                self.assertNotIn("set-cookie", result.headers)
        self.assertIsNone(self.client.get("/matches").json()["version"])

    def test_confirmation_rejects_wrong_amount(self):
        version = self.upload().json()["version"]
        self.assertEqual(self.decide(version, "T2", "A17").status_code, 422)

    def test_report_contains_decisions_open_orders_and_safe_spreadsheet_cells(self):
        version = self.upload().json()["version"]
        self.decide(version, "T1", "A17")
        self.decide(version, "T2", action="defer")
        response = self.client.get("/export")
        self.assertEqual(response.status_code, 200)
        rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
        self.assertIn(("T1", "A17", "Đã ghép"), [
            (r["Mã giao dịch"], r["Mã đơn"], r["Trạng thái"]) for r in rows
        ])
        self.assertTrue(any(r["Mã giao dịch"] == "T2" and r["Trạng thái"] == "Để kiểm tra" for r in rows))
        self.assertTrue(any(r["Mã đơn"] == "B41" and r["Ghi chú đơn"] == "'=1+1" for r in rows))

    def test_isolation_expiration_and_deletion_preserve_other_session(self):
        with patch("khopca.storage.time.time", return_value=1000):
            self.upload()
        other = TestClient(self.app)
        self.assertIsNone(other.get("/matches").json()["version"])
        with patch("khopca.storage.time.time", return_value=2799):
            self.upload(client=other)
        with patch("khopca.storage.time.time", return_value=2801):
            self.assertIsNone(self.client.get("/matches").json()["version"])
            self.assertIsNotNone(other.get("/matches").json()["version"])
            self.assertEqual(other.delete("/sessions", headers={"X-Khopca-Version": other.get("/matches").json()["version"]}).status_code, 200)
            self.assertIsNone(other.get("/matches").json()["version"])

    def test_old_session_identifier_cannot_be_created_from_cookie(self):
        with TestClient(self.app, cookies={"khopca_session": "x" * 43}) as client:
            self.assertEqual(self.upload(client=client).status_code, 200)
            self.assertNotEqual(client.cookies.get("khopca_session", domain="testserver.local"), "x" * 43)

    def test_session_persists_across_app_restart(self):
        version = self.upload().json()["version"]
        self.decide(version, "T1", "A17")
        with TestClient(create_app(db_path=self.db, matcher=Matcher()), cookies=self.client.cookies) as restarted:
            self.assertEqual(restarted.get("/matches").json()["decisions"][0]["order_id"], "A17")

    def test_fallback_is_visible_and_retains_exact_rules(self):
        client = TestClient(create_app(db_path=self.db, matcher=UnavailableMatcher()))
        state = self.upload(client=client).json()
        self.assertFalse(state["model_available"])
        first = state["matches"][0]
        self.assertEqual(first["candidates"][0]["order_id"], "A17")
        self.assertNotIn("private diagnostic", str(state))

    def test_missing_offline_weights_exposes_degraded_mode(self):
        missing = Path(self.temp.name) / "missing"
        with patch.dict(os.environ, {"KHOPCA_MODEL_PATH": str(missing)}):
            with TestClient(create_app(db_path=self.db)) as client:
                self.assertEqual(client.get("/readyz").status_code, 503)
                state = self.upload(client=client).json()
                self.assertFalse(state["model_available"])
                self.assertEqual(state["matches"][0]["reason_code"], "exact_id")

    def test_rule_only_import_does_not_restore_unhealthy_model_readiness(self):
        class IntermittentEncoder:
            available = True

            def encode(self, texts):
                if not self.available:
                    raise ModelUnavailableError("test inference interruption")
                return [[1.0, 0.0] for _ in texts]

        encoder = IntermittentEncoder()
        with patch("khopca.app.E5Encoder", return_value=encoder):
            with TestClient(create_app(db_path=self.db)) as client:
                self.assertEqual(client.get("/readyz").status_code, 200)
                encoder.available = False
                state = self.upload(client=client, tx=TRANSACTIONS.replace("Chuyển tiền", "Suất rau trộn")).json()
                self.assertFalse(state["model_available"])
                self.assertEqual(client.get("/readyz").status_code, 503)
                client.cookies.clear()
                rules_only = self.upload(client=client).json()
                self.assertFalse(rules_only["model_available"])
                self.assertEqual(client.get("/readyz").status_code, 503)
                encoder.available = True
                self.assertEqual(client.get("/readyz").status_code, 200)

    def test_failed_inference_on_reimport_preserves_confirmed_pair(self):
        version = self.upload().json()["version"]
        version = self.decide(version, "T1", "A17").json()["version"]
        with TestClient(create_app(db_path=self.db, matcher=UnavailableMatcher()), cookies=self.client.cookies) as restarted:
            self.assertEqual(self.upload(client=restarted).status_code, 503)
            saved = restarted.get("/matches").json()
            self.assertEqual(saved["version"], version)
            self.assertEqual(saved["decisions"][0]["order_id"], "A17")

    def test_allocating_alternative_preserves_available_first_choice(self):
        dataset = self.upload().json()
        dataset["matches"][0]["candidates"].append({
            "order_id": "B41", "score": 0.1, "semantic_score": None, "lexical_score": None, "signals": ["same_amount"],
        })
        _, snapshot = store_import(self.db, self.client.cookies.get("khopca_session"), dataset, expected_version=dataset["version"])
        state = self.decide(snapshot["version"], "T3", "B41").json()
        self.assertEqual(state["matches"][0]["status"], "suggested")
        self.assertEqual([candidate["order_id"] for candidate in state["matches"][0]["candidates"]], ["A17"])

    def test_cross_origin_mutation_is_rejected(self):
        response = self.client.post("/sessions", headers={"Origin": "https://other.invalid"})
        self.assertEqual(response.status_code, 403)

    def test_export_uses_the_snapshot_seen_by_the_seller(self):
        initial = self.upload().json()["version"]
        confirmed = self.decide(initial, "T1", "A17").json()["version"]
        stale = self.client.get("/export", headers={"X-Khopca-Version": initial})
        self.assertEqual(stale.status_code, 409)
        self.assertNotIn("content-disposition", stale.headers)
        latest = self.client.get("/export", headers={"X-Khopca-Version": confirmed})
        self.assertEqual(latest.status_code, 200)
        self.assertIn("Đã ghép", latest.content.decode("utf-8-sig"))
        self.assertEqual(self.upload(expected=confirmed).status_code, 200)
        self.assertEqual(self.client.get("/export", headers={"X-Khopca-Version": confirmed}).status_code, 409)

    def test_explicit_delete_leaves_cookie_unusable(self):
        version = self.upload().json()["version"]
        cookie = self.client.cookies.get("khopca_session")
        self.assertEqual(self.client.delete("/sessions", headers={"X-Khopca-Version": version}).status_code, 200)
        self.client.cookies.set("khopca_session", cookie)
        self.assertIsNone(self.client.get("/matches").json()["version"])
        self.assertEqual(self.decide(version, "T1", "A17").status_code, 409)
