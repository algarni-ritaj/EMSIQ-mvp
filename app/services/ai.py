"""Optional AI wording through the OpenAI API (standard library only).

Off unless OPENAI_API_KEY is set. Any error returns None so callers use the
template text.
"""

import json
import urllib.request

SYSTEM_PROMPT = (
    "You reword emergency clinical facts for a paramedic. Use only the facts given. "
    "Do not add any fact, number, medicine, diagnosis or advice. Do not give instructions. "
    "Keep every allergy and every blood thinner. Write at most two short sentences in plain English."
)


def reword(settings, facts: str) -> str | None:
    if settings.ai_mode != "openai" or not settings.openai_api_key:
        return None
    body = json.dumps(
        {
            "model": settings.openai_model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": facts},
            ],
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return payload["choices"][0]["message"]["content"].strip()
    except Exception:
        return None
