"""Offline: the provider switch picks the right model class, name and key, and spots rate limits."""
import os

import llm

for k in ("LLM_PROVIDER", "GROQ_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY", "GEMINI_MODEL", "GEMINI_JUDGE_MODEL", "JUDGE_MODEL"):
    os.environ.pop(k, None)
os.environ["GROQ_API_KEY"] = "x"
assert llm.provider() == "groq" and llm.key_name() == "GROQ_API_KEY" and llm.has_key()
m = llm.make_model("main")
assert type(m).__name__ == "ChatGroq" and m.model_name == "openai/gpt-oss-120b" and m.temperature < 1e-6   # the library stores 0 as 1e-8
j = llm.make_model("judge")
assert j.model_name == "openai/gpt-oss-20b" and j.max_tokens == 8000

os.environ.update(LLM_PROVIDER="gemini")
assert llm.key_name() == "GOOGLE_API_KEY" and not llm.has_key()            # the Groq key does not count
os.environ["GEMINI_API_KEY"] = "y"                                          # the alias is accepted
assert llm.has_key()
g = llm.make_model("main", retries=7)
assert type(g).__name__ == "ChatGoogleGenerativeAI" and g.model == llm.GEMINI_DEFAULT and g.max_retries == 7 and g.temperature == 0
os.environ.update(GEMINI_MODEL="gemini-test-main", GEMINI_JUDGE_MODEL="gemini-test-judge")
assert llm.make_model("main").model == "gemini-test-main" and llm.make_model("judge").model == "gemini-test-judge"
assert llm.make_model("judge", name="custom").model == "custom"

os.environ["LLM_PROVIDER"] = "openai"
try:
    llm.provider()
    raise SystemExit("accepted an unknown provider")
except ValueError:
    pass

class Quota(Exception):
    code = 429
class Plain(Exception):
    pass
assert llm.is_rate_limit(Quota("x")) and llm.is_rate_limit(Plain("RESOURCE_EXHAUSTED: quota exceeded"))
assert llm.is_rate_limit(ExceptionGroup("g", [Quota("x")])) and not llm.is_rate_limit(Plain("bad json"))
os.environ.pop("LLM_PROVIDER")
print("llm ok")
