# ---------------------------------------------------------------------------
# Chat search: the half the head-slice suites reach. Open WebUI 0.14 keeps a
# chat's messages as `chat_message` rows; before that they sat inside the
# `chat` JSON column (history.messages keyed by id, or a flat messages list
# on older rows). These helpers read either shape into turns, rank chats
# against a query, and render results. No SDK imports here; the queries take
# an open connection, and the MCP tools below the SDK import supply it.
# ---------------------------------------------------------------------------

_CHAT_SEARCH_MAX_ROWS = 2000


def _db_is_sqlite(database_url: str) -> bool:
    """Open WebUI's DATABASE_URL: empty means its default sqlite file; a
    sqlite:// URL is fine too; anything else (postgres, mysql) has no
    `webui.db` to open and the chat tools must say so instead of tracing."""
    url = (database_url or "").strip().lower()
    return not url or url.startswith("sqlite")
_CHAT_SEARCH_DEFAULT_LIMIT = 8
_CHAT_READ_MAX_CHARS = 40_000


def _chat_text(content: Any) -> str:
    if isinstance(content, list):
        return " ".join(
            str(p.get("text") or "") for p in content if isinstance(p, dict)
        ).strip()
    return str(content or "").strip()


def _chat_turns(blob: Any) -> List[Tuple[str, str]]:
    """(role, text) pairs in conversation order. Ordered by timestamp rather
    than by walking childrenIds: branches are rare and a flat order never
    drops a message."""
    if isinstance(blob, str):
        try:
            blob = json.loads(blob)
        except ValueError:
            return []
    if not isinstance(blob, dict):
        return []
    msgs = (blob.get("history") or {}).get("messages")
    if isinstance(msgs, dict) and msgs:
        items = sorted(
            (m for m in msgs.values() if isinstance(m, dict)),
            key=lambda m: (m.get("timestamp") or 0),
        )
    else:
        items = [m for m in (blob.get("messages") or []) if isinstance(m, dict)]
    out: List[Tuple[str, str]] = []
    for m in items:
        role = m.get("role")
        if role not in ("user", "assistant"):
            continue
        text = _chat_text(m.get("content"))
        if text:
            out.append((role, text))
    return out


def _stored_json(value: Any) -> Any:
    """A JSON column as sqlite hands it back: encoded text, so a plain string
    message arrives quoted."""
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except ValueError:
        return value


def _message_row_turns(chat_id: str, rows: Any) -> List[Tuple[str, str]]:
    """(role, text) pairs from `chat_message` rows of one chat, each row
    (id, parent_id, role, content, created_at). Every branch is kept: a reply
    the user regenerated can still hold the answer being searched for.

    Parents come before their children, and siblings go oldest first. Time
    alone cannot order them: Open WebUI stamps a user message and its reply
    with the same second."""
    prefix = f"{chat_id}-"
    nodes: Dict[str, Tuple[Any, ...]] = {}
    for rid, parent_id, role, content, created_at in rows:
        mid = str(rid or "")
        mid = mid[len(prefix):] if mid.startswith(prefix) else mid
        nodes[mid] = (created_at or 0, mid, parent_id, role, content)
    children: Dict[Any, List[str]] = {}
    for created_at, mid, parent_id, _, _ in sorted(nodes.values(), key=lambda n: n[:2]):
        children.setdefault(parent_id if parent_id in nodes else None, []).append(mid)
    ordered: List[str] = []
    seen: set = set()
    stack = list(reversed(children.get(None, [])))
    while stack:
        mid = stack.pop()
        if mid in seen:
            continue
        seen.add(mid)
        ordered.append(mid)
        stack.extend(reversed(children.get(mid, [])))
    # Rows whose parent links form a loop have no root to be reached from.
    ordered.extend(mid for _, mid, *_ in sorted(nodes.values(), key=lambda n: n[:2]) if mid not in seen)
    out: List[Tuple[str, str]] = []
    for mid in ordered:
        _, _, _, role, content = nodes[mid]
        if role not in ("user", "assistant"):
            continue
        text = _chat_text(_stored_json(content))
        if text:
            out.append((role, text))
    return out


def _has_message_table(con: Any) -> bool:
    return (
        con.execute(
            "select 1 from sqlite_master where type = 'table' and name = 'chat_message'"
        ).fetchone()
        is not None
    )


# Ownership is always checked on `chat.user_id`: a message row carries its
# author's id, which need not be the owner of the chat it sits in.
def _fetch_search_rows(
    con: Any, user_id: str, max_rows: int = _CHAT_SEARCH_MAX_ROWS
) -> Tuple[List[Any], Dict[str, List[Any]]]:
    """The user's newest chats as _search_chat_rows wants them, plus their
    message rows by chat id, fetched in one query for all of them."""
    rows = con.execute(
        "select id, title, updated_at, archived, chat from chat "
        "where user_id = ? order by updated_at desc limit ?",
        (user_id, max_rows),
    ).fetchall()
    messages: Dict[str, List[Any]] = {}
    if rows and _has_message_table(con):
        for chat_id, *row in con.execute(
            "select m.chat_id, m.id, m.parent_id, m.role, m.content, m.created_at "
            "from chat_message m join chat c on c.id = m.chat_id "
            "where c.user_id = ? and m.chat_id in ("
            "select id from chat where user_id = ? order by updated_at desc limit ?)",
            (user_id, user_id, max_rows),
        ):
            messages.setdefault(chat_id, []).append(row)
    return rows, messages


def _fetch_chat(con: Any, chat_id: str, user_id: str) -> Optional[Tuple[str, int, List[Tuple[str, str]]]]:
    """(title, updated_at, turns) of one of the user's chats, or None."""
    row = con.execute(
        "select title, updated_at, chat from chat where id = ? and user_id = ?",
        (chat_id, user_id),
    ).fetchone()
    if row is None:
        return None
    title, updated_at, blob = row
    messages: List[Any] = []
    if _has_message_table(con):
        messages = con.execute(
            "select m.id, m.parent_id, m.role, m.content, m.created_at "
            "from chat_message m join chat c on c.id = m.chat_id "
            "where m.chat_id = ? and c.user_id = ?",
            (chat_id, user_id),
        ).fetchall()
    turns = _message_row_turns(chat_id, messages) if messages else _chat_turns(blob)
    return title, updated_at, turns


def _chat_transcript(turns: List[Tuple[str, str]], max_chars: int = _CHAT_READ_MAX_CHARS) -> str:
    lines = [f"{'User' if r == 'user' else 'Assistant'}: {t}" for r, t in turns]
    text = "\n\n".join(lines)
    if len(text) > max_chars:
        text = text[:max_chars] + "\n\n[… truncated; the chat is longer]"
    return text


def _query_terms(query: str) -> List[str]:
    return [w for w in re.split(r"\W+", query.lower()) if len(w) > 1]


def _term_re(term: str):
    """Word-start match: 'plan' finds 'plans', 'mal' does not find 'small'.
    A two-letter term must be the whole word: as a prefix, the 'sh' of
    'search.sh' matched every 'shelf' and 'shop'."""
    return re.compile(r"\b" + re.escape(term) + (r"\b" if len(term) <= 2 else ""))


def _chat_snippet(turns: List[Tuple[str, str]], terms: List[str], width: int = 160) -> str:
    for _, text in turns:
        low = text.lower()
        for term in terms:
            m = _term_re(term).search(low)
            i = m.start() if m else -1
            if i >= 0:
                start = max(0, i - width // 3)
                snip = text[start:start + width].replace("\n", " ")
                return ("…" if start else "") + snip + ("…" if start + width < len(text) else "")
    return ""


def _score_chat(title: str, turns: List[Tuple[str, str]], terms: List[str]) -> int:
    """Title hits weigh most, then how many distinct terms appear anywhere,
    then raw frequency capped so one long chat cannot swamp the rest."""
    if not terms:
        return 0
    title_low = (title or "").lower()
    body_low = "\n".join(t for _, t in turns).lower()
    res = [_term_re(t) for t in terms]
    in_title = [bool(r.search(title_low)) for r in res]
    counts = [len(r.findall(body_low)) for r in res]
    distinct = sum(1 for hit, n in zip(in_title, counts) if hit or n)
    if distinct == 0:
        return 0
    freq = sum(min(n, 3) for n in counts)
    phrase = 0
    if len(terms) > 1:
        phrase_re = re.compile(r"\b" + r"\W+".join(re.escape(t) for t in terms))
        phrase = 15 if phrase_re.search(title_low) or phrase_re.search(body_low) else 0
    return distinct * 10 + sum(in_title) * 5 + freq + phrase


def _search_chat_rows(
    rows: Any,
    query: str,
    limit: int = _CHAT_SEARCH_DEFAULT_LIMIT,
    exclude_id: Optional[str] = None,
    messages: Optional[Dict[str, List[Any]]] = None,
) -> List[Dict[str, Any]]:
    """rows: iterable of (id, title, updated_at, archived, chat_blob);
    messages: `chat_message` rows by chat id. A chat with no message rows is
    read from its blob, which is where an older Open WebUI kept them. Returns
    the best `limit` chats, highest score first, ties newest first."""
    terms = _query_terms(query)
    hits: List[Dict[str, Any]] = []
    for cid, title, updated_at, archived, blob in rows:
        if exclude_id and cid == exclude_id:
            continue
        stored = (messages or {}).get(cid)
        turns = _message_row_turns(cid, stored) if stored else _chat_turns(blob)
        score = _score_chat(title or "", turns, terms)
        if score <= 0:
            continue
        hits.append(
            {
                "id": cid,
                "title": title or "(untitled)",
                "updated_at": int(updated_at or 0),
                "archived": bool(archived),
                "score": score,
                "turns": len(turns),
                "snippet": _chat_snippet(turns, terms),
            }
        )
    hits.sort(key=lambda h: (-h["score"], -h["updated_at"]))
    return hits[: max(1, int(limit or _CHAT_SEARCH_DEFAULT_LIMIT))]


def _format_chat_hits(hits: List[Dict[str, Any]], query: str) -> str:
    if not hits:
        return f"No earlier chats match {query!r}. Try fewer or different words."
    lines = [f"{len(hits)} earlier chat(s) matching {query!r}, best first:"]
    for h in hits:
        when = time.strftime("%Y-%m-%d", time.localtime(h["updated_at"])) if h["updated_at"] else "?"
        flag = " · archived" if h.get("archived") else ""
        lines.append(f"- {when} · **{h['title']}** · {h['turns']} turns{flag} · chat_id={h['id']}")
        if h["snippet"]:
            lines.append(f"  {h['snippet']}")
    lines.append("Call read_chat with a chat_id to read one in full.")
    return "\n".join(lines)


