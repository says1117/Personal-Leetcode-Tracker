#!/usr/bin/env python3
"""
Discord bot for the DSA Tracker (The Pareto Problem Set).

Slash commands:
    /progress   -> % complete + how many done, by difficulty, + completed list
    /next [n]   -> the next n problem(s) to do, with NeetCode.io links
    /topic <t>  -> status of a whole topic
    /list       -> per-topic progress summary
    /sync       -> re-check your GitHub repo now for newly solved problems

It reads the same roadmap + progress.json as dsa_tracker.py, and links every
problem to neetcode.io (where you solve them).

--- Setup (one time) -------------------------------------------------------
1. pip install -U discord.py
2. Create a bot at https://discord.com/developers/applications
     - New Application -> Bot -> Reset Token -> copy the token
     - Installation / OAuth2: scopes  bot  applications.commands
     - Invite it to your server with that URL
3. Put the token in your environment (do NOT hardcode it):
     export DISCORD_BOT_TOKEN="your-token-here"
4. Run:  python3 discord_bot.py
   Slash commands appear in your server within a minute.
---------------------------------------------------------------------------
"""
import os
import sys

try:
    import discord
    from discord import app_commands
except ImportError:
    sys.exit("Missing dependency. Run:  pip install -U discord.py")

import dsa_tracker as T

TOKEN = os.environ.get("DISCORD_BOT_TOKEN")

# Optional: restrict slash-command sync to one server for instant updates.
# export DISCORD_GUILD_ID=123456789012345678
GUILD_ID = os.environ.get("DISCORD_GUILD_ID")

BLURPLE = 0x5865F2
GREEN = 0x57F287
DIFF_EMOJI = {"Easy": "🟢", "Medium": "🟡", "Hard": "🔴"}


intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)


def progress_bar(pct, width=20):
    filled = round(pct / 100 * width)
    return "█" * filled + "░" * (width - filled)


@client.event
async def on_ready():
    if GUILD_ID:
        guild = discord.Object(id=int(GUILD_ID))
        tree.copy_global_to(guild=guild)
        await tree.sync(guild=guild)
    else:
        await tree.sync()
    print(f"Logged in as {client.user}. Commands synced.")


@tree.command(name="progress", description="Your completion % and finished problems")
async def progress(interaction: discord.Interaction):
    solved, newly = T.sync()              # auto-check GitHub first
    d = T.progress_data(solved)
    bar = progress_bar(d["pct"])
    e = discord.Embed(
        title="The Pareto Problem Set — Progress",
        description=f"`{bar}`  **{d['done']}/{d['total']}**  ({d['pct']:.0f}%)",
        color=GREEN if d["done"] == d["total"] else BLURPLE,
    )
    diff_line = "  ".join(
        f"{DIFF_EMOJI[k]} {v[0]}/{v[1]}" for k, v in d["by_diff"].items() if v[1]
    )
    e.add_field(name="By difficulty", value=diff_line, inline=False)

    if d["completed"]:
        # Discord field values cap at 1024 chars; chunk the completed list.
        names = [f"✅ LC {p['num']}. {p['name']}" for p in d["completed"]]
        chunk, first = "", True
        for line in names:
            if len(chunk) + len(line) + 1 > 1000:
                e.add_field(name="Completed" if first else "…", value=chunk, inline=False)
                chunk, first = "", False
            chunk += line + "\n"
        if chunk:
            e.add_field(name="Completed" if first else "…", value=chunk, inline=False)
    else:
        e.add_field(name="Completed", value="Nothing yet — run `/next`!", inline=False)

    if newly:
        e.set_footer(text=f"Just synced {len(newly)} new from GitHub 🎉")
    await interaction.response.send_message(embed=e)


@tree.command(name="next", description="Your next problem(s) to solve, on NeetCode")
@app_commands.describe(count="How many upcoming problems to show (default 1)")
async def next_cmd(interaction: discord.Interaction, count: int = 1):
    solved, _ = T.sync()
    count = max(1, min(count, 10))
    nxt = T.next_problems(count, solved)
    if not nxt:
        await interaction.response.send_message(
            "🎉 You've finished all 49 problems in the set!")
        return
    topic = nxt[0]["topic"]
    e = discord.Embed(
        title=f"Next up — {topic}",
        color=BLURPLE,
    )
    for p in nxt:
        e.add_field(
            name=f"{DIFF_EMOJI[p['difficulty']]} LC {p['num']}. {p['name']}",
            value=f"[Solve on NeetCode →]({T.nc_url(p)})  ·  "
                  f"[LeetCode]({T.lc_url(p)})",
            inline=False,
        )
    await interaction.response.send_message(embed=e)


@tree.command(name="topic", description="Status of a whole topic")
@app_commands.describe(name="Topic name (e.g. trees, graphs, stack)")
async def topic_cmd(interaction: discord.Interaction, name: str):
    solved, _ = T.sync()
    matches = [t for t in T.ROADMAP if name.lower() in t.lower()]
    if not matches:
        opts = ", ".join(T.ROADMAP.keys())
        await interaction.response.send_message(
            f"No topic matches **{name}**.\nTopics: {opts}", ephemeral=True)
        return
    e = discord.Embed(color=BLURPLE)
    for t in matches:
        rows = []
        for p in T.PROBLEMS:
            if p["topic"] == t:
                check = "✅" if p["slug"] in solved else "⬜"
                rows.append(f"{check} {DIFF_EMOJI[p['difficulty']]} "
                            f"[LC {p['num']}. {p['name']}]({T.nc_url(p)})")
        done = sum(1 for p in T.PROBLEMS
                   if p["topic"] == t and p["slug"] in solved)
        tot = sum(1 for p in T.PROBLEMS if p["topic"] == t)
        e.add_field(name=f"{t}  ({done}/{tot})",
                    value="\n".join(rows)[:1024], inline=False)
    await interaction.response.send_message(embed=e)


@tree.command(name="list", description="Per-topic progress summary")
async def list_cmd(interaction: discord.Interaction):
    solved, _ = T.sync()
    lines = []
    for t in T.ROADMAP:
        done = sum(1 for p in T.PROBLEMS
                   if p["topic"] == t and p["slug"] in solved)
        tot = sum(1 for p in T.PROBLEMS if p["topic"] == t)
        tick = "✅" if done == tot else "  "
        lines.append(f"{tick} **{t}** — {done}/{tot}")
    d = T.progress_data(solved)
    e = discord.Embed(
        title="Roadmap by topic",
        description="\n".join(lines),
        color=BLURPLE,
    )
    e.set_footer(text=f"{d['done']}/{d['total']} total ({d['pct']:.0f}%)")
    await interaction.response.send_message(embed=e)


@tree.command(name="sync", description="Re-check GitHub for newly solved problems")
async def sync_cmd(interaction: discord.Interaction):
    solved, newly = T.sync()
    if newly:
        added = "\n".join(
            f"✅ LC {p['num']}. {p['name']}"
            for p in T.PROBLEMS if p["slug"] in newly)
        e = discord.Embed(title=f"Synced {len(newly)} new from GitHub",
                          description=added, color=GREEN)
    else:
        e = discord.Embed(title="Already up to date",
                          description="No new solves found in the list.",
                          color=BLURPLE)
    await interaction.response.send_message(embed=e)


def main():
    if not TOKEN:
        sys.exit("Set DISCORD_BOT_TOKEN in your environment first "
                 "(see setup notes at the top of this file).")
    client.run(TOKEN)


if __name__ == "__main__":
    main()
