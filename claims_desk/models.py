from typing import Literal, TypedDict

from pydantic import BaseModel, Field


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


class DraftReply(BaseModel):
    reply: str = Field(description="The full reply email body, 3 to 5 sentences, signed RouteMax Claims Team.")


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
