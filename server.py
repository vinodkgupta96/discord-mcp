#!/usr/bin/env python3
"""discord-mcp: a small MCP server that lets AI agents post and read in Discord as your own bots.

Zero dependencies: speaks the MCP stdio protocol (newline-delimited JSON-RPC 2.0) with the
Python standard library only, so it runs on any Python 3.8+, including macOS's built-in python3.

Run: python3 server.py   (your MCP client starts it; logs go to stderr, protocol to stdout)
Tools: list_channels, post_message, read_messages. Each takes `bot`, which selects <BOT>_DISCORD_TOKEN.
"""
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import discord_api as d  # noqa: E402

SERVER_INFO = {"name": "discord", "version": "0.2.0"}
DEFAULT_PROTOCOL = "2025-06-18"
DEFAULT_BOT = os.environ.get("DISCORD_DEFAULT_BOT", "bot")

_BOT = {"type": "string", "description": "Bot name; selects <BOT>_DISCORD_TOKEN", "default": DEFAULT_BOT}
_CHANNEL = {"type": "string", "description": "Channel alias from channels.json, or a channel ID"}

TOOLS = [
    {"name": "list_channels",
     "description": "List the servers and text channels this bot can see, with their IDs.",
     "inputSchema": {"type": "object", "properties": {"bot": _BOT}}},
    {"name": "post_message",
     "description": "Post a message as the given bot. Long text is split into several messages.",
     "inputSchema": {"type": "object", "properties": {"channel": _CHANNEL, "text": {"type": "string"}, "bot": _BOT},
                     "required": ["channel", "text"]}},
    {"name": "read_messages",
     "description": "Read the latest messages (oldest first, max 100) from a channel.",
     "inputSchema": {"type": "object", "properties": {"channel": _CHANNEL,
                                                      "limit": {"type": "integer", "default": 20}, "bot": _BOT},
                     "required": ["channel"]}},
]


def _run_tool(name, a):
    bot = a.get("bot") or DEFAULT_BOT
    if name == "list_channels":
        return d.list_channels(bot)
    if name == "post_message":
        return d.post(bot, a["channel"], a["text"])
    if name == "read_messages":
        return d.read(bot, a["channel"], a.get("limit", 20))
    raise d.DiscordError("Unknown tool: " + str(name))


def _handle(msg):
    """Return a JSON-RPC response dict, or None for notifications."""
    method, mid, params = msg.get("method"), msg.get("id"), msg.get("params") or {}
    if mid is None:  # notification (e.g. notifications/initialized): no reply
        return None
    if method == "initialize":
        result = {"protocolVersion": params.get("protocolVersion") or DEFAULT_PROTOCOL,
                  "capabilities": {"tools": {}}, "serverInfo": SERVER_INFO}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            out = _run_tool(params.get("name"), params.get("arguments") or {})
            text = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
            result = {"content": [{"type": "text", "text": text}], "isError": False}
        except (d.DiscordError, OSError, ValueError, KeyError) as e:
            result = {"content": [{"type": "text", "text": "Error: " + str(e)}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "Method not found: " + str(method)}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            try:
                resp = _handle(msg)
            except Exception:  # never crash the server on one bad request
                traceback.print_exc(file=sys.stderr)
                resp = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": "Internal error"}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
