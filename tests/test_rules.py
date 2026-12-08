import unittest

from claims_desk.config import EMAILS_DIR
from claims_desk.data import load_past_decisions, load_shipments
from claims_desk.nodes import parse_email
from claims_desk.rules import decide_claims
from scripts.check_results import BEFORE_REVIEW_OVERRIDES, EXPECTED_FINAL

# What Gemini should read from each email, written by hand so the SOP rules are tested
# without an API key and without model randomness: (shipment_id, claim_type, amount_inr, photos_mentioned).
FACTS_BY_EMAIL = {
    "C01": [("SHP-1001", "damage", 18000, True)],
    "C02": [("SHP-1002", "damage", 22000, True)],
    "C03": [("SHP-1003", "shortage", 9000, False)],
    "C04": [("SHP-1004", "damage", 3200, False)],
    "C05": [("SHP-1005", "damage", 14500, True)],
    "C06": [("SHP-1006", "damage", 95000, True)],
    "C07": [("SHP-1007", "damage", 12000, True)],
    "C08": [("SHP-0987", "damage", 6500, True)],
    "C09": [("SHP-1009", "shortage", 7500, False)],
    "C10": [("SHP-1010", "damage", 4000, True)],
    "C11": [("SHP-1011", "shortage", 30000, False)],
    "C12": [("SHP-1012", "damage", 2000, False)],
    "C13": [("SHP-1013", "damage", 58000, True)],
    "C14": [("SHP-1014", "damage", 6000, True), ("SHP-1015", "damage", 4500, False)],
    "C15": [("SHP-1016", "not_a_claim", 0, False)],
}


def read_email(claim_id):
    raw_text = (EMAILS_DIR / f"{claim_id}.txt").read_text(encoding="utf-8")
    return parse_email({"raw_text": raw_text})


class ParseEmailTest(unittest.TestCase):
    def test_email_without_attachments(self):
        parsed = read_email("C05")
        self.assertEqual(parsed["attachments"], [])
        self.assertEqual(parsed["sent_date"], "2026-11-10")
        self.assertTrue(parsed["body"].startswith("Hi,"))

    def test_email_with_two_photos_and_two_claims(self):
        parsed = read_email("C14")
        self.assertEqual(parsed["attachments"], ["scratch1.jpg", "scratch2.jpg"])
        self.assertEqual(parsed["sent_date"], "2026-11-10")
        self.assertIn("SHP-1015", parsed["body"])


class DecideClaimsTest(unittest.TestCase):
    def test_every_claim_matches_the_sop(self):
        shipments_by_id = load_shipments()
        past_by_shipment = load_past_decisions()
        decided = {}
        reasons = {}
        for claim_id, facts in FACTS_BY_EMAIL.items():
            parsed = read_email(claim_id)
            claims = []
            for shipment_id, claim_type, amount_inr, photos_mentioned in facts:
                claims.append({
                    "shipment_id": shipment_id,
                    "claim_type": claim_type,
                    "amount_inr": amount_inr,
                    "photos_mentioned": photos_mentioned,
                    "notes": "",
                })
            state = {
                "claim_id": claim_id,
                "shipments_by_id": shipments_by_id,
                "past_by_shipment": past_by_shipment,
                "sent_date": parsed["sent_date"],
                "attachments": parsed["attachments"],
                "claims": claims,
                "extraction_error": False,
            }
            for row in decide_claims(state)["rows"]:
                key = (row["claim_id"], row["shipment_id"])
                decided[key] = (row["decision"], row["approved_amount_inr"])
                reasons[key] = row["reason"]

        expected = dict(EXPECTED_FINAL)
        expected.update(BEFORE_REVIEW_OVERRIDES)
        for key, expected_result in expected.items():
            with self.subTest(claim=key):
                self.assertEqual(decided.get(key), expected_result)
        self.assertEqual(len(decided), len(expected))
        self.assertIn("C-0931", reasons[("C08", "SHP-0987")])
        self.assertIn("capped", reasons[("C06", "SHP-1006")])

    def test_unreadable_email_is_escalated(self):
        state = {
            "claim_id": "C99",
            "shipments_by_id": {},
            "past_by_shipment": {},
            "sent_date": "2026-11-10",
            "attachments": [],
            "claims": [],
            "extraction_error": True,
        }
        rows = decide_claims(state)["rows"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["decision"], "escalate")
        self.assertEqual(rows[0]["approved_amount_inr"], 0)


if __name__ == "__main__":
    unittest.main()
