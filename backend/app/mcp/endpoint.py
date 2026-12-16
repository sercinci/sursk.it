"""Serves the MCP server over streamable HTTP at /mcp."""

from __future__ import annotations

from mcp.server import MCPServer
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse
from starlette.types import Receive, Scope, Send

from app.schemas.common import failure

MAX_REQUEST_BYTES = 256 * 1024


def create_session_manager(server: MCPServer) -> StreamableHTTPSessionManager:
    """Stateless transport: no session affinity or memory needed between requests."""
    server.streamable_http_app(
        stateless_http=True,
        json_response=True,
        max_request_body_size=MAX_REQUEST_BYTES,
        # Host/Origin checks protect private local servers from web pages. This one is public,
        # read-only and unauthenticated, and is reached through several hostnames.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    return server.session_manager


class McpEndpoint:
    """ASGI endpoint delegating to the session manager created in the app lifespan."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["method"] != "POST":
            # Stateless servers have no event stream to open (GET) or session to end (DELETE).
            response = JSONResponse(
                status_code=405,
                headers={"Allow": "POST"},
                content=failure(
                    code="http_405",
                    message="This is an MCP endpoint. Add its URL to an MCP client.",
                ).model_dump(),
            )
            await response(scope, receive, send)
            return
        await scope["app"].state.mcp_sessions.handle_request(scope, receive, send)
