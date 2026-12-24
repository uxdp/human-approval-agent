"""Shared types. Everything the model returns is parsed into one of these."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

ActionType = Literal["refund", "change_address", "reply_only", "hand_over"]


class Email(BaseModel):
    id: str
    sender: str
    body: str
    received: date


class Order(BaseModel):
    id: str
    customer_email: str
    total: float
    delivered_on: date | None = None
    status: Literal["preparing", "shipped", "delivered"]
    address: str
    refunded: float = 0  # Already given back on this order.


class Reading(BaseModel):
    """What the email says. No decision yet."""

    order_id: str = Field(description="Order number such as ML-1001, or an empty string")
    request: Literal["refund", "change_address", "question", "other"] = Field(
        description="refund, change_address, question or other"
    )
    summary: str = Field(description="One sentence")


class Proposal(BaseModel):
    """What the agent wants to do. It is only a proposal until a person agrees."""

    action: ActionType = Field(description="refund, change_address, reply_only or hand_over")
    reply: str = Field(description="Short, polite reply to the customer")
    # After the reply on purpose: once the sentence is written, small models fill the number well.
    amount: float = Field(
        default=0,
        allow_inf_nan=False,
        description="For a refund: the euros to give back. Otherwise 0",
    )
    new_address: str = Field(default="", description="Only for change_address")


class Decision(BaseModel):
    """What the reviewer answers."""

    verdict: Literal["approve", "reject", "redo"]
    comment: str = ""
    reviewer: str = "unknown"
