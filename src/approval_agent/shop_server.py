"""The shop, behind MCP. Invented here: a real one would call Shopify or an ERP.

Run it alone with: python -m approval_agent.shop_server
"""

import json
import os
import re
from pathlib import Path

from mcp.server import MCPServer

from .models import Order


def make_server(orders_file: Path, sent_folder: Path) -> MCPServer:
    server = MCPServer("shop")
    sent_folder.mkdir(parents=True, exist_ok=True)

    def once(request_id: str, **action) -> bool:
        """os.link refuses an existing name, so the same request cannot refund twice.
        Writing aside first means a crash never leaves a half-written action."""
        if not re.fullmatch(r"[A-Za-z0-9_-]+", request_id):
            raise ValueError("bad request number")  # It becomes a file name.
        draft = sent_folder / f"{request_id}.{os.getpid()}.tmp"
        draft.write_text(json.dumps(action, ensure_ascii=False), encoding="utf-8")
        try:
            os.link(draft, sent_folder / f"{request_id}.json")
        except FileExistsError:
            return False
        finally:
            draft.unlink()
        return True

    def already_done(request_id: str) -> bool:
        return (sent_folder / f"{request_id}.json").exists()

    def refunded(order_id: str) -> float:
        actions = [json.loads(f.read_text(encoding="utf-8")) for f in sent_folder.glob("*.json")]
        return sum(
            a["amount"] for a in actions if a["tool"] == "refund" and a["order_id"] == order_id
        )

    def find(order_id: str) -> Order | None:
        orders = json.loads(orders_file.read_text(encoding="utf-8"))
        order = next((Order(**order) for order in orders if order["id"] == order_id), None)
        return order and order.model_copy(update={"refunded": refunded(order_id)})

    @server.tool()
    def get_order(order_id: str) -> Order | None:
        """Read one order. Nothing when it does not exist."""
        return find(order_id)

    @server.tool()
    def is_done(request_id: str) -> bool:
        """Was this request already carried out? Asked again after a timeout."""
        return already_done(request_id)

    @server.tool()
    def refund(request_id: str, order_id: str, amount: float, reply: str) -> bool:
        """Refund a customer and send the reply. False if this request was already done."""
        order = find(order_id)
        # The shop checks again: it does not have to trust the program that calls it.
        if not already_done(request_id) and (
            order is None or not 0 < amount <= order.total - order.refunded
        ):
            raise ValueError("refund not possible for this order")
        return once(request_id, tool="refund", order_id=order_id, amount=amount, reply=reply)

    @server.tool()
    def change_address(request_id: str, order_id: str, address: str, reply: str) -> bool:
        """Change where a parcel goes and send the reply. False if already done."""
        return once(
            request_id, tool="change_address", order_id=order_id, address=address, reply=reply
        )

    @server.tool()
    def send_reply(request_id: str, reply: str) -> bool:
        """Answer the customer, nothing else. False if already done."""
        return once(request_id, tool="send_reply", reply=reply)

    return server


if __name__ == "__main__":
    make_server(Path("data/orders.json"), Path("runtime/sent")).run()
