#!/usr/bin/env python3
"""LLM client — OpenAI when OPENAI_API_KEY is set, else a clearly-labelled
rule-based fallback (regex + keywords). The fallback is NOT a real LLM.
All outputs carry "mode" so a demo run can never be mistaken for real LLM output.
"""
import json
import os
import re
import urllib.request

MODEL = "gpt-4o-mini"


class LLMClient:
    def __init__(self):
        self.api_key = os.environ.get("OPENAI_API_KEY", "")
        self.mode = "openai" if self.api_key else "rule_based_fallback"

    # -- low-level OpenAI call (JSON mode) ---------------------------------
    def _call_openai(self, system, user):
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps({
                "model": MODEL, "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": user}],
            }).encode(),
            headers={"Authorization": f"Bearer {self.api_key}",
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(json.loads(r.read())["choices"][0]["message"]["content"])

    # -- invoice extraction --------------------------------------------------
    def extract_invoice(self, text, fname):
        if self.mode == "openai":
            out = self._call_openai(
                "Ekstrak invoice ke JSON: fields {doc_type, nomor, tanggal, vendor, "
                "total, jatuh_tempo, items:[{nama, jumlah, harga_satuan}]}, "
                "confidence 0-1, needs_human_review bool. Jawab JSON saja.",
                text)
            out["mode"] = "openai"
            return out
        return fallback_extract_invoice(text, fname)

    # -- SOP / doc Q&A (retrieval already done by search.py) -----------------
    def answer_doc(self, question, retrieved):
        if self.mode == "openai":
            ctx = "\n\n".join(f"[{d['source']}] {d['text']}" for d in retrieved)
            out = self._call_openai(
                "Jawab pertanyaan hanya dari konteks yang diberikan, bahasa Indonesia. "
                "JSON: {answer, citations:[nama file], confidence}. "
                "Kalau konteks tidak cukup, jawab tidak tahu.",
                f"Pertanyaan: {question}\n\nKonteks:\n{ctx}")
            out["mode"] = "openai"
            return out
        return fallback_answer_doc(question, retrieved)

    # -- report draft ---------------------------------------------------------
    def draft_report(self, summary_text):
        if self.mode == "openai":
            out = self._call_openai(
                "Buat draf laporan operasional singkat (bahasa Indonesia) dari ringkasan "
                "data ini. JSON: {title, body, highlights:[...], needs_human_review: true}. "
                "Draf selalu butuh review manusia sebelum dikirim.",
                summary_text)
            out["mode"] = "openai"
            return out
        return {
            "title": "Draf Laporan Operasional — Desember 2026",
            "body": ("Berdasarkan data penjualan Desember 2026, kategori APAR menyumbang "
                     "porsi terbesar dari total penjualan pada sample ini. Detail angka "
                     "ada di ringkasan terlampir; draf ini wajib direview manusia sebelum "
                     "dipakai untuk keputusan."),
            "highlights": [summary_text],
            "needs_human_review": True,
            "mode": "rule_based_fallback",
        }


def _money(text):
    m = re.search(r"Total:\s*Rp\s*([\d\.,]+)", text)
    if not m:
        return None
    # A total containing "?" (e.g. "Rp 8.???.000") is unreadable, not a value.
    if "?" in text[m.start():m.end() + 10]:
        return None
    return f"Rp {m.group(1)}"


def fallback_extract_invoice(text, fname):
    nomor = re.search(r"Nomor:\s*(\S+)", text)
    tanggal = re.search(r"Tanggal:\s*(\S+)", text)
    vendor = re.search(r"Vendor:\s*(.+)", text)
    total = _money(text)
    ambiguous = "?" in text or "tidak terbaca" in text or "tidak jelas" in text
    items = []
    for line in text.splitlines():
        m = re.match(r"-\s*(.+?)\s+—\s+(\d+)\s+unit\s+—\s*Rp\s*([\d\.,]+)/unit", line.strip())
        if m:
            items.append({"nama": m.group(1), "jumlah": int(m.group(2)),
                          "harga_satuan": m.group(3)})
    confidence = 0.45 if ambiguous else 0.92
    return {
        "fields": {
            "doc_type": "invoice",
            "nomor": nomor.group(1) if nomor and "?" not in nomor.group(1) else None,
            "tanggal": tanggal.group(1) if tanggal and "?" not in tanggal.group(1) else None,
            "vendor": vendor.group(1).strip() if vendor else None,
            "total": total if total and "?" not in total else None,
            "items": items,
        },
        "confidence": confidence,
        "needs_human_review": ambiguous or total is None,
        "mode": "rule_based_fallback",
    }


STOPWORDS = {"berapa", "yang", "harus", "diapakan", "apa", "siapa", "kapan",
             "bagaimana", "adalah", "dan", "atau", "di", "ke", "dari", "untuk"}


def fallback_answer_doc(question, retrieved):
    if not retrieved:
        return {"answer": "Tidak ditemukan di dokumen internal.",
                "citations": [], "confidence": 0.2,
                "mode": "rule_based_fallback"}
    top = retrieved[0]
    qtok = {t for t in __import__("re").findall(r"[a-z0-9]+", question.lower())
            if t not in STOPWORDS}
    # Pick the lines that actually share terms with the question.
    lines = [s.strip() for s in top["text"].split("\n") if s.strip()]
    scored = []
    for line in lines:
        lt = set(__import__("re").findall(r"[a-z0-9]+", line.lower()))
        scored.append((len(qtok & lt), line))
    scored.sort(key=lambda x: x[0], reverse=True)
    best = [line for n, line in scored if n > 0][:2]
    answer = " ".join(best) if best else lines[1] if len(lines) > 1 else lines[0]
    # Confidence is the retrieval score, capped at 0.95 for the fallback.
    confidence = round(min(top["score"] / 5.0, 0.95), 2)
    return {"answer": answer, "citations": [top["source"]],
            "confidence": confidence,
            "mode": "rule_based_fallback"}


# Backwards-compatible alias used by older callers.
fallback_extract_document = fallback_extract_invoice
