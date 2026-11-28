from pathlib import Path
import unittest

from khopca import matching


def order(order_id, note="cơm chay giao cổng", amount=120_000):
    return {
        "order_id": order_id,
        "created_at": "2026-11-28T11:30:00",
        "amount_vnd": amount,
        "note": note,
    }


def transaction(memo, transaction_id="T01", amount=120_000, direction="credit"):
    return {
        "transaction_id": transaction_id,
        "booked_at": "2026-11-28T11:35:00",
        "direction": direction,
        "amount_vnd": amount,
        "memo": memo,
    }


class FixtureEncoder:
    vectors = {
        "query: 2 phan khong thit giao cong": (1.0, 0.0),
        "passage: hai suất cơm chay giao cổng trường": (1.0, 0.0),
        "passage: hai suất cơm sườn lấy tại quầy": (0.0, 1.0),
    }

    def encode(self, texts):
        return [self.vectors[text] for text in texts]


class UnavailableEncoder:
    def encode(self, texts):
        raise OSError("model files unavailable")


class MatchingTests(unittest.TestCase):
    def setUp(self):
        self.matcher = matching.Matcher(UnavailableEncoder())

    def test_exact_id_matches_standalone_and_case_insensitively(self):
        analysis, = self.matcher.analyze([order("A17"), order("B41")], [transaction("[a17]")])

        self.assertEqual(analysis["status"], "suggested")
        self.assertEqual(analysis["reason_code"], "exact_id")
        self.assertEqual([row["order_id"] for row in analysis["candidates"]], ["A17"])
        self.assertIn("exact_id", analysis["candidates"][0]["signals"])

    def test_exact_id_cannot_match_inside_a_longer_code(self):
        for memo in ["AA17", "A170", "REF-A17", "A17_more", "REF.A17", "A17.202"]:
            with self.subTest(memo=memo):
                analysis, = self.matcher.analyze([order("A17")], [transaction(memo)], method="exact")

                self.assertEqual(analysis["status"], "review")
                self.assertNotIn("exact_id", analysis["candidates"][0]["signals"])

    def test_dotted_order_id_can_match_as_one_code(self):
        analysis, = self.matcher.analyze(
            [order("A17"), order("A17.202")], [transaction("Đã trả [a17.202].")]
        )

        self.assertEqual(analysis["reason_code"], "exact_id")
        self.assertEqual([row["order_id"] for row in analysis["candidates"]], ["A17.202"])

    def test_sentence_punctuation_is_not_part_of_an_order_id(self):
        analysis, = self.matcher.analyze([order("A17")], [transaction("Mã đơn: A17.")])

        self.assertEqual(analysis["reason_code"], "exact_id")

    def test_labelled_unknown_dotted_code_does_not_suggest_the_prefix(self):
        analysis, = self.matcher.analyze([order("A17")], [transaction("Mã đơn: A17.202")])

        self.assertEqual(analysis["status"], "review")
        self.assertEqual(analysis["reason_code"], "unknown_order_id")

    def test_alphabetic_order_ids_need_an_explicit_label(self):
        orders = [order("A"), order("COM")]
        analyses = self.matcher.analyze(
            orders, [transaction("a ck"), transaction("com chay", "T02")], method="exact"
        )

        self.assertEqual([row["status"] for row in analyses], ["review", "review"])
        self.assertTrue(all("exact_id" not in row["candidates"][0]["signals"] for row in analyses))

    def test_explicit_label_provides_evidence_for_a_single_letter_id(self):
        analysis, = self.matcher.analyze([order("A")], [transaction("Mã đơn: a")])

        self.assertEqual(analysis["reason_code"], "exact_id")

    def test_quantities_and_amounts_do_not_claim_number_shaped_ids(self):
        orders = [order("2"), order("120000"), order("120.000")]
        for memo in ["2 suất", "ck 120000 đồng", "ck 120.000 VND", "2."]:
            with self.subTest(memo=memo):
                analysis, = self.matcher.analyze(orders, [transaction(memo)], method="exact")

                self.assertEqual(analysis["status"], "review")
                self.assertTrue(all("exact_id" not in row["signals"] for row in analysis["candidates"]))

    def test_product_evidence_still_ranks_when_quantity_is_an_imported_id(self):
        analysis, = matching.Matcher(FixtureEncoder()).analyze(
            [order("2", "hai suất cơm sườn lấy tại quầy"), order("A17", "hai suất cơm chay giao cổng trường")],
            [transaction("2 phan khong thit giao cong")],
        )

        self.assertEqual(analysis["reason_code"], "ranked_match")
        self.assertEqual(analysis["candidates"][0]["order_id"], "A17")

    def test_labelled_numeric_ids_keep_unknown_conflict_and_amount_guards(self):
        orders = [order("003"), order("2"), order("41", amount=90_000)]
        for memo, reason in [
            ("Mã đơn số: 003, 2 suất", "exact_id"),
            ("Order no. 003", "exact_id"),
            ("Mã đơn: 9, 2 suất", "unknown_order_id"),
            ("ma don 41, 2 suat", "id_amount_mismatch"),
            ("mã đơn 003, mã đơn 2", "conflicting_ids"),
        ]:
            with self.subTest(memo=memo):
                analysis, = self.matcher.analyze(orders, [transaction(memo)])

                self.assertEqual(analysis["reason_code"], reason)
                if reason == "exact_id":
                    self.assertEqual(analysis["candidates"][0]["order_id"], "003")

    def test_conflicting_order_ids_require_review_even_if_only_one_amount_matches(self):
        analysis, = self.matcher.analyze(
            [order("A17"), order("B41", amount=110_000)], [transaction("A17 hoặc B41")]
        )

        self.assertEqual(analysis["status"], "review")
        self.assertEqual(analysis["reason_code"], "conflicting_ids")
        self.assertEqual([row["order_id"] for row in analysis["candidates"]], ["A17"])

    def test_exact_id_with_wrong_amount_does_not_fall_through_to_text(self):
        analysis, = self.matcher.analyze(
            [order("A17", amount=100_000), order("B41")], [transaction("A17 com chay giao cong")]
        )

        self.assertEqual(analysis["status"], "review")
        self.assertEqual(analysis["reason_code"], "id_amount_mismatch")
        self.assertEqual([row["order_id"] for row in analysis["candidates"]], ["B41"])

    def test_a_labelled_unknown_order_id_requires_review(self):
        analysis, = self.matcher.analyze([order("A17")], [transaction("Mã đơn: Z09")])

        self.assertEqual(analysis["status"], "review")
        self.assertEqual(analysis["reason_code"], "unknown_order_id")

    def test_hard_filters_apply_before_inference(self):
        analyses = self.matcher.analyze(
            [order("A17")],
            [transaction("A17", "T01", direction="debit"), transaction("A17", "T02", amount=1)],
        )

        self.assertEqual(
            [(row["transaction_id"], row["status"], row["reason_code"], row["candidates"]) for row in analyses],
            [("T01", "unmatched", "non_credit", []), ("T02", "unmatched", "no_equal_amount", [])],
        )

    def test_generic_memo_never_suggests_the_only_order(self):
        for memo in ["", "chuyen tien", "CHUYỂN KHOẢN", "MBVCB.12345678. thanh toán đơn hàng"]:
            with self.subTest(memo=memo):
                analysis, = self.matcher.analyze([order("A17")], [transaction(memo)])

                self.assertEqual(analysis["status"], "review")
                self.assertEqual(analysis["reason_code"], "generic_memo")
                self.assertEqual(analysis["candidates"][0]["signals"], ["same_amount"])

    def test_lexical_baseline_can_match_accentless_text_without_loading_model(self):
        analysis, = self.matcher.analyze(
            [order("A17"), order("B41", "cà phê mang về")],
            [transaction("com chay giao cong")],
            method="lexical",
        )

        self.assertEqual(analysis["status"], "suggested")
        self.assertEqual(analysis["reason_code"], "ranked_match")
        self.assertEqual(analysis["candidates"][0]["order_id"], "A17")
        self.assertIsNone(analysis["candidates"][0]["semantic_score"])
        self.assertEqual(analysis["candidates"][0]["lexical_score"], 1.0)

    def test_hybrid_ranks_with_prefixed_embeddings_and_retains_both_scores(self):
        analysis, = matching.Matcher(FixtureEncoder()).analyze(
            [
                order("B41", "hai suất cơm sườn lấy tại quầy"),
                order("A17", "hai suất cơm chay giao cổng trường"),
                order("C30", "mô tả khác giá", amount=95_000),
            ],
            [transaction("2 phan khong thit giao cong")],
        )

        self.assertEqual(analysis["status"], "suggested")
        self.assertEqual([row["order_id"] for row in analysis["candidates"]], ["A17", "B41"])
        strongest = analysis["candidates"][0]
        self.assertTrue(0 <= strongest["score"] <= 1)
        self.assertEqual(strongest["semantic_score"], 1.0)
        self.assertGreater(strongest["lexical_score"], 0)
        self.assertIn("semantic", strongest["signals"])

    def test_high_scoring_ties_remain_review_and_show_two_stable_candidates(self):
        analysis, = self.matcher.analyze(
            [order("C70"), order("B41"), order("A17")],
            [transaction("com chay giao cong")],
            method="lexical",
        )

        self.assertEqual(analysis["status"], "review")
        self.assertEqual(analysis["reason_code"], "ambiguous")
        self.assertEqual([row["order_id"] for row in analysis["candidates"]], ["A17", "B41"])

    def test_weak_memo_never_suggests_sole_equal_amount_order(self):
        analysis, = self.matcher.analyze([order("A17")], [transaction("balo da")], method="lexical")

        self.assertEqual(analysis["status"], "review")
        self.assertEqual(analysis["reason_code"], "insufficient_evidence")

    def test_two_credits_with_evidence_for_same_order_remain_review(self):
        analyses = self.matcher.analyze(
            [order("A17"), order("B41", "cà phê mang về")],
            [transaction("A17"), transaction("com chay giao cong", "T02")],
            method="lexical",
        )

        self.assertEqual(
            [(row["status"], row["reason_code"]) for row in analyses],
            [("review", "competing_transactions")] * 2,
        )

    def test_generic_memo_does_not_claim_an_order(self):
        analyses = self.matcher.analyze([order("A17")], [transaction("A17"), transaction("ck", "T02")])

        self.assertEqual([row["status"] for row in analyses], ["suggested", "review"])

    def test_injected_thresholds_can_make_lexical_gate_more_conservative(self):
        matcher = matching.Matcher(
            UnavailableEncoder(), thresholds=matching.MatchThresholds(lexical_margin=0.50)
        )
        analysis, = matcher.analyze(
            [order("A17"), order("B41", "cơm chay giao quầy")],
            [transaction("com chay giao cong")],
            method="lexical",
        )

        self.assertEqual(analysis["reason_code"], "ambiguous")

    def test_hybrid_reports_model_failure_instead_of_switching_to_baseline(self):
        with self.assertRaises(matching.ModelUnavailableError):
            self.matcher.analyze([order("A17")], [transaction("com chay giao cong")])

    def test_explicit_missing_local_model_is_an_error(self):
        with self.assertRaises(matching.ModelUnavailableError):
            matching.E5Encoder(str(Path(__file__).with_name("missing-model-directory")))
