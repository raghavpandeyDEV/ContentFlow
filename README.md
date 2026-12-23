# ContentFlow

A multi-agent app that researches a topic, writes a **cited** article, fact-checks it, deletes any claim it cannot support, and turns it into social posts. Posting to LinkedIn is optional and always needs your approval.

**Live demo:** _add your Streamlit link_ · **Demo video:** _add your link_ · **Results:** [RESULTS.md](RESULTS.md)

![screenshot](docs/screenshot-generate.png)

## Why

AI tools write confident text with no proof. ContentFlow makes every sentence point to a source it really retrieved, and removes what it cannot back up. Plain code, not another model, enforces the rules.

## How it works

```mermaid
flowchart LR
  T[Topic] --> R[Research<br/>plan, search, extract facts]
  R --> W[Write<br/>cited article]
  W --> C{Fact-check}
  C -- unsupported claims --> V[Revise]
  V --> C
  C -- clean or out of rounds --> S[Remove unsupported sentences]
  S --> E[Edit + re-check]
  E --> P[Social posts]
  P --> A[You approve]
  A --> L[LinkedIn]
```

| Step | What it does | What keeps it safe |
|---|---|---|
| Research | The model plans queries, code runs them through an MCP search tool (Tavily), the model extracts numbered facts | A fact is dropped unless its link really appeared in the results |
| Write | Article from the facts only, with `[n]` citations | Told to add nothing from memory |
| Fact-check | A model lists unsupported claims (validated JSON) | Code also checks every `[n]` and every source link |
| Revise | Rewrites or deletes flagged sentences, at most 2 rounds | Sentences still unsupported afterwards are deleted |
| Edit | Polishes wording | Rejected if it breaks or drops citations, or fails a second fact-check |
| Social | LinkedIn post, thread, summary | Length limits enforced in code |
| Publish | Official LinkedIn API (OAuth 2.0) | Only after you edit and approve. Duplicate, length and daily limits |

Design choices worth knowing:

- **The model never calls the search tool or the posting tool itself.** Early on, tool calls came back malformed, so the model only plans and summarises while code does the work. It also means text from a web page can never trick the model into posting.
- **Each visitor posts to their own LinkedIn** on the public site. Tokens live only in that visitor's session memory, and the login state is signed so forged callbacks are refused.

## Evaluation

I compared no-search writing, research + write, the fact-check loop, and the full pipeline, judged claim by claim against the retrieved sources. I first found my judge was too lenient, checked it against 56 claims I labelled by hand, and replaced it with a stricter one. Full method, numbers, confidence intervals and limits are in [RESULTS.md](RESULTS.md).

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env        # add GROQ_API_KEY and TAVILY_API_KEY
python -m streamlit run app.py
```

Tests need no keys or internet: `python test_app.py`, `test_linkedin.py`, `test_service.py`, `test_loop.py`, `test_wiring.py`, `test_eval.py`, `test_stats.py`.

LinkedIn posting (optional): create a LinkedIn developer app, add the products **Share on LinkedIn** and **Sign In with LinkedIn using OpenID Connect**, add `LINKEDIN_CLIENT_ID` and `LINKEDIN_CLIENT_SECRET`, then run `python linkedin.py auth` once.

## Configuration

| Name | Purpose |
|---|---|
| `GROQ_API_KEY`, `TAVILY_API_KEY` | Models (Groq by default) and web search |
| `LLM_PROVIDER` | `groq` (default) or `gemini` |
| `GOOGLE_API_KEY`, `GEMINI_MODEL` | Used when `LLM_PROVIDER=gemini`. Run `python llm.py models` to see the names your key can use |
| `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET` | Your LinkedIn app |
| `CONTENTFLOW_PUBLIC=1` | Public mode: nothing saved on the server, each visitor connects their own LinkedIn |
| `LINKEDIN_REDIRECT_URI`, `APP_SECRET` | Public mode: the app's address, and a random string that signs the login link |
| `MAX_RUNS_PER_SESSION`, `MAX_RUNS_PER_DAY` | Public mode cost limits (3 and 150) |
| `LINKEDIN_DAILY_CAP` | Posts per person per day (5) |

## Deploy (Streamlit Community Cloud)

Push to GitHub, create the app on share.streamlit.io with `app.py` as the main file, and paste the settings above into **Secrets**. Then add the app's real address as a redirect URL in your LinkedIn app and in `LINKEDIN_REDIRECT_URI`. Never commit `.env`, `.linkedin.json` or `secrets.toml`.

## Project layout

`app.py` entry and menu · `views/` the three pages · `ui.py` theme · `service.py` runs the pipeline · `graph.py` the agent flow (LangGraph) · `agents.py` prompts and all safety checks · `search_server.py` the MCP search tool · `linkedin.py` login and posting · `evaluate.py`, `grounding.py`, `stats.py`, `audit_judge.py` the evaluation · `test_*.py` offline tests.

## Limits

About 2 to 3 minutes per article. Free-tier API limits cap daily use. The evaluation covers a small number of topics and uses a small judge model from the same family as the writer. See [RESULTS.md](RESULTS.md).

**Built with** Python, LangGraph, Groq (gpt-oss) or Gemini, MCP, Tavily, Streamlit, Pydantic and the LinkedIn API.
