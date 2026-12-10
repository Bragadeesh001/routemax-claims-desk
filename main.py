"""Entry point: load the reference data, run every claim email through the graph, and write results.csv."""

import csv
import logging
import os
import sys

from dotenv import load_dotenv
from langgraph.types import Command

from claims_desk.config import (
    API_KEY_PLACEHOLDER,
    DATA_DIR,
    EMAILS_DIR,
    EXIT_FILE_ERROR,
    EXIT_MISSING_SETTING,
    EXIT_NO_ANSWER,
    RESULT_COLUMNS,
    RESULTS_CSV,
)
from claims_desk.data import load_past_decisions, load_shipments
from claims_desk.graph import build_graph

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(message)s")
# The Gemini SDK and its HTTP client log every request at INFO, which would bury the milestone lines.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpx2").setLevel(logging.WARNING)
logging.getLogger("google_genai").setLevel(logging.WARNING)
logger = logging.getLogger("claims")


def main() -> None:
    try:
        shipments_by_id = load_shipments()
        past_by_shipment = load_past_decisions()
    except OSError as error:
        logger.error("Could not read the input CSVs in %s: %s", DATA_DIR, error)
        sys.exit(EXIT_FILE_ERROR)
    logger.info("Loaded %d shipments and %d past decisions", len(shipments_by_id), len(past_by_shipment))

    # Checked after the load line so the data can be verified without a key.
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if api_key == "" or api_key == API_KEY_PLACEHOLDER:
        logger.error("GEMINI_API_KEY is not set in .env; paste your key from https://aistudio.google.com/apikey and run again.")
        sys.exit(EXIT_MISSING_SETTING)
    if os.environ.get("GEMINI_MODEL", "") == "":
        logger.error("GEMINI_MODEL is not set in .env; copy the GEMINI_MODEL line from .env.example.")
        sys.exit(EXIT_MISSING_SETTING)

    graph = build_graph()
    email_paths = sorted(EMAILS_DIR.glob("C*.txt"))
    logger.info("Found %d emails in %s", len(email_paths), EMAILS_DIR)
    all_rows = []
    for email_path in email_paths:
        claim_id = email_path.stem
        try:
            raw_text = email_path.read_text(encoding="utf-8")
        except OSError as error:
            logger.error("Could not read %s: %s", email_path, error)
            sys.exit(EXIT_FILE_ERROR)
        initial_state = {
            "claim_id": claim_id,
            "raw_text": raw_text,
            "shipments_by_id": shipments_by_id,
            "past_by_shipment": past_by_shipment,
        }
        config = {"configurable": {"thread_id": claim_id}}
        result = graph.invoke(initial_state, config=config)
        while "__interrupt__" in result:
            escalated_rows = result["__interrupt__"][0].value
            answers = []
            for row in escalated_rows:
                print(f"{row['claim_id']} {row['shipment_id']} ({row['customer']}): Rs {row['approved_amount_inr']:,}. {row['reason']}")
                try:
                    answer = input(f"Meera, approve / reject / amount for {row['claim_id']}: ")
                except EOFError:
                    logger.error("No answer from Meera for %s; stopping.", row["claim_id"])
                    sys.exit(EXIT_NO_ANSWER)
                answers.append(answer)
            result = graph.invoke(Command(resume=answers), config=config)
        all_rows.extend(result["rows"])

    try:
        # utf-8-sig so Excel shows non-ASCII characters in the replies correctly.
        with open(RESULTS_CSV, "w", newline="", encoding="utf-8-sig") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=RESULT_COLUMNS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(all_rows)
    except OSError as error:
        logger.error("Could not write %s (is it open in a spreadsheet?): %s", RESULTS_CSV, error)
        sys.exit(EXIT_FILE_ERROR)
    logger.info("Wrote %d rows to %s", len(all_rows), RESULTS_CSV)


if __name__ == "__main__":
    main()
