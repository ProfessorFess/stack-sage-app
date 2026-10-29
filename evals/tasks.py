"""Small one-off tasks the overnight runner can execute: `python -m evals.tasks <name>`."""
import sys


def ping() -> None:
    from openai import OpenAI
    from stack_sage.config import get_settings

    s = get_settings()
    client = OpenAI(api_key=s.OPENAI_API_KEY)
    names = sorted(m.id for m in client.models.list().data)
    print("openai ok;", len(names), "models")
    print("\n".join(n for n in names if n.startswith(("gpt-", "o"))))


if __name__ == "__main__":
    globals()[sys.argv[1] if len(sys.argv) > 1 else "ping"]()
