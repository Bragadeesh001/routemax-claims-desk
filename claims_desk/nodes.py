"""Graph steps other than the SOP decision: reading the email, extracting facts with Gemini, and (later) review and replies."""

import logging
import os

from langchain_google_genai import ChatGoogleGenerativeAI

from claims_desk.config import EXTRACTION_INSTRUCTIONS
from claims_desk.models import ClaimState, EmailExtraction

logger = logging.getLogger("claims")


def parse_email(state: ClaimState) -> dict:
    lines = state["raw_text"].splitlines()
    sent_date = ""
    attachments = []
    body_start = len(lines)
    # Headers run until the first blank line; everything after it is the message body.
    for index, line in enumerate(lines):
        if line.strip() == "":
            body_start = index + 1
            break
        name, _, value = line.partition(":")
        value = value.strip()
        if name == "Date":
            sent_date = value.split(" ")[0]
        elif name == "Attachments" and value.lower() != "none":
            for attachment in value.split(","):
                attachments.append(attachment.strip())
    body = "\n".join(lines[body_start:]).strip()
    return {"sent_date": sent_date, "attachments": attachments, "body": body}


def extract_claims(state: ClaimState) -> dict:
    claim_id = state["claim_id"]
    prompt = f"{EXTRACTION_INSTRUCTIONS}\n\nEMAIL:\n<<<\n{state['body']}\n>>>"
    try:
        # Built per call so importing this module (tests, check_results) never needs a key.
        model = ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"], api_key=os.environ["GEMINI_API_KEY"])
        extraction = model.with_structured_output(EmailExtraction).invoke(prompt)
    except Exception as error:
        logger.error("Gemini extraction failed for %s: %s", claim_id, error)
        return {"claims": [], "extraction_error": True}
    if extraction is None or len(extraction.claims) == 0:
        logger.error("Gemini found no claim in %s; sending it for manual review.", claim_id)
        return {"claims": [], "extraction_error": True}

    claims = []
    for facts in extraction.claims:
        shipment_id = facts.shipment_id.upper().replace(" ", "")
        # Customers type the letter O for the digit 0 (C10 wrote SHP-1O10).
        if shipment_id.startswith("SHP-"):
            shipment_id = "SHP-" + shipment_id[4:].replace("O", "0")
        claim = facts.model_dump()
        claim["shipment_id"] = shipment_id
        claims.append(claim)
    logger.info("Read %s: %d claim(s)", claim_id, len(claims))
    return {"claims": claims, "extraction_error": False}
