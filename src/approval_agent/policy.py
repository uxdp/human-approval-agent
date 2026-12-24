"""The company's rules, in plain code.

A prompt can be talked out of a rule. This function cannot: it runs after the model,
on every proposal, and again just before execution.
"""

import re

from .models import Email, Order, Proposal

REFUND_WINDOW_DAYS = 30
NEEDS_APPROVAL = {"refund", "change_address"}
MONEY = re.compile(r"€|\$|£|\beuros?\b|\beur\b|refund|rembours", re.IGNORECASE)


def needs_approval(proposal: Proposal) -> bool:
    """A sentence about money is a promise, even when no money moves."""
    return proposal.action in NEEDS_APPROVAL or bool(MONEY.search(proposal.reply))


def owns(email: Email, order: Order) -> bool:
    return email.sender.lower() == order.customer_email.lower()


def broken_rules(email: Email, order: Order | None, proposal: Proposal) -> list[str]:
    if proposal.action in {"reply_only", "hand_over"}:
        return []
    if order is None:
        return ["No order found: only reply_only or hand_over is possible."]
    if not owns(email, order):
        return ["The sender does not own this order: use hand_over."]

    problems = []
    if proposal.action == "refund":
        if proposal.amount <= 0:
            problems.append("The refund amount must be above 0.")
        if proposal.amount > order.total:
            problems.append(f"The refund cannot exceed the order total, {order.total:.2f} EUR.")
        elif proposal.amount > order.total - order.refunded:
            problems.append(f"{order.refunded:.2f} EUR already refunded: use hand_over.")
        if order.delivered_on is None:
            problems.append("The order is not delivered yet: use hand_over.")
        elif (email.received - order.delivered_on).days > REFUND_WINDOW_DAYS:
            problems.append(f"Delivered over {REFUND_WINDOW_DAYS} days ago: use hand_over.")
    if proposal.action == "change_address":
        if order.status != "preparing":
            problems.append("The parcel has already left: use hand_over.")
        if not proposal.new_address.strip():
            problems.append("The new address is missing.")
    return problems
