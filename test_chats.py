#!/usr/bin/env python3
"""Tests for the chat-search pure helpers (src/38_chats.py).

Run: python3 test_chats.py [<path-to-pipe.py>]

The rows here mirror the `chat` table's JSON column in both shapes Open WebUI
has used (history.messages map, flat list), and the `chat_message` table that
Open WebUI 0.14 moved the messages to. All of it is invented data.
"""

import asyncio
import json
import os
import sqlite3
import tempfile

from _loader import check, load_full, load_head, report

mod = load_head()


def history_blob(*turns):
    msgs = {}
    for i, (role, content) in enumerate(turns):
        msgs[f"m{i}"] = {"id": f"m{i}", "role": role, "content": content, "timestamp": 1000 + i}
    return json.dumps({"history": {"messages": msgs, "currentId": f"m{len(turns)-1}"}})


# ---- turns ----
blob = history_blob(("user", "Plan the solar install"), ("assistant", "Three options: A, B, C"), ("system", "hidden"))
turns = mod._chat_turns(blob)
check("history map → ordered user/assistant turns", turns == [("user", "Plan the solar install"), ("assistant", "Three options: A, B, C")], turns)
shuffled = json.loads(blob); shuffled["history"]["messages"] = dict(reversed(list(shuffled["history"]["messages"].items())))
check("order comes from timestamps, not dict order", mod._chat_turns(json.dumps(shuffled)) == turns)
flat = json.dumps({"messages": [{"role": "user", "content": [{"type": "text", "text": "multimodal"}, {"type": "image_url"}]}, {"role": "assistant", "content": ""}]})
check("flat list + multimodal parts; empty reply dropped", mod._chat_turns(flat) == [("user", "multimodal")])
check("garbage blob → no turns", mod._chat_turns("{not json") == [] and mod._chat_turns(None) == [])

# ---- transcript ----
t = mod._chat_transcript(turns)
check("transcript labels roles", t == "User: Plan the solar install\n\nAssistant: Three options: A, B, C", t)
check("transcript truncates with a marker", mod._chat_transcript(turns, 10).startswith("User: Plan") and "truncated" in mod._chat_transcript(turns, 10))

# ---- search ----
rows = [
    ("c1", "Solar install plan", 200, 0, history_blob(("user", "Plan the solar install"), ("assistant", "Three options"))),
    ("c2", "Weekend", 300, 1, history_blob(("user", "solar panels for the shed?"), ("assistant", "yes, and a battery"))),
    ("c3", "Groceries", 400, 0, history_blob(("user", "milk eggs"), ("assistant", "added"))),
    ("c4", "Solar again", 500, None, history_blob(("user", "solar solar solar solar solar solar solar"), ("assistant", "ok"))),
    ("me", "Current chat", 600, 0, history_blob(("user", "solar"), ("assistant", "…"))),
]
hits = mod._search_chat_rows(rows, "solar install", 10, exclude_id="me")
ids = [h["id"] for h in hits]
check("no-match chat excluded, current chat excluded", "c3" not in ids and "me" not in ids, ids)
check("both-terms + title match ranks first", ids[0] == "c1", ids)
check("frequency is capped so a stuffed chat does not win", ids.index("c4") > ids.index("c1"), ids)
check("hit carries title, turns, snippet", hits[0]["title"] == "Solar install plan" and hits[0]["turns"] == 2 and "solar" in hits[0]["snippet"].lower(), hits[0])
check("limit respected", len(mod._search_chat_rows(rows, "solar", 1)) == 1)
check("empty query → nothing", mod._search_chat_rows(rows, "  ", 5) == [])
check("one-letter noise ignored", mod._query_terms("a solar x") == ["solar"])
sub = [("s1", "Small parts", 100, 0, history_blob(("user", "normal small bins"))), ("s2", "Mal", 50, 0, history_blob(("user", "text Mal about plans")))]
check("terms match at word starts only ('mal' not in 'small')", [h["id"] for h in mod._search_chat_rows(sub, "Mal plan")] == ["s2"])
tie = [("t1", "Solar", 100, 0, history_blob(("user", "solar"))), ("t2", "Solar", 900, 0, history_blob(("user", "solar")))]
ph = [("p1", "Hot sauce", 900, 0, history_blob(("user", "hot sauce list"), ("assistant", "ones I like"))), ("p2", "Weekend", 100, 0, history_blob(("user", "the hot ones challenge")))]
check("exact phrase outranks scattered terms in the title", [h["id"] for h in mod._search_chat_rows(ph, "hot ones")][0] == "p2")
check("ties: newest first", [h["id"] for h in mod._search_chat_rows(tie, "solar")] == ["t2", "t1"])

# ---- snippet ----
long = history_blob(("user", "x" * 300 + " the battery sizing question " + "y" * 300))
snip = mod._chat_snippet(mod._chat_turns(long), ["battery"])
check("snippet centred on the hit with ellipses", snip.startswith("…") and "battery" in snip and snip.endswith("…"), snip)

# ---- rendering ----
out = mod._format_chat_hits(hits, "solar install")
check("results list chat_id and a read_chat hint", "chat_id=c1" in out and "read_chat" in out and "**Solar install plan**" in out, out)
check("archived chats are included and flagged", any(h["id"] == "c2" and h["archived"] for h in hits) and "turns · archived · chat_id=c2" in out, out)
check("no hits → a helpful line", "No earlier chats match" in mod._format_chat_hits([], "zzz"))

# ---- database backend ----
check("empty DATABASE_URL is sqlite", mod._db_is_sqlite(""))
check("sqlite URL is sqlite", mod._db_is_sqlite("sqlite:///data/webui.db"))
check("postgres URL is not", not mod._db_is_sqlite("postgresql://u:p@db/owui"))
check("postgres+psycopg URL is not", not mod._db_is_sqlite("postgres+psycopg://u:p@db/owui"))

# ---- chat_message rows (Open WebUI 0.14) ----
def msg(chat_id, mid, parent, role, content, at):
    return (f"{chat_id}-{mid}", parent, role, json.dumps(content), at)


# The reply's id sorts before its question and both carry the same second,
# as Open WebUI stamps them.
pair = [msg("c", "a-reply", "z-ask", "assistant", "Use the 4 kW array", 1000), msg("c", "z-ask", None, "user", "Which array size?", 1000)]
check("same-second question and reply: the question comes first", mod._message_row_turns("c", pair) == [("user", "Which array size?"), ("assistant", "Use the 4 kW array")], mod._message_row_turns("c", pair))
blocks = [msg("c", "u", None, "user", [{"type": "text", "text": "what is this"}, {"type": "image_url"}], 1), msg("c", "s", "u", "system", "hidden", 2), msg("c", "a", "s", "assistant", "", 3), ("c-n", "a", "assistant", None, 4)]
check("block content read; system, empty and null rows dropped", mod._message_row_turns("c", blocks) == [("user", "what is this")], mod._message_row_turns("c", blocks))
check("content that is not JSON is kept as text", mod._message_row_turns("c", [("c-u", None, "user", "plain words", 1)]) == [("user", "plain words")])
branched = [
    msg("c", "u1", None, "user", "pick a paint", 10),
    msg("c", "a1", "u1", "assistant", "first try: sage", 10),
    msg("c", "a2", "u1", "assistant", "second try: clay", 50),
    msg("c", "u2", "a1", "user", "more about sage", 20),
    msg("c", "a3", "u2", "assistant", "sage is muted", 20),
]
got = [t for _, t in mod._message_row_turns("c", branched)]
check("every branch kept, each one whole, older branch first", got == ["pick a paint", "first try: sage", "more about sage", "sage is muted", "second try: clay"], got)
orphan = [msg("c", "u", "gone", "user", "orphan question", 5), msg("c", "x", "y", "user", "loop one", 6), msg("c", "y", "x", "assistant", "loop two", 7)]
got = [t for _, t in mod._message_row_turns("c", orphan)]
check("a missing parent or a parent loop drops nothing", got == ["orphan question", "loop one", "loop two"], got)


def owui_db(with_message_table=True, path=":memory:"):
    con = sqlite3.connect(path)
    con.execute("create table chat (id text primary key, user_id text, title text, chat json, updated_at bigint, archived boolean)")
    if with_message_table:
        con.execute("create table chat_message (id text primary key, chat_id text, user_id text, role text, parent_id text, content json, done boolean, created_at bigint, updated_at bigint)")
    return con


def add_chat(con, cid, user, title, at, blob=None, messages=()):
    # 0.14 strips history and messages from the blob it stores.
    con.execute("insert into chat values (?, ?, ?, ?, ?, 0)", (cid, user, title, blob or json.dumps({"title": title, "models": ["m"]}), at))
    for mid, parent, role, content, created, *author in messages:
        con.execute(
            "insert into chat_message values (?, ?, ?, ?, ?, ?, 1, ?, ?)",
            (f"{cid}-{mid}", cid, author[0] if author else user, role, parent, json.dumps(content), created, created),
        )


con = owui_db()
add_chat(con, "new", "me", "Shed power", 300, messages=[("b", "a", "assistant", "Run find-notes.sh first", 100), ("a", None, "user", "How do I look up threads?", 100)])
add_chat(con, "old", "me", "Garden beds", 200, blob=history_blob(("user", "cedar or pine?"), ("assistant", "cedar lasts longer")))
add_chat(con, "loose", "me", "Shipping labels", 250, messages=[("a", None, "user", "label sizes", 100)])
add_chat(con, "guest", "me", "Shared list", 150, messages=[("a", None, "user", "add oat milk", 100, "other"), ("b", "a", "assistant", "added", 100)])
add_chat(con, "theirs", "other", "Private plans", 400, messages=[("a", None, "user", "find-notes.sh secret", 100, "me")])

title, updated_at, turns = mod._fetch_chat(con, "new", "me")
check("read: turns come from chat_message when the blob has none", turns == [("user", "How do I look up threads?"), ("assistant", "Run find-notes.sh first")] and title == "Shed power" and updated_at == 300, turns)
check("read: a chat with no message rows falls back to its blob", mod._fetch_chat(con, "old", "me")[2] == [("user", "cedar or pine?"), ("assistant", "cedar lasts longer")])
check("read: another author's message in my chat is kept", mod._fetch_chat(con, "guest", "me")[2] == [("user", "add oat milk"), ("assistant", "added")])
check("read: another user's chat is not found, even one I wrote in", mod._fetch_chat(con, "theirs", "me") is None and mod._fetch_chat(con, "nope", "me") is None)

statements = []
con.set_trace_callback(statements.append)
rows, messages = mod._fetch_search_rows(con, "me")
con.set_trace_callback(None)
check("search: one chat_message query for all chats", sum("from chat_message" in q for q in statements) == 1, statements)
check("search: only my chats and their messages are loaded", sorted(r[0] for r in rows) == ["guest", "loose", "new", "old"] and sorted(messages) == ["guest", "loose", "new"], (rows, sorted(messages)))
hits = mod._search_chat_rows(rows, "find-notes.sh", 8, messages=messages)
check("search: literal query finds the chat by its text, with a real turn count", [(h["id"], h["turns"]) for h in hits] == [("new", 2)] and "find-notes.sh" in hits[0]["snippet"], hits)
hits = mod._search_chat_rows(rows, "cedar milk", 8, messages=messages)
check("search: blob chats and message-row chats rank together", sorted((h["id"], h["turns"]) for h in hits) == [("guest", 2), ("old", 2)], hits)
capped, capped_messages = mod._fetch_search_rows(con, "me", max_rows=2)
check("search: the chat cap also caps the messages loaded", [r[0] for r in capped] == ["new", "loose"] and sorted(capped_messages) == ["loose", "new"], (capped, sorted(capped_messages)))
check("search: a user with no chats loads nothing", mod._fetch_search_rows(con, "nobody") == ([], {}))
check("two-letter term is a whole word, longer terms still match word starts", not mod._term_re("sh").search("shipping labels") and mod._term_re("sh").search("run it.sh now") and mod._term_re("plan").search("plans"))
con.close()

legacy = owui_db(with_message_table=False)
add_chat(legacy, "old", "me", "Garden beds", 200, blob=history_blob(("user", "cedar or pine?"), ("assistant", "cedar lasts longer")))
rows, messages = mod._fetch_search_rows(legacy, "me")
check("no chat_message table (older Open WebUI): blob is read", messages == {} and mod._search_chat_rows(rows, "cedar", messages=messages)[0]["turns"] == 2 and len(mod._fetch_chat(legacy, "old", "me")[2]) == 2)
legacy.close()

# ---- the tools themselves, over a database file ----
full = load_full()
with tempfile.TemporaryDirectory() as tmp:
    db_path = os.path.join(tmp, "webui.db")
    disk = owui_db(path=db_path)
    add_chat(disk, "new", "me", "Shed power", 300, messages=[("b", "a", "assistant", "Run find-notes.sh first", 100), ("a", None, "user", "How do I look up threads?", 100)])
    add_chat(disk, "here", "me", "This chat", 400, messages=[("a", None, "user", "find-notes.sh again", 100)])
    add_chat(disk, "theirs", "other", "Private plans", 500, messages=[("a", None, "user", "find-notes.sh secret", 100)])
    disk.commit()
    disk.close()
    server, names = full._build_chats_mcp_server("me", "here", db_path)
    search, read = server["tools"]

    def call(fn, **args):
        return asyncio.run(fn(args))["content"][0]["text"]

    out = call(search, query="find-notes.sh")
    check("search_chats: real turn count, own chats only, current chat left out", "**Shed power** · 2 turns" in out and "chat_id=new" in out and "Private plans" not in out and "This chat" not in out, out)
    out = call(read, chat_id="new")
    check("read_chat: transcript in order", out.endswith("User: How do I look up threads?\n\nAssistant: Run find-notes.sh first"), out)
    check("read_chat: another user's chat is refused", "No chat 'theirs'" in call(read, chat_id="theirs"))
    check("tool names unchanged", names == ["mcp__chats__search_chats", "mcp__chats__read_chat"])

report("chat search tests passed")
