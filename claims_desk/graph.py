"""Wires the graph steps together in order."""

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from claims_desk.models import ClaimState
from claims_desk.nodes import draft_replies, extract_claims, manager_review, parse_email
from claims_desk.rules import decide_claims


def route_after_decide(state: ClaimState) -> str:
    for row in state["rows"]:
        if row["decision"] == "escalate":
            return "manager_review"
    return "draft_replies"


def build_graph():
    builder = StateGraph(ClaimState)
    builder.add_node("parse_email", parse_email)
    builder.add_node("extract_claims", extract_claims)
    builder.add_node("decide_claims", decide_claims)
    builder.add_node("manager_review", manager_review)
    builder.add_node("draft_replies", draft_replies)
    builder.add_edge(START, "parse_email")
    builder.add_edge("parse_email", "extract_claims")
    builder.add_edge("extract_claims", "decide_claims")
    builder.add_conditional_edges(
        "decide_claims",
        route_after_decide,
        {"manager_review": "manager_review", "draft_replies": "draft_replies"},
    )
    builder.add_edge("manager_review", "draft_replies")
    builder.add_edge("draft_replies", END)
    # interrupt() needs a checkpointer to hold the paused claim until Meera answers.
    return builder.compile(checkpointer=InMemorySaver())
