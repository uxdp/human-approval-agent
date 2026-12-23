"""The shop, behind MCP. Invented here: a real one would call Shopify or an ERP.

Run it alone with: python -m approval_agent.shop_server
"""

import json
from pathlib import Path

from mcp.server import MCPServer

from .models import Order


def make_server(orders_file: Path, sent_folder: Path) -> MCPServer:
    server = MCPServer("shop")
    sent_folder.mkdir(parents=True, exist_ok=True)

    def once(request_id: str, **action) -> bool:
        """Mode "x" refuses to write a file twice, so the same request cannot refund twice."""
        try:
            with (sent_folder / f"{request_id}.json").open("x", encoding="utf-8") as file:
                json.dump(action, file, ensure_ascii=False)
        except FileExistsError:
            return False
        return True

    @server.tool()
    def get_order(order_id: str) -> Order | None:
        """Read one order. Nothing when it does not exist."""
        orders = json.loads(orders_file.read_text(encoding="utf-8"))
        return next((Order(**order) for order in orders if order["id"] == order_id), None)

    @server.tool()
    def refund(request_id: str, order_id: str, amount: float, reply: str) -> bool:
        """Refund a customer and send the reply. False if this request was already done."""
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
