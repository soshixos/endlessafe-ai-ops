#!/usr/bin/env python3
"""AI Ops — demo end-to-end (stdlib only, no API key needed).

    python3 src/main.py --demo            # all 4 workflows
    python3 src/main.py --workflow search # 1. pencarian dokumen internal (RAG + Redis cache)
    python3 src/main.py --workflow invoice# 2. ekstraksi invoice
    python3 src/main.py --workflow report # 3. draf laporan operasional
    python3 src/main.py --workflow eval   # 4. evaluasi akurasi / latensi / biaya

Workflows map 1:1 to the common tasks of an internal AI Engineer:
internal doc search, invoice extraction, report drafting, and
accuracy / latency / cost evaluation with human review.
Without OPENAI_API_KEY the LLM steps use the rule-based fallback in
llm.py — labelled clearly, NOT a real LLM. Outputs land in outputs/.
"""
import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from llm import LLMClient, fallback_extract_invoice  # noqa: E402
from search import TfIdfIndex, RedisCache  # noqa: E402
from security import can_access, can_approve, redact_pii, audit_event  # noqa: E402
from validate import validate_invoice, validate_answer, validate_report  # noqa: E402
from retry import run_with_retry, AlertLog  # noqa: E402
from cost import CostTracker  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "outputs")
RUN_ID = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

# Classification of each SOP doc (demo): supplier pricing is confidential
# (staff must be denied it — see audit log), the rest internal.
DOC_CLASS = {"sop-apar-inspeksi.md": "internal",
             "sop-pengiriman-safety-equipment.md": "internal",
             "sop-penanganan-komplain.md": "internal",
             "sop-harga-supplier.md": "confidential"}
ACTOR_ROLE = "staff"  # demo actor; change to supervisor/admin to see access change

QUESTIONS = [
    "Berapa lama maksimal komplain pelanggan harus ditanggapi?",
    "APAR yang tidak lolos inspeksi harus diapakan?",
    "Pesanan di atas Rp 10 juta harus disetujui siapa sebelum dikirim?",
]


def read(rel):
    with open(os.path.join(DATA, rel), encoding="utf-8") as f:
        return f.read()


def write_json(name, obj):
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return path


def workflow_search(llm, cache, alerts, costs, audit):
    print("\n== Workflow 01: Pencarian Dokumen Internal (RAG + cache) ==")
    docs = []
    for fname in sorted(os.listdir(os.path.join(DATA, "sop"))):
        docs.append({"source": fname, "text": read(f"sop/{fname}")})
    index = TfIdfIndex(docs)
    answers, hits, misses = [], 0, 0
    for q in QUESTIONS:
        key = f"sop_q:{q}"
        cached = cache.get(key)
        if cached is not None:
            hits += 1
            result = json.loads(cached)
            result["cache"] = "hit"
        else:
            misses += 1
            t0 = time.time()
            retrieved = index.search(q)
            # Access control: drop docs the actor may not read, audit it.
            visible = []
            for d in retrieved:
                allowed = can_access(ACTOR_ROLE, DOC_CLASS.get(d["source"], "internal"))
                audit.append(audit_event(ACTOR_ROLE, "read", d["source"], allowed))
                if allowed:
                    visible.append(d)
            result = run_with_retry(lambda qq=q, vv=visible: llm.answer_doc(qq, vv),
                                    alert_log=alerts, label="sop_answer")
            result["retrieval_score"] = visible[0]["score"] if visible else 0
            result["latency_s"] = round(time.time() - t0, 3)
            result["cache"] = "miss"
            cache.setex(key, 3600, json.dumps(result, ensure_ascii=False))
        costs.record("sop_qa", q, json.dumps(result, ensure_ascii=False),
                     result.get("mode", "unknown"))
        ok, errors = validate_answer(result)
        if not ok:
            alerts.alert(f"validasi jawaban gagal: {errors}", level="error")
        entry = {"run_id": RUN_ID, "question": q, "answer": result["answer"],
                 "citations": result["citations"],
                 "confidence": result.get("confidence"),
                 "retrieval_score": result.get("retrieval_score"),
                 "cache": result["cache"], "latency_s": result.get("latency_s"),
                 "mode": result.get("mode"), "valid": ok}
        answers.append(entry)
        print(f"  Q: {q}\n     A: {entry['answer'][:110]}... [{entry['citations']}] "
              f"cache={entry['cache']}")
    print(f"  Cache: {hits} hit / {misses} miss (backend: {cache.backend})")
    return answers, {"hits": hits, "misses": misses}


def workflow_invoice(llm, alerts, costs):
    print("\n== Workflow 02: Ekstraksi Invoice ==")
    rows, approvals = [], []
    for fname in sorted(os.listdir(os.path.join(DATA, "invoices"))):
        text = read(f"invoices/{fname}")
        t0 = time.time()
        result = run_with_retry(
            lambda t=text, f=fname: llm.extract_invoice(t, f),
            fallback_fn=lambda t=text, f=fname: fallback_extract_invoice(t, f),
            alert_log=alerts, label=f"extract:{fname}")
        latency = round(time.time() - t0, 3)
        costs.record(f"invoice:{fname}", text,
                     json.dumps(result, ensure_ascii=False),
                     result.get("mode", "unknown"))
        ok, errors = validate_invoice(result)
        status = ("approved_auto" if (ok and not result.get("needs_human_review"))
                  else "needs_human_review")
        if not ok:
            alerts.alert(f"validasi {fname} gagal: {errors}", level="error")
        row = {"run_id": RUN_ID, "file": fname,
               "nomor": result["fields"].get("nomor"),
               "tanggal": result["fields"].get("tanggal"),
               "vendor": result["fields"].get("vendor"),
               "total": result["fields"].get("total"),
               "items": result["fields"].get("items"),
               "confidence": result.get("confidence"),
               "latency_s": latency, "mode": result.get("mode"),
               "status": status, "validation_errors": "; ".join(errors)}
        rows.append(row)
        if status == "needs_human_review":
            approvals.append({"type": "invoice_review", "file": fname,
                              "reason": "confidence < 0,8 atau validasi gagal",
                              "fields": result["fields"],
                              "confidence": result.get("confidence"),
                              "approver_role_required": "supervisor",
                              "can_current_actor_approve": can_approve(ACTOR_ROLE),
                              "status": "pending"})
        print(f"  {fname}: {row['nomor']} | {row['total']} | "
              f"conf={row['confidence']} | {status}")
    return rows, approvals


def workflow_report(llm, alerts, costs):
    print("\n== Workflow 03: Draf Laporan Operasional ==")
    rows = list(csv.DictReader(open(os.path.join(DATA, "ops/penjualan-des-2026.csv"),
                                    encoding="utf-8")))
    total = sum(int(r["total"]) for r in rows)
    by_cat = {}
    for r in rows:
        by_cat[r["kategori"]] = by_cat.get(r["kategori"], 0) + int(r["total"])
    summary = (f"Total penjualan sample Des 2026: Rp {total:,}. "
               f"Per kategori: {by_cat}. Baris data: {len(rows)}.")
    result = run_with_retry(lambda: llm.draft_report(summary),
                            alert_log=alerts, label="draft_report")
    costs.record("report", summary, json.dumps(result, ensure_ascii=False),
                 result.get("mode", "unknown"))
    ok, errors = validate_report(result)
    if not ok:
        alerts.alert(f"validasi draf laporan gagal: {errors}", level="error")
    entry = {"run_id": RUN_ID, "summary": summary, "title": result["title"],
             "body": result["body"], "highlights": result["highlights"],
             "needs_human_review": result["needs_human_review"],
             "mode": result.get("mode"), "valid": ok,
             "status": "draft_pending_review"}
    print(f"  {entry['title']} — total sample Rp {total:,} — status: draft_pending_review")
    return entry


def workflow_eval():
    """Accuracy / latency / cost on the labelled sample set.

    Expected values are written in the sample files themselves; this is a
    demo-set check, not a production accuracy claim.
    """
    print("\n== Workflow 04: Evaluasi (akurasi / latensi / biaya) ==")
    expected = {"invoice-01-apar.txt": ("INV-2026-1142", "Rp 32.745.000"),
                "invoice-02-helmet.txt": ("INV-2026-1143", "Rp 19.369.500")}
    rows = json.load(open(os.path.join(OUT, "invoices_extracted.json"),
                          encoding="utf-8")) if os.path.exists(
        os.path.join(OUT, "invoices_extracted.json")) else []
    correct = sum(1 for r in rows
                  if expected.get(r["file"]) == (r["nomor"], r["total"]))
    n = len(expected)
    lat = [r["latency_s"] for r in rows if r.get("latency_s") is not None]
    result = {"labelled_invoices": n,
              "extraction_accuracy": round(correct / n, 2) if n else None,
              "mean_latency_s": round(sum(lat) / len(lat), 3) if lat else None,
              "note": "Akurasi dihitung pada sample berlabel (2 invoice jelas). "
                      "Invoice ambigu sengaja dibuat untuk menguji human-review, "
                      "bukan untuk dihitung sebagai benar/salah."}
    print(f"  Akurasi ekstraksi sample: {result['extraction_accuracy']} "
          f"({correct}/{n}) | latensi rata-rata: {result['mean_latency_s']}s")
    return result


def main():
    ap = argparse.ArgumentParser(description="AI Ops demo")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--workflow", choices=["search", "invoice", "report", "eval"])
    args = ap.parse_args()
    if not args.demo and not args.workflow:
        ap.error("use --demo or --workflow search|invoice|report|eval")

    os.makedirs(OUT, exist_ok=True)
    llm = LLMClient()
    cache, alerts, costs = RedisCache(), AlertLog(), CostTracker()
    audit = []
    print(f"Run {RUN_ID} | LLM mode: {llm.mode}"
          + (" (no API key — rule-based fallback, NOT a real LLM)"
             if llm.mode == "rule_based_fallback" else "")
          + f" | actor role: {ACTOR_ROLE}")
    # PII redaction demo (job requirement: data protection)
    sample_pii = "Pelanggan Budi (NIK 3273010101900001, HP 081234567890, budi@mail.com)"
    print(f"Redaksi PII demo: {redact_pii(sample_pii)}")

    which = ["search", "invoice", "report", "eval"] if args.demo else [args.workflow]
    answers, invoices, approvals, report, evaluation = [], [], [], None, None
    cache_stats = {}
    if "search" in which:
        answers, cache_stats = workflow_search(llm, cache, alerts, costs, audit)
    if "invoice" in which:
        invoices, approvals = workflow_invoice(llm, alerts, costs)
    if "report" in which:
        report = workflow_report(llm, alerts, costs)
    if invoices:
        write_json("invoices_extracted.json", invoices)
    if approvals or "invoice" in which:
        write_json("approvals.json", approvals)
    if answers:
        write_json("sop_answers.json", answers)
    if report:
        write_json("report_draft.json", report)
    if "eval" in which:
        # eval reads invoices_extracted.json, so run invoice first if needed
        if not invoices and os.path.exists(os.path.join(OUT, "invoices_extracted.json")):
            pass
        elif not invoices:
            invoices, approvals = workflow_invoice(llm, alerts, costs)
            write_json("invoices_extracted.json", invoices)
            write_json("approvals.json", approvals)
        evaluation = workflow_eval()
        write_json("eval_report.json", evaluation)

    run_log = {"run_id": RUN_ID, "llm_mode": llm.mode,
               "workflows_run": which, "actor_role": ACTOR_ROLE,
               "docs_searched": len(answers), "invoices_processed": len(invoices),
               "approvals_pending": len(approvals),
               "report_drafted": report is not None,
               "cache": cache_stats, "audit_events": audit,
               "alerts": alerts.alerts}
    write_json("run_log.json", run_log)
    write_json("cost_report.json", costs.summary())
    print(f"\nDone. search={len(answers)} invoices={len(invoices)} "
          f"pending_approvals={len(approvals)} alerts={len(alerts.alerts)}")
    print(f"Outputs in {OUT}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
