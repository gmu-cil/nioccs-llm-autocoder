"""LLM calls that turn a prompt into a job title, for three providers.

Credentials come from the environment only:
    anthropic  ANTHROPIC_API_KEY
    openai     OPENAI_API_KEY
    vertex     Google Cloud application-default credentials
               (`gcloud auth application-default login`) and a project id

Each provider has a direct mode (one request per record). Anthropic and
OpenAI also have a batch mode (their Batch APIs, about half the price,
results usually within an hour, at most 24 hours).
"""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

from .pipeline import SYSTEM_PROMPT, clean_title


def _env(name):
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Set the {name} environment variable first.")
    return value


# ---------------------------------------------------------------- direct ---

def anthropic_title(prompt, model, temperature=None, max_tokens=4000):
    import anthropic
    client = anthropic.Anthropic(api_key=_env("ANTHROPIC_API_KEY"))
    params = {"model": model, "max_tokens": max_tokens, "system": SYSTEM_PROMPT,
              "messages": [{"role": "user", "content": prompt}]}
    if temperature is not None:
        params["temperature"] = temperature
    message = client.messages.create(**params)
    return next((b.text for b in message.content if b.type == "text"), "")


def openai_title(prompt, model, temperature=None):
    body = {"model": model, "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                                         {"role": "user", "content": prompt}]}
    if temperature is not None:
        body["temperature"] = temperature
    r = httpx.post("https://api.openai.com/v1/chat/completions", json=body, timeout=180,
                   headers={"Authorization": f"Bearer {_env('OPENAI_API_KEY')}"})
    r.raise_for_status()
    return r.json()["choices"][0]["message"].get("content") or ""


def _vertex_token():
    import google.auth
    import google.auth.transport.requests
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(google.auth.transport.requests.Request())
    return creds.token


def vertex_title(prompt, model, project, location="global", temperature=None, token=None):
    host = "aiplatform.googleapis.com" if location == "global" else f"{location}-aiplatform.googleapis.com"
    url = (f"https://{host}/v1/projects/{project}/locations/{location}/"
           f"publishers/google/models/{model}:generateContent")
    body = {"systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    if temperature is not None:
        body["generationConfig"] = {"temperature": temperature}
    r = httpx.post(url, json=body, timeout=180, headers={"Authorization": f"Bearer {token or _vertex_token()}"})
    r.raise_for_status()
    parts = r.json()["candidates"][0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


def run_direct(records, provider, model, temperature=None, project=None, location="global", workers=4):
    """Returns {custom_id: job title}. Failed requests are retried with backoff."""
    token = _vertex_token() if provider == "vertex" else None
    if provider == "vertex" and not project:
        raise SystemExit("--project is required for the vertex provider.")

    def one(rec):
        for attempt in range(5):
            try:
                if provider == "anthropic":
                    text = anthropic_title(rec["prompt"], model, temperature)
                elif provider == "openai":
                    text = openai_title(rec["prompt"], model, temperature)
                else:
                    text = vertex_title(rec["prompt"], model, project, location, temperature, token)
                return rec["custom_id"], clean_title(text)
            except Exception as e:  # network, rate limit, server error
                if attempt == 4:
                    print(f"{rec['custom_id']}: giving up ({type(e).__name__})")
                    return rec["custom_id"], ""
                time.sleep(3 * 2 ** attempt)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(one, records))


# ----------------------------------------------------------------- batch ---

def run_batch(records, provider, model, state_path, temperature=None, poll_seconds=60):
    """Submit once, remember the batch id in state_path, poll until done.
    Rerunning with the same state_path resumes polling instead of resubmitting."""
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    if provider == "anthropic":
        return _anthropic_batch(records, model, state, state_path, temperature, poll_seconds)
    if provider == "openai":
        return _openai_batch(records, model, state, state_path, temperature, poll_seconds)
    raise SystemExit(f"batch mode is not available for provider {provider}; use direct mode")


def _anthropic_batch(records, model, state, state_path, temperature, poll_seconds):
    import anthropic
    client = anthropic.Anthropic(api_key=_env("ANTHROPIC_API_KEY"))
    if "batch_id" not in state:
        requests = []
        for rec in records:
            params = {"model": model, "max_tokens": 4000, "system": SYSTEM_PROMPT,
                      "messages": [{"role": "user", "content": rec["prompt"]}]}
            if temperature is not None:
                params["temperature"] = temperature
            requests.append({"custom_id": rec["custom_id"], "params": params})
        batch = client.messages.batches.create(requests=requests)
        state = {"provider": "anthropic", "batch_id": batch.id, "model": model}
        state_path.write_text(json.dumps(state))
        print(f"submitted batch {batch.id} ({len(requests)} requests)")
    while (b := client.messages.batches.retrieve(state["batch_id"])).processing_status != "ended":
        print("waiting:", b.request_counts)
        time.sleep(poll_seconds)
    titles = {}
    for r in client.messages.batches.results(state["batch_id"]):
        if r.result.type == "succeeded":
            titles[r.custom_id] = clean_title(next((x.text for x in r.result.message.content if x.type == "text"), ""))
    return titles


def _openai_batch(records, model, state, state_path, temperature, poll_seconds):
    headers = {"Authorization": f"Bearer {_env('OPENAI_API_KEY')}"}
    api = "https://api.openai.com/v1"
    with httpx.Client(timeout=300, headers=headers) as c:
        if "batch_id" not in state:
            lines = []
            for rec in records:
                body = {"model": model, "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                                                     {"role": "user", "content": rec["prompt"]}]}
                if temperature is not None:
                    body["temperature"] = temperature
                lines.append(json.dumps({"custom_id": rec["custom_id"], "method": "POST",
                                         "url": "/v1/chat/completions", "body": body}))
            f = c.post(f"{api}/files", data={"purpose": "batch"},
                       files={"file": ("requests.jsonl", ("\n".join(lines) + "\n").encode(), "application/jsonl")})
            f.raise_for_status()
            b = c.post(f"{api}/batches", json={"input_file_id": f.json()["id"], "endpoint": "/v1/chat/completions",
                                                "completion_window": "24h"})
            b.raise_for_status()
            state = {"provider": "openai", "batch_id": b.json()["id"], "model": model}
            state_path.write_text(json.dumps(state))
            print(f"submitted batch {state['batch_id']} ({len(lines)} requests)")
        while True:
            b = c.get(f"{api}/batches/{state['batch_id']}").json()
            if b["status"] in ("completed", "failed", "expired", "cancelled"):
                break
            print("waiting:", b["status"], b.get("request_counts"))
            time.sleep(poll_seconds)
        if b["status"] != "completed" or not b.get("output_file_id"):
            raise SystemExit(f"batch ended with status {b['status']}")
        text = c.get(f"{api}/files/{b['output_file_id']}/content").text
    titles = {}
    for line in text.splitlines():
        r = json.loads(line)
        body = (r.get("response") or {}).get("body") or {}
        if body.get("choices"):
            titles[r["custom_id"]] = clean_title(body["choices"][0]["message"].get("content") or "")
    return titles
