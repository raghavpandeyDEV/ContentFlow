"""Claim-by-claim verification. Each claim is checked against ONLY its best matching search-result
snippets (what a human would check), instead of one big yes/no pass over the whole article."""
import re

BATCH = 7
VERIFY_PROMPT = """You verify claims against evidence. Each item has its own CLAIM and its own EVIDENCE.
Answer SUPPORTED only if that item's EVIDENCE directly states the claim, or an obvious paraphrase of it.
If any specific detail in the claim (a number, name, date, version, feature, cause) is missing from that
evidence, answer UNSUPPORTED. Ignore everything you know from elsewhere: a claim that is true but not in
the evidence is UNSUPPORTED.

Reply with exactly one line per item and nothing else, like:
1: SUPPORTED
2: UNSUPPORTED

{items}"""


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 3 or any(c.isdigit() for c in w)}


def best_evidence(claim: str, evidence: str, k: int = 2, width: int = 450) -> str:
    blocks = [b.strip() for b in re.split(r"\n\n(?:---\n\n)?", evidence) if b.strip()]
    ranked = sorted(blocks, key=lambda b: len(words(claim) & words(b)), reverse=True)
    return " || ".join(b.replace("\n", " ")[:width] for b in ranked[:k])


def parse_verdicts(raw: str, n: int) -> list:
    """list of True / False / None (None = the reply did not cover that item)."""
    out = [None] * n
    for line in raw.splitlines():
        m = re.match(r"^\W*(?:item\s*)?(\d+)\W+(UNSUPPORTED|SUPPORTED)\b", line.strip(), re.I)
        if m and 1 <= int(m.group(1)) <= n:
            out[int(m.group(1)) - 1] = m.group(2).upper() == "SUPPORTED"
    return out


async def verify(model, items: list[tuple[str, str]]) -> list:
    """items = [(claim, evidence_excerpt)]. Returns one verdict per item (True / False / None)."""
    verdicts = [None] * len(items)
    for start in range(0, len(items), BATCH):
        chunk = list(range(start, min(start + BATCH, len(items))))
        for _attempt in range(2):                       # one retry for anything the reply missed
            todo = [i for i in chunk if verdicts[i] is None]
            if not todo:
                break
            body = "\n\n".join(f"ITEM {k}\nCLAIM: {items[i][0]}\nEVIDENCE: {items[i][1]}" for k, i in enumerate(todo, 1))
            from agents import text
            got = parse_verdicts(text(await model.ainvoke(VERIFY_PROMPT.format(items=body))), len(todo))
            for k, i in enumerate(todo):
                verdicts[i] = got[k]
    return verdicts
