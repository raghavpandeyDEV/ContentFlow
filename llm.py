"""The one place that decides which AI provider the app uses.

    LLM_PROVIDER=groq     (default)  GROQ_API_KEY
    LLM_PROVIDER=gemini              GOOGLE_API_KEY (or GEMINI_API_KEY), model set by GEMINI_MODEL

Check your setup any time:   python llm.py          (one test call)
                             python llm.py models   (Gemini: which model names your key can use)
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).parent
GROQ_MAIN, GROQ_JUDGE = "openai/gpt-oss-120b", "openai/gpt-oss-20b"
GEMINI_DEFAULT = "gemini-2.5-flash"      # change with GEMINI_MODEL if your key shows a newer name


def provider() -> str:
    load_dotenv(HERE / ".env")
    p = os.getenv("LLM_PROVIDER", "groq").strip().lower()
    if p not in ("groq", "gemini"):
        raise ValueError(f"LLM_PROVIDER must be groq or gemini, not {p!r}")
    return p


def key_name() -> str:
    return "GROQ_API_KEY" if provider() == "groq" else "GOOGLE_API_KEY"


def has_key() -> bool:
    if provider() == "groq":
        return bool(os.getenv("GROQ_API_KEY"))
    return bool(os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))


def model_name(role: str = "main") -> str:
    if provider() == "groq":
        return GROQ_MAIN if role == "main" else os.getenv("JUDGE_MODEL", GROQ_JUDGE)
    main = os.getenv("GEMINI_MODEL", GEMINI_DEFAULT)
    return main if role == "main" else os.getenv("GEMINI_JUDGE_MODEL", main)


def make_model(role: str = "main", retries: int = 4, name: str | None = None, effort: str = "low"):
    """role is 'main' (writes, checks, edits) or 'judge' (the evaluation judge)."""
    name = name or model_name(role)
    if provider() == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
        return ChatGoogleGenerativeAI(model=name, temperature=0, max_retries=retries, google_api_key=key)
    from langchain_groq import ChatGroq
    kw = dict(model=name, temperature=0, max_retries=retries)
    if role == "main":
        return ChatGroq(**kw)
    kw["max_tokens"] = 8000                       # the judge's reasoning tokens count toward this
    try:
        return ChatGroq(**kw, reasoning_effort=effort)           # newer langchain-groq
    except Exception:
        return ChatGroq(**kw, model_kwargs={"reasoning_effort": effort})


def is_rate_limit(e: BaseException) -> bool:
    """True for a 'too many requests / daily quota' error from either provider."""
    while getattr(e, "exceptions", None):
        e = e.exceptions[0]
    text = f"{type(e).__name__} {e}".lower()
    return (getattr(e, "status_code", None) == 429 or getattr(e, "code", None) == 429
            or "ratelimit" in text or "resource_exhausted" in text or "resourceexhausted" in text
            or "429" in text and "quota" in text)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if not has_key():
        sys.exit(f"{key_name()} is missing from .env")
    if sys.argv[1:] == ["models"]:
        if provider() != "gemini":
            sys.exit("This list is for Gemini. Set LLM_PROVIDER=gemini first.")
        from google import genai
        client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))
        for m in client.models.list():
            if "generateContent" in (getattr(m, "supported_actions", None) or ["generateContent"]):
                print(m.name.replace("models/", ""))
        sys.exit(0)
    print(f"provider: {provider()}   model: {model_name()}")
    from agents import text
    print("reply:", text(make_model("main").invoke("Reply with the single word OK.")))
