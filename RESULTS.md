# ContentFlow: evaluation results

Generated 2026-12-21 from 8 usable topics. This file is produced by `make_results_md.py`; the raw numbers are in `eval_results/results.jsonl`.

## What was measured

Four ways of writing the same article, on the same search results:

- **baseline**: one prompt, no web search.
- **write_only**: research, then write. No checking.
- **pre_edit**: research, write, then the fact-check and revise loop. Before the editor.
- **pipeline**: the full flow, including the editor.

A separate judge model splits each article into claims. Each claim is then checked on its own against the few
search-result snippets that best match it. The score is the share of claims those snippets support. This measures
how *checkable* an article is, not whether it is true: a true claim missing from the sources counts as unsupported.

## Results

```
8 usable topics of 8. Judge: openai/gpt-oss-20b, strict claim-by-claim

| arm | topics | claims supported (macro avg) | unsupported claims per article | avg claims | cited sentences | avg words |
|---|---|---|---|---|---|---|
| baseline | 8 | 16.8% | 28.4 | 33.5 | 0% | 1132 |
| write_only | 8 | 52.0% | 11.0 | 22.9 | 71% | 576 |
| pre_edit | 8 | 56.8% | 11.0 | 25.5 | 73% | 533 |
| pipeline | 8 | 53.2% | 11.2 | 24.4 | 72% | 514 |

write_only vs baseline: better on 8, worse on 0, tied on 0 of 8 topics. Mean difference +35.3 points (95% CI +21.0 to +49.0): clear difference.

pre_edit vs write_only: better on 5, worse on 3, tied on 0 of 8 topics. Mean difference +4.8 points (95% CI -4.4 to +15.8): NOT clearly different.

pipeline vs write_only: better on 4, worse on 4, tied on 0 of 8 topics. Mean difference +1.1 points (95% CI -8.7 to +12.7): NOT clearly different.

pipeline vs pre_edit: better on 2, worse on 4, tied on 2 of 8 topics. Mean difference -3.7 points (95% CI -9.1 to +1.5): NOT clearly different.

Pipeline: avg 0.75 revisions, 0 topics ended with unresolved issues
```

## How I checked the judge

My first judge was too lenient: it waved through plausible claims that no source stated. I labelled
56 claims by hand (21 from the no-search baseline and 35 from the pipeline) and compared:

| Judge | Agreed with my labels |
|---|---|
| First-pass judge (one yes/no pass over the whole article) | 37 of 56 (66%) |
| Strict judge (each claim checked on its own snippets) | 49 of 56 (88%) |

The first-pass judge was almost entirely wrong on the no-search baseline (it agreed on 8 of 21 claims). All numbers above use the strict judge.

## Limits

- The judge is a small model from the same family as the writer, and it still makes mistakes in both directions (about 3 in 10 of its "supported" verdicts on pipeline claims were ones I rejected).
- Each claim is checked against only its 2 best-matching snippets, so absolute scores are conservative. Compare arms with each other, not with 100%.
- Few topics, so read the confidence intervals, not just the averages. "Not clearly different" means exactly that.
- An editor step was found to drop citations and add unsupported claims. It now has guards (citations kept, output fact-checked again, fall back to the checked draft).
