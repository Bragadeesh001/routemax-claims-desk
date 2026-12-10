"""The SOP rule ladder. Every claim decision in the app is made here, in plain code, never by the model."""

import logging
import re
from datetime import date

from claims_desk.config import APPROVAL_LIMIT_INR, CLAIM_WINDOW_DAYS, PHOTO_EXTENSIONS
from claims_desk.models import ClaimState

logger = logging.getLogger("claims")


def decide_claims(state: ClaimState) -> dict:
    claim_id = state["claim_id"]
    rows = []
    if state["extraction_error"]:
        rows.append({
            "claim_id": claim_id,
            "shipment_id": "",
            "customer": "",
            "decision": "escalate",
            "approved_amount_inr": 0,
            "reason": "Could not read this email automatically; needs manual review.",
            "draft_reply": "",
        })
        logger.info("Decided %s: escalate 0 (email could not be read)", claim_id)
        return {"rows": rows}

    sent_date = date.fromisoformat(state["sent_date"])
    photo_attached = False
    for attachment in state["attachments"]:
        if attachment.lower().endswith(PHOTO_EXTENSIONS):
            photo_attached = True

    for claim in state["claims"]:
        shipment_id = claim["shipment_id"]
        claim_type = claim["claim_type"]
        shipment = state["shipments_by_id"].get(shipment_id)
        past = state["past_by_shipment"].get(shipment_id)
        customer = ""
        if shipment is not None:
            customer = shipment["customer"]

        # The checks run in SOP order and the first one that matches decides the claim.
        decision = ""
        amount = 0
        reason = ""
        if claim_type == "not_a_claim":
            decision = "not_a_claim"
            reason = "This email is a request, not a damage or shortage claim."
        elif past is not None:
            decision = "duplicate"
            reason = f"Already decided as {past['claim_id']} ({past['decision']}): {past['notes']}"
        elif shipment is None:
            decision = "need_info"
            reason = "Shipment number not found; the correct number is needed."
        else:
            days = (sent_date - date.fromisoformat(shipment["delivered_date"])).days
            # An image attachment alone is not enough: in C14 the photos belong to only one of the two claims.
            has_photos = photo_attached and claim["photos_mentioned"]
            pod_remarks = shipment["pod_remarks"].strip()
            received = None
            count_match = re.search(r"\d+", pod_remarks)
            if count_match is not None:
                received = int(count_match.group())
            pieces_shipped = int(shipment["pieces_shipped"])
            declared_value = int(shipment["declared_value_inr"])
            payable = min(claim["amount_inr"], declared_value)
            capped_note = ""
            if payable < claim["amount_inr"]:
                capped_note = (
                    f" Claimed Rs {claim['amount_inr']:,} was capped at the declared value of Rs {declared_value:,}, the most that can be paid."
                )

            if days > CLAIM_WINDOW_DAYS:
                decision = "reject"
                reason = f"Filed {days} days after delivery; the limit is {CLAIM_WINDOW_DAYS} days."
            elif claim_type == "damage" and "good condition" in shipment["pod_status"].lower() and pod_remarks == "":
                decision = "reject"
                reason = "POD was signed as received in good condition with no remarks."
            elif claim_type == "shortage" and received is None:
                decision = "reject"
                reason = "POD shows no shortage."
            elif claim_type == "shortage" and received >= pieces_shipped:
                decision = "reject"
                reason = f"POD confirms full count ({received} of {pieces_shipped})."
            elif claim_type == "damage" and not has_photos:
                decision = "need_info"
                reason = "No photos of the damage received; photos are needed to decide."
            elif payable > APPROVAL_LIMIT_INR:
                decision = "escalate"
                amount = payable
                reason = (
                    f"Rs {payable:,} is above the Rs {APPROVAL_LIMIT_INR:,} approval limit; "
                    f"needs Meera's approval.{capped_note}"
                )
            elif claim_type == "damage":
                decision = "approve"
                amount = payable
                reason = f"Filed {days} days after delivery, photos received, POD notes: '{pod_remarks}'.{capped_note}"
            else:
                decision = "approve"
                amount = payable
                reason = f"POD shows {received} of {pieces_shipped} pieces received.{capped_note}"

        rows.append({
            "claim_id": claim_id,
            "shipment_id": shipment_id,
            "customer": customer,
            "decision": decision,
            "approved_amount_inr": amount,
            "reason": reason,
            "draft_reply": "",
        })
        logger.info("Decided %s %s: %s %d", claim_id, shipment_id, decision, amount)
    return {"rows": rows}
