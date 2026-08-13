#!/usr/bin/env python3
"""
DSA Tracker — study-order tracker for "The Pareto Problem Set" (49 questions).

Source list:  https://leetcode.com/problem-list/2yvx2ha6/   (by veganaiZe)
You solve these on NeetCode; this tracks WHAT to do NEXT, in order.

It knows the set in learning order (topic by topic, easy -> hard), remembers
what you've already solved, and always tells you the next thing to tackle.
On every run it re-checks your GitHub repo and auto-marks any newly solved
problem that's in the list (pass --no-sync to skip).

Usage:
    python3 dsa_tracker.py                 # or: next  -> your next problems
    python3 dsa_tracker.py next [N]        # next N unsolved (default 8)
    python3 dsa_tracker.py sync            # re-check GitHub now (loud)
    python3 dsa_tracker.py done <id ...>   # mark problem id(s) solved
    python3 dsa_tracker.py undone <id ...> # unmark
    python3 dsa_tracker.py find <text>     # search by name
    python3 dsa_tracker.py topic <name>    # show a whole topic's status
    python3 dsa_tracker.py list            # show the whole set
    python3 dsa_tracker.py stats           # progress summary

Progress is saved next to this file in progress.json.
"""
import difflib
import html as html_lib
import json
import os
import re
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRESS_FILE = os.path.join(HERE, "progress.json")
LC = "https://leetcode.com/problems/"
NC = "https://neetcode.io/problems/"
NEETCODE = "https://neetcode.io/practice"
GRAPHQL_URL = "https://leetcode.com/graphql"

# leetcode-slug -> neetcode.io problem slug (from NeetCode's own dataset).
NC_SLUG = {
    "contains-duplicate": "duplicate-integer",
    "valid-anagram": "is-anagram",
    "two-sum": "two-integer-sum",
    "group-anagrams": "anagram-groups",
    "top-k-frequent-elements": "top-k-elements-in-list",
    "valid-sudoku": "valid-sudoku",
    "product-of-array-except-self": "products-of-array-discluding-self",
    "longest-consecutive-sequence": "longest-consecutive-sequence",
    "valid-palindrome": "is-palindrome",
    "two-sum-ii-input-array-is-sorted": "two-integer-sum-ii",
    "3sum": "three-integer-sum",
    "container-with-most-water": "max-water-container",
    "best-time-to-buy-and-sell-stock": "buy-and-sell-crypto",
    "longest-substring-without-repeating-characters": "longest-substring-without-duplicates",
    "longest-repeating-character-replacement": "longest-repeating-substring-with-replacement",
    "valid-parentheses": "validate-parentheses",
    "min-stack": "minimum-stack",
    "daily-temperatures": "daily-temperatures",
    "binary-search": "binary-search",
    "find-minimum-in-rotated-sorted-array": "find-minimum-in-rotated-sorted-array",
    "search-in-rotated-sorted-array": "find-target-in-rotated-sorted-array",
    "reverse-linked-list": "reverse-a-linked-list",
    "merge-two-sorted-lists": "merge-two-sorted-linked-lists",
    "linked-list-cycle": "linked-list-cycle-detection",
    "reorder-list": "reorder-linked-list",
    "remove-nth-node-from-end-of-list": "remove-node-from-end-of-linked-list",
    "lru-cache": "lru-cache",
    "invert-binary-tree": "invert-a-binary-tree",
    "maximum-depth-of-binary-tree": "depth-of-binary-tree",
    "diameter-of-binary-tree": "binary-tree-diameter",
    "balanced-binary-tree": "balanced-binary-tree",
    "same-tree": "same-binary-tree",
    "subtree-of-another-tree": "subtree-of-a-binary-tree",
    "lowest-common-ancestor-of-a-binary-search-tree": "lowest-common-ancestor-in-binary-search-tree",
    "binary-tree-level-order-traversal": "level-order-traversal-of-binary-tree",
    "binary-tree-right-side-view": "binary-tree-right-side-view",
    "count-good-nodes-in-binary-tree": "count-good-nodes-in-binary-tree",
    "validate-binary-search-tree": "valid-binary-search-tree",
    "kth-smallest-element-in-a-bst": "kth-smallest-integer-in-bst",
    "kth-largest-element-in-a-stream": "kth-largest-integer-in-a-stream",
    "last-stone-weight": "last-stone-weight",
    "kth-largest-element-in-an-array": "kth-largest-element-in-an-array",
    "number-of-islands": "count-number-of-islands",
    "max-area-of-island": "max-area-of-island",
    "clone-graph": "clone-graph",
    "pacific-atlantic-water-flow": "pacific-atlantic-water-flow",
    "surrounded-regions": "surrounded-regions",
    "course-schedule": "course-schedule",
    "course-schedule-ii": "course-schedule-ii",
}

# Your submissions repo — auto-synced on every run.
REPO_TREE_URL = ("https://api.github.com/repos/says1117/"
                 "neetcode-submissions/git/trees/main?recursive=1")
REPO_PREFIX = "Data Structures & Algorithms/"

E, M, H = "Easy", "Medium", "Hard"

# (leetcode #, name, difficulty, leetcode-slug) — grouped by topic, in set order.
ROADMAP = {
    "Arrays & Hashing": [
        (217, "Contains Duplicate", E, "contains-duplicate"),
        (242, "Valid Anagram", E, "valid-anagram"),
        (1, "Two Sum", E, "two-sum"),
        (49, "Group Anagrams", M, "group-anagrams"),
        (347, "Top K Frequent Elements", M, "top-k-frequent-elements"),
        (36, "Valid Sudoku", M, "valid-sudoku"),
        (238, "Product of Array Except Self", M, "product-of-array-except-self"),
        (128, "Longest Consecutive Sequence", M, "longest-consecutive-sequence"),
    ],
    "Two Pointers": [
        (125, "Valid Palindrome", E, "valid-palindrome"),
        (167, "Two Sum II", M, "two-sum-ii-input-array-is-sorted"),
        (15, "3Sum", M, "3sum"),
        (11, "Container With Most Water", M, "container-with-most-water"),
    ],
    "Sliding Window": [
        (121, "Best Time to Buy and Sell Stock", E, "best-time-to-buy-and-sell-stock"),
        (3, "Longest Substring Without Repeating Characters", M, "longest-substring-without-repeating-characters"),
        (424, "Longest Repeating Character Replacement", M, "longest-repeating-character-replacement"),
    ],
    "Stack": [
        (20, "Valid Parentheses", E, "valid-parentheses"),
        (155, "Min Stack", M, "min-stack"),
        (739, "Daily Temperatures", M, "daily-temperatures"),
    ],
    "Binary Search": [
        (704, "Binary Search", E, "binary-search"),
        (153, "Find Minimum in Rotated Sorted Array", M, "find-minimum-in-rotated-sorted-array"),
        (33, "Search in Rotated Sorted Array", M, "search-in-rotated-sorted-array"),
    ],
    "Linked List": [
        (206, "Reverse Linked List", E, "reverse-linked-list"),
        (21, "Merge Two Sorted Lists", E, "merge-two-sorted-lists"),
        (141, "Linked List Cycle", E, "linked-list-cycle"),
        (143, "Reorder List", M, "reorder-list"),
        (19, "Remove Nth Node From End of List", M, "remove-nth-node-from-end-of-list"),
        (146, "LRU Cache", M, "lru-cache"),
    ],
    "Trees": [
        (226, "Invert Binary Tree", E, "invert-binary-tree"),
        (104, "Maximum Depth of Binary Tree", E, "maximum-depth-of-binary-tree"),
        (543, "Diameter of Binary Tree", E, "diameter-of-binary-tree"),
        (110, "Balanced Binary Tree", E, "balanced-binary-tree"),
        (100, "Same Tree", E, "same-tree"),
        (572, "Subtree of Another Tree", E, "subtree-of-another-tree"),
        (235, "Lowest Common Ancestor of a BST", M, "lowest-common-ancestor-of-a-binary-search-tree"),
        (102, "Binary Tree Level Order Traversal", M, "binary-tree-level-order-traversal"),
        (199, "Binary Tree Right Side View", M, "binary-tree-right-side-view"),
        (1448, "Count Good Nodes in Binary Tree", M, "count-good-nodes-in-binary-tree"),
        (98, "Validate Binary Search Tree", M, "validate-binary-search-tree"),
        (230, "Kth Smallest Element in a BST", M, "kth-smallest-element-in-a-bst"),
    ],
    "Heap / Priority Queue": [
        (703, "Kth Largest Element in a Stream", E, "kth-largest-element-in-a-stream"),
        (1046, "Last Stone Weight", E, "last-stone-weight"),
        (215, "Kth Largest Element in an Array", M, "kth-largest-element-in-an-array"),
    ],
    "Graphs": [
        (200, "Number of Islands", M, "number-of-islands"),
        (695, "Max Area of Island", M, "max-area-of-island"),
        (133, "Clone Graph", M, "clone-graph"),
        (417, "Pacific Atlantic Water Flow", M, "pacific-atlantic-water-flow"),
        (130, "Surrounded Regions", M, "surrounded-regions"),
        (207, "Course Schedule", M, "course-schedule"),
        (210, "Course Schedule II", M, "course-schedule-ii"),
    ],
}

# Detected as already solved in your neetcode-submissions repo (matched by slug).
SOLVED_FROM_REPO = {
    "valid-sudoku", "product-of-array-except-self", "longest-consecutive-sequence",
    "top-k-frequent-elements", "valid-palindrome", "two-sum-ii-input-array-is-sorted",
    "3sum", "container-with-most-water", "valid-parentheses",
    "find-minimum-in-rotated-sorted-array", "number-of-islands", "max-area-of-island",
}


# Repo folders use NeetCode titles, which differ from LeetCode's. Map every
# list problem to the names it might appear as in your repo (LeetCode + NeetCode
# variants). Matching is done on a normalized (lowercase, alphanumeric) form.
ALIASES = {
    "contains-duplicate": ["Contains Duplicate", "Duplicate Integer"],
    "valid-anagram": ["Valid Anagram", "Is Anagram"],
    "two-sum": ["Two Sum", "Two Integer Sum"],
    "group-anagrams": ["Group Anagrams", "Anagram Groups"],
    "top-k-frequent-elements": ["Top K Frequent Elements", "Top K Elements in List"],
    "valid-sudoku": ["Valid Sudoku"],
    "product-of-array-except-self": ["Product of Array Except Self",
                                     "Products of Array Excluding Self",
                                     "Products of Array Discluding Self"],
    "longest-consecutive-sequence": ["Longest Consecutive Sequence"],
    "valid-palindrome": ["Valid Palindrome", "Is Palindrome"],
    "two-sum-ii-input-array-is-sorted": ["Two Sum II", "Two Integer Sum II",
                                         "Two Sum II Input Array Is Sorted"],
    "3sum": ["3Sum", "Three Integer Sum"],
    "container-with-most-water": ["Container With Most Water", "Max Water Container"],
    "best-time-to-buy-and-sell-stock": ["Best Time to Buy and Sell Stock",
                                        "Buy and Sell Crypto"],
    "longest-substring-without-repeating-characters":
        ["Longest Substring Without Repeating Characters",
         "Longest Substring Without Duplicates"],
    "longest-repeating-character-replacement":
        ["Longest Repeating Character Replacement",
         "Longest Repeating Substring With Replacement"],
    "valid-parentheses": ["Valid Parentheses", "Validate Parentheses"],
    "min-stack": ["Min Stack", "Minimum Stack"],
    "daily-temperatures": ["Daily Temperatures"],
    "binary-search": ["Binary Search"],
    "find-minimum-in-rotated-sorted-array":
        ["Find Minimum in Rotated Sorted Array"],
    "search-in-rotated-sorted-array": ["Search in Rotated Sorted Array",
                                       "Find Target in Rotated Sorted Array"],
    "reverse-linked-list": ["Reverse Linked List", "Reverse a Linked List"],
    "merge-two-sorted-lists": ["Merge Two Sorted Lists",
                               "Merge Two Sorted Linked Lists"],
    "linked-list-cycle": ["Linked List Cycle", "Linked List Cycle Detection"],
    "reorder-list": ["Reorder List", "Reorder Linked List"],
    "remove-nth-node-from-end-of-list": ["Remove Nth Node From End of List",
                                         "Remove Node From End of Linked List"],
    "lru-cache": ["LRU Cache", "Design LRU Cache"],
    "invert-binary-tree": ["Invert Binary Tree", "Invert a Binary Tree"],
    "maximum-depth-of-binary-tree": ["Maximum Depth of Binary Tree",
                                     "Depth of Binary Tree"],
    "diameter-of-binary-tree": ["Diameter of Binary Tree", "Binary Tree Diameter"],
    "balanced-binary-tree": ["Balanced Binary Tree"],
    "same-tree": ["Same Tree", "Same Binary Tree"],
    "subtree-of-another-tree": ["Subtree of Another Tree",
                                "Subtree of a Binary Tree"],
    "lowest-common-ancestor-of-a-binary-search-tree":
        ["Lowest Common Ancestor of a BST",
         "Lowest Common Ancestor in Binary Search Tree"],
    "binary-tree-level-order-traversal":
        ["Binary Tree Level Order Traversal",
         "Level Order Traversal of Binary Tree"],
    "binary-tree-right-side-view": ["Binary Tree Right Side View"],
    "count-good-nodes-in-binary-tree": ["Count Good Nodes in Binary Tree"],
    "validate-binary-search-tree": ["Validate Binary Search Tree",
                                    "Valid Binary Search Tree"],
    "kth-smallest-element-in-a-bst": ["Kth Smallest Element in a BST",
                                      "Kth Smallest Integer in BST"],
    "kth-largest-element-in-a-stream": ["Kth Largest Element in a Stream",
                                        "Kth Largest Integer in a Stream"],
    "last-stone-weight": ["Last Stone Weight"],
    "kth-largest-element-in-an-array": ["Kth Largest Element in an Array",
                                        "Kth Largest Element in Array"],
    "number-of-islands": ["Number of Islands", "Count Number of Islands"],
    "max-area-of-island": ["Max Area of Island"],
    "clone-graph": ["Clone Graph"],
    "pacific-atlantic-water-flow": ["Pacific Atlantic Water Flow"],
    "surrounded-regions": ["Surrounded Regions"],
    "course-schedule": ["Course Schedule"],
    "course-schedule-ii": ["Course Schedule II", "Course Schedule 2"],
}


def norm(s):
    """Lowercase, keep only alphanumerics — for tolerant name matching."""
    return re.sub(r"[^a-z0-9]", "", s.lower())


# normalized-name -> slug, built once from ALIASES.
NAME_TO_SLUG = {norm(name): slug
                for slug, names in ALIASES.items() for name in names}


def resolve_folder(folder):
    """Map a repo folder name to a list slug (exact alias, then fuzzy)."""
    key = norm(folder)
    if key in NAME_TO_SLUG:
        return NAME_TO_SLUG[key]
    match = difflib.get_close_matches(key, NAME_TO_SLUG.keys(), n=1, cutoff=0.9)
    return NAME_TO_SLUG[match[0]] if match else None


def sync_from_github(solved, quiet=False):
    """Fetch the repo, mark any in-list problems found there. Best-effort."""
    req = urllib.request.Request(REPO_TREE_URL,
                                 headers={"User-Agent": "dsa-tracker"})
    try:
        with urllib.request.urlopen(req, timeout=6) as r:
            tree = json.load(r).get("tree", [])
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
        if not quiet:
            print(f"  {C.DIM}(GitHub sync skipped: {e}){C.END}")
        return set()

    folders = set()
    for entry in tree:
        path = entry.get("path", "")
        if path.startswith(REPO_PREFIX):
            rest = path[len(REPO_PREFIX):]
            folders.add(rest.split("/")[0])

    newly = set()
    for folder in folders:
        slug = resolve_folder(folder)
        if slug and slug in ALL_SLUGS and slug not in solved:
            solved.add(slug)
            newly.add(slug)
    if newly:
        save_solved(solved)
    return newly


def build_problems():
    """Flatten roadmap into an ordered list with stable step ids (1..49)."""
    problems = []
    pid = 0
    for topic, items in ROADMAP.items():
        for num, name, diff, slug in items:
            pid += 1
            problems.append({
                "id": pid, "topic": topic, "num": num, "name": name,
                "difficulty": diff, "slug": slug,
            })
    return problems


PROBLEMS = build_problems()
BY_ID = {p["id"]: p for p in PROBLEMS}
ALL_SLUGS = {p["slug"] for p in PROBLEMS}


def load_solved():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE) as f:
            return set(json.load(f).get("solved_slugs", []))
    solved = set(SOLVED_FROM_REPO)  # first run: seed from repo detection
    save_solved(solved)
    return solved


def save_solved(solved):
    with open(PROGRESS_FILE, "w") as f:
        json.dump({"solved_slugs": sorted(solved)}, f, indent=2)


# ---- pretty printing -------------------------------------------------------
class C:
    G = "\033[92m"; Y = "\033[93m"; R = "\033[91m"; B = "\033[94m"
    DIM = "\033[2m"; BOLD = "\033[1m"; END = "\033[0m"


DIFF_COLOR = {E: C.G, M: C.Y, H: C.R}


def mark(slug, solved):
    return f"{C.G}✓{C.END}" if slug in solved else " "


def fmt(p, solved):
    d = DIFF_COLOR[p["difficulty"]]
    name = f"LC {p['num']}. {p['name']}"
    if p["slug"] in solved:
        name = f"{C.DIM}{name}{C.END}"
    return (f"  [{mark(p['slug'], solved)}] "
            f"{C.DIM}#{p['id']:>2}{C.END}  "
            f"{d}{p['difficulty']:<6}{C.END}  {name}")


def nc_url(p):
    return f"{NC}{NC_SLUG.get(p['slug'], p['slug'])}"


def lc_url(p):
    return f"{LC}{p['slug']}/"


def url(p):  # CLI default link -> NeetCode (that's where you solve)
    return nc_url(p)


# ---- public data API (used by the Discord bot) -----------------------------
def sync(solved=None):
    """Re-check GitHub; returns (solved_set, newly_slugs)."""
    if solved is None:
        solved = load_solved()
    newly = sync_from_github(solved, quiet=True)
    return solved, newly


def progress_data(solved=None):
    if solved is None:
        solved = load_solved()
    total = len(PROBLEMS)
    done = [p for p in PROBLEMS if p["slug"] in solved]
    by_diff = {E: [0, 0], M: [0, 0], H: [0, 0]}
    for p in PROBLEMS:
        by_diff[p["difficulty"]][1] += 1
        if p["slug"] in solved:
            by_diff[p["difficulty"]][0] += 1
    return {
        "done": len(done), "total": total,
        "pct": len(done) / total * 100 if total else 0,
        "by_diff": by_diff, "completed": done,
    }


def next_problems(n=1, solved=None):
    if solved is None:
        solved = load_solved()
    return [p for p in PROBLEMS if p["slug"] not in solved][:max(1, n)]


def remaining_topics(solved=None):
    """Topics in roadmap order that still have unsolved problems, with counts."""
    if solved is None:
        solved = load_solved()
    out = []
    for t in ROADMAP:
        tot = sum(1 for p in PROBLEMS if p["topic"] == t)
        done = sum(1 for p in PROBLEMS if p["topic"] == t and p["slug"] in solved)
        if done < tot:
            out.append({"topic": t, "done": done, "total": tot})
    return out


def _html_to_text(content):
    """Strip a LeetCode question's HTML content down to plain description text."""
    content = content.split('<strong class="example">')[0]  # drop worked examples
    content = re.sub(r"<sup>(.*?)</sup>", r"^\1", content)
    content = re.sub(r"<br\s*/?>", "\n", content)
    content = re.sub(r"</(p|li|div)>", "\n", content)
    content = re.sub(r"<[^>]+>", "", content)
    content = html_lib.unescape(content).replace("\xa0", " ")
    content = re.sub(r"[ \t]+", " ", content)
    content = re.sub(r"\n[ \t]*\n+", "\n\n", content)
    return content.strip()


def fetch_question_details(slug):
    """Best-effort fetch of a problem's description/tags/acceptance from LeetCode.
    Returns None if the network call fails (e.g. offline)."""
    payload = {
        "query": "query questionData($titleSlug: String!) { question(titleSlug: $titleSlug) "
                 "{ content topicTags { name } stats } }",
        "variables": {"titleSlug": slug},
    }
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "dsa-tracker"},
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as r:
            q = json.load(r)["data"]["question"]
        stats = json.loads(q.get("stats") or "{}")
        return {
            "description": _html_to_text(q.get("content") or ""),
            "tags": [t["name"] for t in q.get("topicTags", [])],
            "acceptance": stats.get("acRate"),
        }
    except (urllib.error.URLError, TimeoutError, ValueError, OSError,
            KeyError, TypeError):
        return None


# ---- commands --------------------------------------------------------------
def cmd_next(solved, args):
    n = int(args[0]) if args and args[0].isdigit() else 8
    remaining = [p for p in PROBLEMS if p["slug"] not in solved]
    if not remaining:
        print(f"\n{C.G}{C.BOLD}🎉 All 49 done. You've finished the set.{C.END}\n")
        return
    nxt = remaining[:n]
    topic = nxt[0]["topic"]
    done_in_topic = sum(1 for p in PROBLEMS
                        if p["topic"] == topic and p["slug"] in solved)
    total_in_topic = sum(1 for p in PROBLEMS if p["topic"] == topic)
    print(f"\n{C.BOLD}Next up — you're in: {C.B}{topic}{C.END} "
          f"{C.DIM}({done_in_topic}/{total_in_topic} done){C.END}\n")
    for p in nxt:
        print(fmt(p, solved))
        print(f"       {C.DIM}{url(p)}{C.END}")
    print(f"\n{C.DIM}Solve on NeetCode: {NEETCODE}{C.END}")
    print(f"{C.DIM}Mark solved:  python3 dsa_tracker.py done "
          f"{nxt[0]['id']}{C.END}\n")


def cmd_done(solved, args, value=True):
    changed = []
    for a in args:
        if a.isdigit() and int(a) in BY_ID:
            p = BY_ID[int(a)]
            solved.add(p["slug"]) if value else solved.discard(p["slug"])
            changed.append(p)
    save_solved(solved)
    verb = "Solved" if value else "Unmarked"
    for p in changed:
        print(f"  {C.G if value else C.Y}{verb}{C.END}: #{p['id']} "
              f"LC {p['num']}. {p['name']}")
    if not changed:
        print(f"  {C.R}No valid problem ids given.{C.END}")
    else:
        cmd_stats(solved, [])


def cmd_find(solved, args):
    q = " ".join(args).lower()
    hits = [p for p in PROBLEMS if q in p["name"].lower() or q == str(p["num"])]
    if not hits:
        print(f"  {C.R}No match for '{q}'.{C.END}")
        return
    print()
    for p in hits:
        print(fmt(p, solved) + f"  {C.DIM}({p['topic']}){C.END}")
    print()


def cmd_topic(solved, args):
    q = " ".join(args).lower()
    match = [t for t in ROADMAP if q in t.lower()]
    if not match:
        print(f"  {C.R}No topic matches '{q}'. Topics:{C.END}")
        for t in ROADMAP:
            print(f"    - {t}")
        return
    for t in match:
        print(f"\n{C.BOLD}{C.B}{t}{C.END}")
        for p in PROBLEMS:
            if p["topic"] == t:
                print(fmt(p, solved))
    print()


def cmd_list(solved, args):
    for t in ROADMAP:
        done = sum(1 for p in PROBLEMS if p["topic"] == t and p["slug"] in solved)
        tot = sum(1 for p in PROBLEMS if p["topic"] == t)
        badge = f"{C.G}{done}/{tot}{C.END}" if done == tot else f"{done}/{tot}"
        print(f"\n{C.BOLD}{C.B}{t}{C.END}  {badge}")
        for p in PROBLEMS:
            if p["topic"] == t:
                print(fmt(p, solved))
    print()


def cmd_stats(solved, args):
    total = len(PROBLEMS)
    done = sum(1 for p in PROBLEMS if p["slug"] in solved)
    by_diff = {E: [0, 0], M: [0, 0], H: [0, 0]}
    for p in PROBLEMS:
        by_diff[p["difficulty"]][1] += 1
        if p["slug"] in solved:
            by_diff[p["difficulty"]][0] += 1
    pct = done / total * 100
    filled = int(pct / 100 * 30)
    bar = f"{C.G}{'█' * filled}{C.END}{C.DIM}{'░' * (30 - filled)}{C.END}"
    print(f"\n  {bar}  {C.BOLD}{done}/{total}{C.END} ({pct:.0f}%)")
    parts = []
    for d in (E, M, H):
        got, tot = by_diff[d]
        if tot:
            parts.append(f"{DIFF_COLOR[d]}{d} {got}/{tot}{C.END}")
    print("  " + "   ".join(parts) + "\n")


HELP = __doc__


def report_synced(newly):
    if not newly:
        return
    print(f"\n{C.G}✓ Synced {len(newly)} newly solved from GitHub:{C.END}")
    for p in PROBLEMS:
        if p["slug"] in newly:
            print(f"  {C.G}+{C.END} LC {p['num']}. {p['name']}")


def cmd_sync(solved, args):
    print(f"  {C.DIM}Checking GitHub…{C.END}")
    newly = sync_from_github(solved)
    if newly:
        report_synced(newly)
    else:
        print(f"  {C.DIM}No new solves found in the list.{C.END}")
    cmd_stats(solved, [])


def main():
    solved = load_solved()
    argv = sys.argv[1:]
    cmd = argv[0] if argv else "next"
    rest = argv[1:]
    dispatch = {
        "next": cmd_next, "done": lambda s, a: cmd_done(s, a, True),
        "undone": lambda s, a: cmd_done(s, a, False), "find": cmd_find,
        "topic": cmd_topic, "list": cmd_list, "stats": cmd_stats,
        "sync": cmd_sync,
    }
    if cmd in ("-h", "--help", "help"):
        print(HELP)
        return
    handler = dispatch.get(cmd)
    if not handler:
        print(f"Unknown command: {cmd}\n{HELP}")
        return
    # Auto-sync from GitHub on every run (except explicit `sync`, which is loud).
    if cmd != "sync" and "--no-sync" not in rest:
        report_synced(sync_from_github(solved, quiet=True))
    rest = [a for a in rest if a != "--no-sync"]
    handler(solved, rest)


if __name__ == "__main__":
    main()
