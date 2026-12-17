# ContentFlow

    pip install -r requirements.txt
    copy .env.example .env        # then add your GROQ and TAVILY keys
    python test_wiring.py         # offline checks, no keys needed
    python test_app.py
    python test_loop.py; python test_eval.py
    streamlit run app.py          # the web app
    python main.py "How do vector databases work?"   # or the CLI

The article and research notes are saved in output/.

## Eval

    python evaluate.py --limit 3    # sanity check
    python evaluate.py              # 20 topics, resumes if interrupted

Results: eval_results/report.md. The judge is a different model (JUDGE_MODEL in .env,
default openai/gpt-oss-20b) and checks claims against the raw search results.

## Posting to LinkedIn (optional, always with your approval)

1. developers.linkedin.com -> create an app. In Products, add **Share on LinkedIn** and
   **Sign In with LinkedIn using OpenID Connect**.
2. In the app's Auth tab, add the redirect URL `http://localhost:8914/callback`.
3. Put the Client ID and Secret in `.env`, then run `python linkedin.py auth` once.
4. In the app, Social tab: edit the post, tick the approval box, click Post.

Blocked automatically: empty or over-long posts, unresolved fact-check issues, the same text
twice, and more than 5 posts a day.

## Deploying publicly (each visitor posts to their OWN LinkedIn)

Local use needs none of this. For a public site (e.g. Streamlit Community Cloud):

1. Push this folder to GitHub (`.env`, `.linkedin.json` and `secrets.toml` are git-ignored).
2. Create the app on share.streamlit.io, main file `app.py`.
3. In the app's **Secrets**, add:

       GROQ_API_KEY = "..."
       TAVILY_API_KEY = "..."
       LINKEDIN_CLIENT_ID = "..."
       LINKEDIN_CLIENT_SECRET = "..."
       LINKEDIN_REDIRECT_URI = "https://YOUR-APP.streamlit.app/"
       APP_SECRET = "any long random string"
       CONTENTFLOW_PUBLIC = "1"

4. In your LinkedIn app, Auth tab, add that exact `LINKEDIN_REDIRECT_URI` as a redirect URL.
5. Optional limits: `MAX_RUNS_PER_SESSION` (default 3), `MAX_RUNS_PER_DAY` (default 150).

In public mode: runs are not saved on the server, history lives in the visitor's tab, and each
visitor's LinkedIn token stays in their own session memory (never on disk, never shared).
