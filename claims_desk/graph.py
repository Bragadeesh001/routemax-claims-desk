"""Wires the graph steps together in order."""

from langgraph.graph import END, START, StateGraph

from claims_desk.models import ClaimState
from claims_desk.nodes import draft_replies, extract_claims, parse_email
from claims_desk.rules import decide_claims


def build_graph():
    builder = StateGraph(ClaimState)
    builder.add_node("parse_email", parse_email)
    builder.add_node("extract_claims", extract_claims)
    builder.add_node("decide_claims", decide_claims)
    builder.add_node("draft_replies", draft_replies)
    builder.add_edge(START, "parse_email")
    builder.add_edge("parse_email", "extract_claims")
    builder.add_edge("extract_claims", "decide_claims")
    builder.add_edge("decide_claims", "draft_replies")
    builder.add_edge("draft_replies", END)
    return builder.compile()
