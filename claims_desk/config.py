from pathlib import Path

DATA_DIR = Path("Interview Kit - FDE")
EMAILS_DIR = DATA_DIR / "claim_emails"
SHIPMENTS_CSV = DATA_DIR / "shipments.csv"
PAST_DECISIONS_CSV = DATA_DIR / "past_decisions_oct.csv"
RESULTS_CSV = Path("results.csv")

CLAIM_WINDOW_DAYS = 7
APPROVAL_LIMIT_INR = 50000
PHOTO_EXTENSIONS = (".jpg", ".jpeg", ".png")

RESULT_COLUMNS = ["claim_id", "shipment_id", "decision", "approved_amount_inr", "reason", "draft_reply"]
DECISIONS = ("approve", "reject", "need_info", "escalate", "duplicate", "not_a_claim")

# Exit codes start at 3 so a handled failure is never confused with Python's own crash code 1.
EXIT_FILE_ERROR = 3
