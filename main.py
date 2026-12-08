"""Entry point: load the reference data and (from step 3) run every claim email through the graph."""

import logging
import sys

from dotenv import load_dotenv

from claims_desk.config import DATA_DIR, EXIT_FILE_ERROR
from claims_desk.data import load_past_decisions, load_shipments

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(message)s")
# The HTTP client under the Gemini SDK logs every request at INFO, which would bury the milestone lines.
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("claims")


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
