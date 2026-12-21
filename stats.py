"""Small, dependency-free helpers for the eval: paired bootstrap interval and citation coverage."""
import random
import re
import statistics


def paired_ci(diffs: list[float], n_boot: int = 2000, seed: int = 1) -> tuple[float, float, float]:
    """Mean of per-topic differences with a 95% bootstrap interval (resampling topics)."""
    mean = statistics.mean(diffs)
    if len(diffs) < 2:
        return mean, mean, mean
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n_boot))
    return mean, means[int(0.025 * n_boot)], means[int(0.975 * n_boot) - 1]


def cited_share(article: str) -> float:
    """Share of sentences that carry a [n] citation. Sources list, headings and bullets are ignored."""
    cuts = list(re.finditer(r"\n[#*\s]*Sources[*:\s]*\n", article))
    body = article[:cuts[-1].start()] if cuts else article
    body = "\n".join(l for l in body.splitlines() if l.strip() and not l.lstrip().startswith(("#", "-", "*", "|")))
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", body) if len(s.strip()) > 20]
    if not sentences:
        return 0.0
    return sum(bool(re.search(r"\[\d+\]", s)) for s in sentences) / len(sentences)
