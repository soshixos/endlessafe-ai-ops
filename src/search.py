#!/usr/bin/env python3
"""Internal document search: TF-IDF retrieval (stdlib) + a Redis-like cache.

Why Redis is named in the job tags: the production design caches
embeddings / retrieval results in Redis so repeated SOP questions do not
re-run retrieval or the LLM. This module ships a RedisCache class with the
same GET/SETEX interface; in the demo it is backed by an in-memory dict
(no server needed). Swap `RedisCache()` for a real redis client
(`redis.Redis(...)`) — the call sites do not change — when a Redis
server is available. See README for the exact swap.
"""
import math
import re
import time
from collections import Counter


def _tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


class TfIdfIndex:
    """Small TF-IDF index over plain-text docs. Deterministic, stdlib only."""

    def __init__(self, docs):
        # docs: list of {"source": str, "text": str}
        self.docs = docs
        self.df = Counter()
        for d in docs:
            for tok in set(_tokens(d["text"])):
                self.df[tok] += 1
        self.n = len(docs)

    def search(self, query, top_k=3):
        qtok = _tokens(query)
        scored = []
        for d in self.docs:
            toks = _tokens(d["text"])
            tf = Counter(toks)
            score = 0.0
            for q in qtok:
                if q in tf:
                    idf = math.log((self.n + 1) / (self.df[q] + 1)) + 1
                    # raw count (not length-normalised): on short SOP docs
                    # this ranks the doc that actually mentions the query
                    # terms most, instead of the shortest doc.
                    score += tf[q] * idf
            # small bonus for exact phrase overlap
            if query.lower()[:12] in d["text"].lower():
                score += 0.05
            scored.append({"source": d["source"], "text": d["text"],
                           "score": round(score, 4)})
        scored.sort(key=lambda x: x["score"], reverse=True)
        return [s for s in scored if s["score"] > 0][:top_k]


class RedisCache:
    """Redis-compatible cache interface, in-memory backend for the demo.

    Methods mirror redis-py: get / setex / exists. A real deployment
    replaces the backend with redis.Redis(host=..., decode_responses=True)
    and keeps these three calls unchanged.
    """

    def __init__(self, ttl_seconds=3600):
        self._store = {}
        self._ttl = ttl_seconds
        self.backend = "memory (demo — swap to redis.Redis in production)"

    def get(self, key):
        entry = self._store.get(key)
        if not entry:
            return None
        value, expires = entry
        if time.time() > expires:
            del self._store[key]
            return None
        return value

    def setex(self, key, ttl, value):
        self._store[key] = (value, time.time() + ttl)

    def exists(self, key):
        return self.get(key) is not None
