# Discord bot setup

Slash commands: `/progress`, `/next [count]`, `/topic <name>`, `/list`, `/sync`.
Every problem links to **neetcode.io**. Progress is shared with the CLI
(`dsa_tracker.py`) via `progress.json`, and every command re-checks your GitHub
repo first, so finishing a problem there shows up automatically.

## Why a bot (not just a webhook)?

Discord **webhooks** are one-way — a program can only *post* messages into a
channel with them. To *type* `/progress` and get a reply, Discord requires a
**bot application** with registered slash commands. That's what `discord_bot.py`
is. (If you also want push announcements — e.g. "🎉 finished Two Sum" — a webhook
can be added on top; ask and I'll wire it in.)

## Steps

1. **Install the library**
   ```bash
   pip install -U -r requirements.txt
   ```

2. **Create the bot**
   - Go to https://discord.com/developers/applications → **New Application**.
   - Left sidebar → **Bot** → **Reset Token** → copy it.
   - Left sidebar → **Installation** (or **OAuth2 → URL Generator**):
     - Scopes: `bot`, `applications.commands`
     - Copy the generated URL, open it, and add the bot to your server.

3. **Give it the token** (never hardcode it)
   ```bash
   export DISCORD_BOT_TOKEN="paste-your-token-here"
   # optional: instant command updates in one server (right-click server → Copy Server ID;
   # you must enable Developer Mode in Discord settings first)
   export DISCORD_GUILD_ID="your-server-id"
   ```

4. **Run it**
   ```bash
   python3 discord_bot.py
   ```
   Keep this process running. With `DISCORD_GUILD_ID` set, the commands appear
   almost instantly; without it, global sync can take up to ~an hour the first time.

## Commands

| Command        | What you get                                                        |
|----------------|---------------------------------------------------------------------|
| `/progress`    | Progress bar, % complete, counts by difficulty, list of completed   |
| `/next [n]`    | Next `n` unsolved problems (default 1) with NeetCode.io links       |
| `/topic <t>`   | Every problem in a topic with ✅/⬜ status and links                  |
| `/list`        | Per-topic done/total summary                                        |
| `/sync`        | Force a GitHub re-check for newly solved problems                    |

## Keeping it always on (optional)

The bot only responds while `python3 discord_bot.py` is running. For 24/7 use,
run it on a small always-on host (a Raspberry Pi, a cheap VPS, or a free tier
like Railway/Fly.io) under a process manager (`systemd`, `pm2`, or `screen`/
`tmux`). Ask if you want a `systemd` unit or a Dockerfile.
