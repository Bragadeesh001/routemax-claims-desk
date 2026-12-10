"""Graph steps other than the SOP decision: reading the email, extracting facts, Meera's review, and wording replies."""

import logging
import os

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.types import interrupt

from claims_desk.config import EXTRACTION_INSTRUCTIONS, REPLY_INSTRUCTIONS
from claims_desk.models import ClaimState, DraftReply, EmailExtraction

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


def manager_review(state: ClaimState) -> dict:
    escalated_rows = []
    for row in state["rows"]:
        if row["decision"] == "escalate":
            escalated_rows.append(row)
    # The graph pauses here; on resume LangGraph re-runs this node and interrupt() returns Meera's answers.
    answers = interrupt(escalated_rows)

    updated_rows = []
    answer_index = 0
    for row in state["rows"]:
        if row["decision"] != "escalate":
            updated_rows.append(row)
            continue
        answer = answers[answer_index].strip().lower()
        answer_index += 1
        updated_row = dict(row)
        amount = row["approved_amount_inr"]
        # An unreadable email is escalated with Rs 0, so there is nothing to approve on it.
        if answer == "approve" and amount > 0:
            updated_row["decision"] = "approve"
            updated_row["reason"] = row["reason"] + " Approved by Meera."
        elif answer == "reject":
            updated_row["decision"] = "reject"
            updated_row["approved_amount_inr"] = 0
            updated_row["reason"] = row["reason"] + " Rejected by Meera."
        elif answer.isascii() and answer.isdigit() and 0 < int(answer) <= amount:
            updated_row["decision"] = "approve"
            updated_row["approved_amount_inr"] = int(answer)
            updated_row["reason"] = row["reason"] + f" Approved by Meera at Rs {int(answer):,}."
        else:
            # Only logged: the reason feeds the customer reply, so what Meera typed must not end up in it.
            logger.warning("Meera's answer '%s' for %s was not applied; it stays escalated.", answer, row["claim_id"])
        logger.info(
            "After Meera's review %s %s: %s %d",
            row["claim_id"], row["shipment_id"], updated_row["decision"], updated_row["approved_amount_inr"],
        )
        updated_rows.append(updated_row)
    return {"rows": updated_rows}


def draft_replies(state: ClaimState) -> dict:
    updated_rows = []
    for row in state["rows"]:
        customer = row["customer"]
        if customer == "":
            customer = "Customer"
        facts = (
            f"Customer: {customer}\n"
            f"Claim id: {row['claim_id']}\n"
            f"Shipment id: {row['shipment_id']}\n"
            f"Decision: {row['decision']}\n"
            f"Reason: {row['reason']}"
        )
        # Only approvals carry an amount line, so the model cannot present an unapproved figure as approved.
        if row["decision"] == "approve":
            facts += f"\nAmount we will pay: Rs {row['approved_amount_inr']:,}"
        draft = ""
        try:
            model = ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"], api_key=os.environ["GEMINI_API_KEY"])
            reply = model.with_structured_output(DraftReply).invoke(f"{REPLY_INSTRUCTIONS}\n\n{facts}")
            if reply is not None:
                draft = reply.reply.strip()
        except Exception as error:
            logger.error("Gemini reply drafting failed for %s %s: %s", row["claim_id"], row["shipment_id"], error)
        if draft == "":
            logger.warning("Using the template reply for %s %s", row["claim_id"], row["shipment_id"])
            draft = (
                f"Dear {customer}, regarding your claim {row['claim_id']} for shipment {row['shipment_id']}: "
                f"our decision is {row['decision']}. {row['reason']} Regards, RouteMax Claims Team"
            )
        updated_row = dict(row)
        updated_row["draft_reply"] = draft
        updated_rows.append(updated_row)
    logger.info("Drafted %d reply(s) for %s", len(updated_rows), state["claim_id"])
    return {"rows": updated_rows}
