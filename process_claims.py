"""RouteMax Claims Desk POC: decide each sample claim email by the written SOP and write results.csv."""

import csv
import logging
import sys
from pathlib import Path
from typing import Literal, TypedDict

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(message)s")
# The HTTP client under the Gemini SDK logs every request at INFO, which would bury the milestone lines.
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("claims")

# --- CONSTANTS ---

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

# --- DATA SHAPES ---


class ClaimFacts(BaseModel):
    shipment_id: str = Field(description="Shipment number exactly as written in the email, for example SHP-1001.")
    claim_type: Literal["damage", "shortage", "not_a_claim"] = Field(
        description="damage for damaged goods, shortage for missing pieces, not_a_claim when the email asks for something else."
    )
    amount_inr: int = Field(description="Amount claimed for this shipment in whole rupees; 0 when no amount is claimed.")
    photos_mentioned: bool = Field(
        description="True only if the email text says photos, images or pictures are attached for this claim."
    )
    notes: str = Field(description="Anything unusual about this claim, or an empty string.")


class EmailExtraction(BaseModel):
    claims: list[ClaimFacts] = Field(description="One item per shipment number mentioned in the email.")


class ClaimState(TypedDict):
    claim_id: str
    raw_text: str
    shipments_by_id: dict
    past_by_shipment: dict
    sent_date: str
    attachments: list[str]
    body: str
    claims: list[dict]
    extraction_error: bool
    rows: list[dict]


# --- LOADERS ---


def load_shipments() -> dict:
    shipments_by_id = {}
    # utf-8-sig also accepts a file saved by Excel with a byte-order mark.
    with open(SHIPMENTS_CSV, newline="", encoding="utf-8-sig") as csv_file:
        for row in csv.DictReader(csv_file):
            shipments_by_id[row["shipment_id"]] = row
    return shipments_by_id


def load_past_decisions() -> dict:
    past_by_shipment = {}
    with open(PAST_DECISIONS_CSV, newline="", encoding="utf-8-sig") as csv_file:
        for row in csv.DictReader(csv_file):
            past_by_shipment[row["shipment_id"]] = row
    return past_by_shipment


# --- NODES ---

# --- GRAPH ---

# --- MAIN ---


def main() -> None:
    try:
        shipments_by_id = load_shipments()
        past_by_shipment = load_past_decisions()
    except OSError as error:
        logger.error("Could not read the input CSVs in %s: %s", DATA_DIR, error)
        sys.exit(EXIT_FILE_ERROR)
    logger.info("Loaded %d shipments and %d past decisions", len(shipments_by_id), len(past_by_shipment))


if __name__ == "__main__":
    main()
