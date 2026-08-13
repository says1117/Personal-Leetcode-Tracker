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

from dotenv import load_dotenv
load_dotenv()

import dsa_tracker as T

TOKEN = os.environ.get("DISCORD_BOT_TOKEN")

# Optional: restrict slash-command sync to one server for instant updates.
# Set DISCORD_GUILD_ID=123456789012345678 in .env
GUILD_ID = os.environ.get("DISCORD_GUILD_ID")

BLURPLE = 0x5865F2
GREEN = 0x57F287
DIFF_EMOJI = {"Easy": "🟢", "Medium": "🟡", "Hard": "🔴"}

TOPIC_ORDER = list(T.ROADMAP.keys())
TOPIC_FIRST_ID = {t: min(p["id"] for p in T.PROBLEMS if p["topic"] == t)
                  for t in TOPIC_ORDER}


intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)


def progress_bar(pct, width=20):
    filled = round(pct / 100 * width)
    return "█" * filled + "░" * (width - filled)


def find_problems(query):
    """Search PROBLEMS by exact LeetCode number or substring of the name."""
    q = query.strip().lower()
    if q.isdigit():
        exact = [p for p in T.PROBLEMS if str(p["num"]) == q]
        if exact:
            return exact
    return [p for p in T.PROBLEMS if q in p["name"].lower()]


def build_question_embed(p, details, solved):
    check = "✅ Solved" if p["slug"] in solved else "⬜ Not solved yet"
    e = discord.Embed(
        title=f"{DIFF_EMOJI[p['difficulty']]} LC {p['num']}. {p['name']}",
        color=GREEN if p["slug"] in solved else BLURPLE,
    )
    e.add_field(name="Topic", value=p["topic"], inline=True)
    e.add_field(name="Difficulty", value=p["difficulty"], inline=True)
    e.add_field(name="Status", value=check, inline=True)
    if details:
        if details["description"]:
            desc = details["description"]
            if len(desc) > 1024:
                desc = desc[:1023].rstrip() + "…"
            e.add_field(name="Description", value=desc, inline=False)
        meta = []
        if details["tags"]:
            meta.append(", ".join(details["tags"]))
        if details["acceptance"]:
            meta.append(f"Acceptance: {details['acceptance']}")
        if meta:
            e.add_field(name="Tags", value="  ·  ".join(meta), inline=False)
    else:
        e.add_field(name="Description",
                    value="_Couldn't fetch details right now (LeetCode unreachable)._",
                    inline=False)
    e.add_field(
        name="Links",
        value=f"[Solve on NeetCode →]({T.nc_url(p)})  ·  [LeetCode]({T.lc_url(p)})",
        inline=False,
    )
    e.set_footer(text=f"#{p['id']}/{len(T.PROBLEMS)} in the set  ·  {p['topic']}")
    return e


class QuestionView(discord.ui.View):
    """Prev/Next problem + Prev/Next topic buttons for browsing the set."""

    def __init__(self, problem_id, solved, owner_id):
        super().__init__(timeout=180)
        self.problem_id = problem_id
        self.solved = solved
        self.owner_id = owner_id
        self.message = None
        self._sync_buttons()

    def _sync_buttons(self):
        p = T.BY_ID[self.problem_id]
        ti = TOPIC_ORDER.index(p["topic"])
        self.prev_problem.disabled = self.problem_id <= 1
        self.next_problem.disabled = self.problem_id >= len(T.PROBLEMS)
        self.prev_topic.disabled = ti <= 0
        self.next_topic.disabled = ti >= len(TOPIC_ORDER) - 1

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "Run `/question` yourself to browse — this view belongs to someone else.",
                ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass

    async def _goto(self, interaction, new_id):
        self.problem_id = new_id
        self._sync_buttons()
        p = T.BY_ID[self.problem_id]
        details = T.fetch_question_details(p["slug"])
        e = build_question_embed(p, details, self.solved)
        await interaction.response.edit_message(embed=e, view=self)

    @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary, row=0)
    async def prev_problem(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._goto(interaction, self.problem_id - 1)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary, row=0)
    async def next_problem(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._goto(interaction, self.problem_id + 1)

    @discord.ui.button(label="⏮ Prev topic", style=discord.ButtonStyle.primary, row=1)
    async def prev_topic(self, interaction: discord.Interaction, button: discord.ui.Button):
        p = T.BY_ID[self.problem_id]
        ti = TOPIC_ORDER.index(p["topic"]) - 1
        await self._goto(interaction, TOPIC_FIRST_ID[TOPIC_ORDER[ti]])

    @discord.ui.button(label="Next topic ⏭", style=discord.ButtonStyle.primary, row=1)
    async def next_topic(self, interaction: discord.Interaction, button: discord.ui.Button):
        p = T.BY_ID[self.problem_id]
        ti = TOPIC_ORDER.index(p["topic"]) + 1
        await self._goto(interaction, TOPIC_FIRST_ID[TOPIC_ORDER[ti]])


class ResultPicker(discord.ui.Select):
    def __init__(self, matches, solved, owner_id):
        self.solved = solved
        self.owner_id = owner_id
        options = [
            discord.SelectOption(
                label=f"LC {p['num']}. {p['name']}"[:100],
                description=f"{p['topic']} · {p['difficulty']}"[:100],
                value=str(p["id"]),
                emoji="✅" if p["slug"] in solved else None,
            )
            for p in matches[:25]
        ]
        super().__init__(placeholder="Pick a problem…", options=options)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "Run `/question` yourself to pick — this menu belongs to someone else.",
                ephemeral=True)
            return
        p = T.BY_ID[int(self.values[0])]
        details = T.fetch_question_details(p["slug"])
        e = build_question_embed(p, details, self.solved)
        view = QuestionView(p["id"], self.solved, self.owner_id)
        await interaction.response.edit_message(embed=e, view=view)
        view.message = await interaction.original_response()


class ResultPickerView(discord.ui.View):
    def __init__(self, matches, solved, owner_id):
        super().__init__(timeout=120)
        self.add_item(ResultPicker(matches, solved, owner_id))


async def send_question_view(interaction, p, solved):
    details = T.fetch_question_details(p["slug"])
    e = build_question_embed(p, details, solved)
    view = QuestionView(p["id"], solved, interaction.user.id)
    view.message = await interaction.followup.send(embed=e, view=view)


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
    await interaction.response.defer()
    solved, _ = T.sync()
    count = max(1, min(count, 10))
    nxt = T.next_problems(count, solved)
    if not nxt:
        await interaction.followup.send(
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

    details = T.fetch_question_details(nxt[0]["slug"])
    if details:
        if details["description"]:
            desc = details["description"]
            if len(desc) > 900:
                desc = desc[:899].rstrip() + "…"
            e.add_field(name="About", value=desc, inline=False)
        meta = []
        if details["tags"]:
            meta.append(", ".join(details["tags"]))
        if details["acceptance"]:
            meta.append(f"Acceptance: {details['acceptance']}")
        if meta:
            e.add_field(name="Tags", value="  ·  ".join(meta), inline=False)

    topics = T.remaining_topics(solved)
    if topics:
        lines = []
        for i, t in enumerate(topics):
            marker = "▶" if i == 0 else "  "
            lines.append(f"{marker} {t['topic']} ({t['done']}/{t['total']})")
        e.add_field(name="Upcoming topics", value="\n".join(lines)[:1024], inline=False)

    await interaction.followup.send(embed=e)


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


@tree.command(name="search", description="Search problems by name or LeetCode number")
@app_commands.describe(query="Text to search for, e.g. 'sum' or '200'")
async def search_cmd(interaction: discord.Interaction, query: str):
    await interaction.response.defer()
    solved, _ = T.sync()
    hits = find_problems(query)
    if not hits:
        await interaction.followup.send(f"No problems match **{query}**.")
        return
    if len(hits) == 1:
        await send_question_view(interaction, hits[0], solved)
        return
    e = discord.Embed(title=f'Search: "{query}"', color=BLURPLE)
    lines = []
    for p in hits[:25]:
        check = "✅" if p["slug"] in solved else "⬜"
        lines.append(f"{check} {DIFF_EMOJI[p['difficulty']]} "
                      f"[LC {p['num']}. {p['name']}]({T.nc_url(p)})  ·  {p['topic']}")
    e.description = "\n".join(lines)
    if len(hits) > 25:
        e.set_footer(text=f"Showing 25 of {len(hits)} matches — refine your search")
    else:
        e.set_footer(text="Pick one below to see full details")
    await interaction.followup.send(embed=e, view=ResultPickerView(hits, solved, interaction.user.id))


@tree.command(name="question", description="Full details on one problem, with prev/next browsing")
@app_commands.describe(query="Problem name or LeetCode number, e.g. 'two sum' or '1'")
async def question_cmd(interaction: discord.Interaction, query: str):
    await interaction.response.defer()
    solved, _ = T.sync()
    hits = find_problems(query)
    if not hits:
        await interaction.followup.send(f"No problem matches **{query}**.")
        return
    if len(hits) > 1:
        e = discord.Embed(title=f'Multiple matches for "{query}"',
                          description="Pick one below.", color=BLURPLE)
        await interaction.followup.send(
            embed=e, view=ResultPickerView(hits, solved, interaction.user.id))
        return
    await send_question_view(interaction, hits[0], solved)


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
