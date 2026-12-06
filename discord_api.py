"""Minimal Discord REST client for bots (Python standard library only).

Tokens: <BOT>_DISCORD_TOKEN, read from the environment or from an .env file:
DISCORD_ENV_FILE if set, else ./.env (where the client starts), else .env next to this file.
Several bots can share one server, each with its own token, e.g. SCOUT_DISCORD_TOKEN.

Channel aliases (optional): {"channels": {"newsroom": "1234..."}} in DISCORD_CHANNELS_FILE,
else ./channels.json, else channels.json next to this file. Raw channel IDs always work.
Tokens are never printed or returned.
"""
import json
import os
import urllib.error
import urllib.request

API = "https://discord.com/api/v10"
MAX_LEN = 1900  # Discord's limit is 2000 characters per message
HERE = os.path.dirname(os.path.abspath(__file__))


class DiscordError(RuntimeError):
    pass


def _find(var, name):
    """Path from env var, else ./name, else name next to this file; None if none exists."""
    for p in (os.environ.get(var), name, os.path.join(HERE, name)):
        if p and os.path.exists(os.path.expanduser(p)):
            return os.path.expanduser(p)
    return None


def _env_file():
    vals, path = {}, _find("DISCORD_ENV_FILE", ".env")
    if path:
        with open(path) as f:
            for ln in f:
                ln = ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    k, v = ln.split("=", 1)
                    vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def _token(bot):
    key = bot.upper() + "_DISCORD_TOKEN"
    t = os.environ.get(key) or _env_file().get(key, "")
    if not t:
        raise DiscordError("No " + key + " in the environment or a .env file (set DISCORD_ENV_FILE)")
    return t


def _call(bot, method, path, body=None):
    req = urllib.request.Request(
        API + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bot " + _token(bot), "Content-Type": "application/json",
                 "User-Agent": "discord-mcp (https://github.com/vinodkgupta96/discord-mcp, 0.2)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raise DiscordError("Discord API error %s: %s" % (e.code, e.read().decode()[:300]))
    except urllib.error.URLError as e:
        raise DiscordError("Could not reach Discord: %s" % e.reason)


def _channel_id(channel):
    channel = str(channel).lstrip("#")
    if channel.isdigit():
        return channel
    path = _find("DISCORD_CHANNELS_FILE", "channels.json")
    cid = json.load(open(path)).get("channels", {}).get(channel) if path else None
    if not cid:
        raise DiscordError("Unknown channel '%s': add it to channels.json (set DISCORD_CHANNELS_FILE) "
                           "or pass the channel ID" % channel)
    return cid


def list_channels(bot):
    out = []
    for g in _call(bot, "GET", "/users/@me/guilds"):
        for c in _call(bot, "GET", "/guilds/%s/channels" % g["id"]):
            if c["type"] == 0:  # text channels
                out.append({"server": g["name"], "channel": c["name"], "id": c["id"]})
    return out


def post(bot, channel, text):
    cid = _channel_id(channel)
    parts = [text[k:k + MAX_LEN] for k in range(0, len(text), MAX_LEN)] or [""]
    for p in parts:
        _call(bot, "POST", "/channels/%s/messages" % cid, {"content": p})
    return "posted %d message(s) to %s as %s" % (len(parts), channel, bot)


def read(bot, channel, limit=20):
    limit = max(1, min(int(limit), 100))
    msgs = _call(bot, "GET", "/channels/%s/messages?limit=%d" % (_channel_id(channel), limit))
    return [{"time": m["timestamp"][:16], "author": m["author"]["username"], "text": m["content"]}
            for m in reversed(msgs)]
