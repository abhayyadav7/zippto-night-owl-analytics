import re, os
import numpy as np

ROLES = {
    "Quality": (
        "duplicate|missing|clean|inconsisten",
        "Explain quality failures and propose reviewable cleaning checks.",
    ),
    "SQL": (
        "sql|join|query|select",
        "Explain schema, suggest read-only SQL patterns and inspect join cardinality, costs and correctness.",
    ),
    "Visualization": (
        "chart|visual|axis|layout",
        "Recommend chart types and layout. Check scale, truncation and misleading comparisons.",
    ),
    "ML": (
        "forecast|leakage|model|prediction",
        "Recommend models and explain validation, leakage, uncertainty and short histories.",
    ),
    "Report": (
        "memo|report|structure",
        "Organize verified findings. Flag unclear wording or missing evidence.",
    ),
    "Validation": (
        "validate|check|evidence|verify",
        "Reconcile calculations. List contradictions and unsupported claims.",
    ),
    "Business": (
        "profit|margin|scenario",
        "Interpret approved metrics and compare decision assumptions. Separate possible drivers from causes.",
    ),
}


def route(prompt, role="Auto"):
    if role != "Auto":
        return role
    return next(
        (k for k, (p, _) in ROLES.items() if re.search(p, prompt, re.I)), "Business"
    )


def chunks(documents):
    return [
        (f"{name} #{i//900+1}", text[i : i + 1000])
        for name, text in documents.items()
        for i in range(0, len(text), 900)
        if text[i : i + 1000].strip()
    ]


def index(docs, semantic):
    data = chunks(docs)
    if not data:
        raise ValueError("Select nonempty evidence")
    if len(data) > 1500:
        raise ValueError("Narrow indexing to 1,500 chunks")
    if semantic:
        from sentence_transformers import SentenceTransformer
        import faiss

        model = SentenceTransformer(
            os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
            local_files_only=True,
        )
        vectors = model.encode([v for _, v in data], normalize_embeddings=True)
        idx = faiss.IndexFlatIP(vectors.shape[1])
        idx.add(vectors)
        return data, model, idx
    return data, None, None


def retrieve(cache, q):
    data, model, idx = cache
    if model is not None:
        score, ids = idx.search(
            model.encode([q], normalize_embeddings=True), min(4, len(data))
        )
        return [data[i] for i, v in zip(ids[0], score[0]) if v > 0]
    terms = set(re.findall(r"\w+", q.lower()))
    ranked = sorted(
        (
            (len(terms & set(re.findall(r"\w+", text.lower()))), i)
            for i, (_, text) in enumerate(data)
        ),
        reverse=True,
    )
    return [data[i] for score, i in ranked[:4] if score]


def respond(messages, provider):
    import requests

    if provider == "Gemini":
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise ValueError("Missing configuration")
        import json

        r = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            + os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
            + ":generateContent",
            headers={"x-goog-api-key": key},
            json={"contents": [{"parts": [{"text": json.dumps(messages)}]}]},
            timeout=45,
            allow_redirects=False,
        )
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    if os.getenv("ENABLE_OLLAMA") != "1":
        raise ValueError("Local provider disabled")
    r = requests.post(
        "http://127.0.0.1:11434/api/chat",
        json={
            "model": os.getenv("OLLAMA_MODEL", "llama3.2"),
            "messages": messages,
            "stream": False,
        },
        timeout=90,
        allow_redirects=False,
    )
    r.raise_for_status()
    return r.json()["message"]["content"]
