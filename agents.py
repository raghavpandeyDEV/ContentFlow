import asyncio
import json
import re

from pydantic import BaseModel

PLAN_PROMPT = """Write 3 or 4 different web search queries to research this topic.
One query per line. No numbering, no extra text.

Topic: {topic}"""

EXTRACT_PROMPT = """You are a research agent. Topic: {topic}

From the search results below, write 8 to 12 facts, one per line, exactly like this:
[n] <fact in one sentence> (<source URL>)

Use only what the results say. Copy URLs exactly as they appear. Never invent a fact or a URL.

Search results:
{results}"""

WRITER_PROMPT = """You are a writer. Write a clear 500-700 word article about: {topic}

Rules:
- Start with a one-line title in the form "# Title" (no citations in the title).
- Use ONLY the facts below. Do not add anything from your own knowledge.
- After every sentence that uses a fact, cite it like [3].
- End with a "Sources" list mapping each number you cited to its URL.
- If the facts are too thin for a section, leave the section out.

Facts:
{notes}"""

URL = re.compile(r"https?://[^\s)\]>\"']+")


def text(x) -> str:
    """Message or MCP tool output -> plain string."""
    x = getattr(x, "content", x)
    if isinstance(x, str):
        return x
    return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in x)


def norm(url: str) -> str:
    return url.rstrip(".,;/")


def titles_from_evidence(evidence: str) -> dict:
    """The raw search results look like 'title / url / snippet'; keep url -> title for the UI."""
    titles, prev = {}, ""
    for line in evidence.splitlines():
        line = line.strip()
        if line.startswith("http") and prev and not prev.startswith("http"):
            titles[norm(line)] = prev
        prev = line
    return titles


async def research(model, tools, topic: str) -> str:
    return (await gather(model, tools, topic))[0]


async def gather(model, tools, topic: str) -> tuple[str, str]:
    """Returns (grounded numbered facts, raw search results). The eval reuses the raw results."""
    search = next(t for t in tools if t.name == "search_web")

    # 1. The model only plans queries (no tool calling, so nothing to malform)
    plan = text(await model.ainvoke(PLAN_PROMPT.format(topic=topic)))
    queries = []
    for line in plan.splitlines():
        q = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip().strip('"')
        if q and q not in queries:
            queries.append(q)
    queries = queries[:4] or [topic]

    # 2. Code runs the searches through the MCP tool
    results = [text(r) for r in await asyncio.gather(
        *(search.ainvoke({"query": q}) for q in queries))]
    good = [r for r in results if not r.startswith(("Search failed", "No results"))]
    if not good:
        raise RuntimeError(f"Search returned nothing usable: {results[0][:200]}")
    allowed = {norm(u) for r in good for u in URL.findall(r)}

    # 3. The model extracts facts; any fact without a retrieved URL is dropped
    raw = text(await model.ainvoke(EXTRACT_PROMPT.format(
        topic=topic, results="\n\n---\n\n".join(good))))
    facts = []
    for line in raw.splitlines():
        urls = [norm(u) for u in URL.findall(line)]
        if urls and all(u in allowed for u in urls):
            body = re.sub(r"^\s*(?:\[\d+\]|\d+[.)])\s*", "", line).strip()
            facts.append(f"[{len(facts) + 1}] {body}")
    if not facts:
        raise RuntimeError("No fact had a source URL from the search results. Run again.")
    return "\n".join(facts), "\n\n---\n\n".join(good)


async def write(model, topic: str, notes: str) -> str:
    return text(await model.ainvoke(WRITER_PROMPT.format(topic=topic, notes=notes)))


# ---------- phase 2: fact-checker, reviser, editor ----------
CHECK_PROMPT = """You are a strict fact-checker. Below are numbered facts and an article.
For every sentence in the article that states a claim, check that the facts it cites
support it. Report ONLY sentences that are unsupported, go beyond the facts, contradict
them, or cite the wrong number. Ignore the Sources list.

Reply with a JSON list only, no other text:
[{{"quote": "<the exact sentence>", "problem": "<why it fails>"}}]
Reply [] if every claim is supported.

Facts:
{notes}

Article:
{draft}"""

REVISE_PROMPT = """Fix the article. Use ONLY the facts below.
For each listed problem, rewrite that sentence so the facts support it, or delete it.
Keep every other sentence. Keep citations like [3] and the Sources list.
Return the full corrected article and nothing else.

Facts:
{notes}

Problems:
{problems}

Article:
{draft}"""

EDIT_PROMPT = """Edit this article for clarity, flow and tone. Tighten wordy sentences.
Do NOT add facts, remove citations, change citation numbers or change the Sources list.
Return the full edited article and nothing else.

Article:
{draft}"""


class Issue(BaseModel):
    quote: str
    problem: str


def code_issues(draft: str, notes: str) -> list[Issue]:
    """Deterministic checks, no LLM: every [n] and every Sources URL must exist in the notes."""
    facts = {int(n) for n in re.findall(r"^\[(\d+)\]", notes, re.M)}
    issues = [Issue(quote=f"[{n}]", problem=f"cites [{n}], which is not in the facts")
              for n in sorted({int(n) for n in re.findall(r"\[(\d+)\]", draft)} - facts)]
    known = {norm(u) for u in URL.findall(notes)}
    for u in {norm(u) for u in URL.findall(draft)} - known:
        issues.append(Issue(quote=u, problem="URL is not one of the sources in the facts"))
    return issues


def parse_issues(raw: str) -> list[Issue]:
    raw = re.sub(r"```(?:json)?", "", raw)
    start, end = raw.find("["), raw.rfind("]")
    if start < 0 or end < start:
        raise ValueError("no JSON list in reply")
    return [Issue(**item) for item in json.loads(raw[start:end + 1])]


async def fact_check(model, notes: str, draft: str) -> list[Issue]:
    prompt = CHECK_PROMPT.format(notes=notes, draft=draft)
    for attempt in range(2):
        try:
            llm_issues = parse_issues(text(await model.ainvoke(prompt)))
            break
        except (ValueError, TypeError) as e:  # bad JSON or wrong shape
            if attempt:
                raise RuntimeError(f"Fact-checker returned unusable output: {e}")
            prompt += "\n\nYour last reply was not valid JSON. Reply with the JSON list only."
    return code_issues(draft, notes) + llm_issues


async def revise(model, notes: str, draft: str, issues: list[Issue]) -> str:
    problems = "\n".join(f'- "{i.quote}": {i.problem}' for i in issues)
    return text(await model.ainvoke(
        REVISE_PROMPT.format(notes=notes, problems=problems, draft=draft)))


def strip_unsupported(draft: str, issues: list) -> tuple[str, list, list]:
    """Last resort once revisions run out: delete the flagged sentences instead of shipping them.
    Returns (draft, issues that could not be removed, removed sentences)."""
    remaining, removed = [], []
    for issue in issues:
        words = issue.quote.split()
        pattern = r"\s+".join(re.escape(w) for w in words) if words else None
        # only whole sentences can be removed, not a bare "[9]" or a URL from the code checks
        if pattern and len(words) > 2 and re.search(pattern, draft):
            draft = re.sub(r"[ \t]*" + pattern + r"[ \t]*", " ", draft, count=1)
            removed.append(issue.quote)
        else:
            remaining.append(issue)
    return re.sub(r"[ \t]+\n", "\n", re.sub(r" {2,}", " ", draft)), remaining, removed


async def edit(model, notes: str, draft: str) -> str:
    edited = text(await model.ainvoke(EDIT_PROMPT.format(draft=draft)))
    # The editor must not break citations; if it did, keep the unedited draft
    if code_issues(edited, notes):
        return draft
    # The eval showed edits also drop citations (99% of sentences cited before editing, 79% after)
    from stats import cited_share
    if cited_share(edited) < cited_share(draft) - 0.05:
        return draft
    # The editor runs AFTER the fact-check, so its output needs checking too. The eval showed it can
    # add claims the facts do not support. The draft it started from already passed, so fall back to it.
    try:
        return draft if await fact_check(model, notes, edited) else edited
    except RuntimeError:
        return draft


# ---------- phase 3: repurposer ----------
SOCIAL_PROMPT = """Turn this article into social content. Use ONLY facts stated in the article.
No citation markers like [3]. At most 3 hashtags in total.
Reply in exactly this format:
=== LINKEDIN ===
<one post, max 1300 characters>
=== THREAD ===
<tweet 1, max 280 characters>
---
<tweet 2>
---
<4 to 6 tweets in total, each separated by a line with ---, each max 280 characters>
=== SUMMARY ===
<two sentences>

Article:
{article}"""


def parse_social(raw: str) -> dict:
    parts = {m.group(1): m.group(2).strip() for m in re.finditer(
        r"=== (LINKEDIN|THREAD|SUMMARY) ===\s*(.*?)(?=\n=== [A-Z]+ ===|\Z)", raw, re.S)}
    if set(parts) != {"LINKEDIN", "THREAD", "SUMMARY"}:
        raise ValueError(f"missing sections, got {sorted(parts)}")
    clean = lambda s: re.sub(r"\s*\[\d+\]", "", s).strip()
    return {"linkedin": clean(parts["LINKEDIN"]), "summary": clean(parts["SUMMARY"]),
            "thread": [clean(t) for t in parts["THREAD"].split("\n---") if clean(t)]}


def social_problems(s: dict) -> list[str]:
    problems = []
    if len(s["linkedin"]) > 1300:
        problems.append(f"LinkedIn post is {len(s['linkedin'])} characters (max 1300)")
    if not 4 <= len(s["thread"]) <= 6:
        problems.append(f"thread has {len(s['thread'])} tweets (need 4 to 6)")
    problems += [f"tweet {i} is {len(t)} characters (max 280)"
                 for i, t in enumerate(s["thread"], 1) if len(t) > 280]
    return problems


async def repurpose(model, article: str) -> dict:
    """Retries once with the exact problems; anything left is returned as warnings."""
    prompt = SOCIAL_PROMPT.format(article=article)
    social, problems = None, []
    for attempt in range(2):
        try:
            social = parse_social(text(await model.ainvoke(prompt)))
            problems = social_problems(social)
        except ValueError as e:
            problems = [f"bad format: {e}"]
        if not problems:
            break
        prompt += "\n\nYour last reply had these problems, fix them: " + "; ".join(problems)
    if social is None:
        raise RuntimeError(f"Repurposer returned unusable output: {problems}")
    return {**social, "warnings": problems}
