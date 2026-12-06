"""discord-mcp: a small MCP server that lets AI agents post and read in Discord as your own bots.

Run: python server.py   (stdio transport; your MCP client starts it)
Tools: list_channels, post_message, read_messages. Each takes `bot`, which selects <BOT>_DISCORD_TOKEN.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:  # mcp 2.x
    from mcp.server.mcpserver import MCPServer as _Server
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server
    from mcp.server.fastmcp.exceptions import ToolError
import discord_api as d

DEFAULT_BOT = os.environ.get("DISCORD_DEFAULT_BOT", "bot")
mcp = _Server("discord")


def _safe(fn, *args):
    """Return the real Discord or config problem to the agent instead of a generic tool error."""
    try:
        return fn(*args)
    except (d.DiscordError, OSError, ValueError) as e:
        raise ToolError(str(e))


@mcp.tool()
def list_channels(bot: str = DEFAULT_BOT) -> list[dict]:
    """List the servers and text channels this bot can see, with their IDs."""
    return _safe(d.list_channels, bot)


@mcp.tool()
def post_message(channel: str, text: str, bot: str = DEFAULT_BOT) -> str:
    """Post a message as the given bot. `channel` is an alias from channels.json or a channel ID. Long text is split."""
    return _safe(d.post, bot, channel, text)


@mcp.tool()
def read_messages(channel: str, limit: int = 20, bot: str = DEFAULT_BOT) -> list[dict]:
    """Read the latest messages (oldest first, max 100) from a channel alias or ID."""
    return _safe(d.read, bot, channel, limit)


if __name__ == "__main__":
    mcp.run()
