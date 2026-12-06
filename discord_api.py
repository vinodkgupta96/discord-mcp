"""Minimal Discord REST client for bots (Python standard library only).

Tokens: <BOT>_DISCORD_TOKEN, read from the environment or from an .env file
(path in DISCORD_ENV_FILE, default ./.env). Several bots can share one server,
each with its own token, e.g. SCOUT_DISCORD_TOKEN and EDITOR_DISCORD_TOKEN.

Channel aliases (optional): a JSON file {"channels": {"newsroom": "1234..."}}
(path in DISCORD_CHANNELS_FILE, default ./channels.json). Raw channel IDs always work.
Tokens are never printed or returned.
"""
import json, os, urllib.error, urllib.request

API = "https://discord.com/api/v10"
MAX_LEN = 1900  # Discord's limit is 2000 characters per message


class DiscordError(RuntimeError):
    pass


def _env_file():
    vals, path = {}, os.environ.get("DISCORD_ENV_FILE", ".env")
    if os.path.exists(path):
        with open(path) as f:
            for ln in f:
                ln = ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    k, v = ln.split("=", 1)
                    vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def _token(bot):
    key = f"{bot.upper()}_DISCORD_TOKEN"
    t = os.environ.get(key) or _env_file().get(key, "")
    if not t:
        raise DiscordError(f"No {key} in the environment or the .env file")
    return t


def _call(bot, method, path, body=None):
    req = urllib.request.Request(
        API + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bot {_token(bot)}", "Content-Type": "application/json",
                 "User-Agent": "discord-mcp (https://github.com/vinodkgupta96/discord-mcp, 0.1)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raise DiscordError(f"Discord API error {e.code}: {e.read().decode()[:300]}")


def _channel_id(channel):
    channel = str(channel).lstrip("#")
    if channel.isdigit():
        return channel
    path = os.environ.get("DISCORD_CHANNELS_FILE", "channels.json")
    cid = json.load(open(path)).get("channels", {}).get(channel) if os.path.exists(path) else None
    if not cid:
        raise DiscordError(f"Unknown channel '{channel}': add it to {path} or pass the channel ID")
    return cid


def list_channels(bot):
    out = []
    for g in _call(bot, "GET", "/users/@me/guilds"):
        for c in _call(bot, "GET", f"/guilds/{g['id']}/channels"):
            if c["type"] == 0:  # text channels
                out.append({"server": g["name"], "channel": c["name"], "id": c["id"]})
    return out


def post(bot, channel, text):
    cid = _channel_id(channel)
    parts = [text[k:k + MAX_LEN] for k in range(0, len(text), MAX_LEN)] or [""]
    for p in parts:
        _call(bot, "POST", f"/channels/{cid}/messages", {"content": p})
    return f"posted {len(parts)} message(s) to {channel} as {bot}"


def read(bot, channel, limit=20):
    limit = max(1, min(int(limit), 100))
    msgs = _call(bot, "GET", f"/channels/{_channel_id(channel)}/messages?limit={limit}")
    return [{"time": m["timestamp"][:16], "author": m["author"]["username"], "text": m["content"]}
            for m in reversed(msgs)]
