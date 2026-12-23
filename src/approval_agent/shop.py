"""The agent's side of the shop. The model never sees these tools: only the workflow calls them,
after the rules and the person. Giving `refund` to the model would make the approval optional."""

import asyncio
import sys

from mcp import Client, StdioServerParameters
from mcp.server import MCPServer

from .models import Order, Proposal

LOCAL_SHOP = StdioServerParameters(
    command=sys.executable, args=["-m", "approval_agent.shop_server"]
)


class Shop:
    def __init__(self, server: MCPServer | StdioServerParameters | str) -> None:
        """A local command, the URL of a remote server, or the server itself in tests."""
        self.server = server

    def get_order(self, order_id: str) -> Order | None:
        order = self._call("get_order", order_id=order_id.strip().upper())
        return Order(**order) if order else None

    def execute(self, request_id: str, order_id: str, proposal: Proposal) -> bool:
        """False means this request was already done."""
        reply = proposal.reply
        if proposal.action == "refund":
            arguments = {"order_id": order_id, "amount": proposal.amount, "reply": reply}
            return self._call("refund", request_id=request_id, **arguments)
        if proposal.action == "change_address":
            arguments = {"order_id": order_id, "address": proposal.new_address, "reply": reply}
            return self._call("change_address", request_id=request_id, **arguments)
        return self._call("send_reply", request_id=request_id, reply=reply)

    def _call(self, tool: str, **arguments):
        async def call():
            async with Client(self.server, read_timeout_seconds=30) as client:
                return await client.call_tool(tool, arguments)

        result = asyncio.run(call())
        if result.is_error:
            raise RuntimeError(f"The shop refused {tool}: {result.content}")
        return result.structured_content["result"]
