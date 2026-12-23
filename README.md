🌐 Live demo: https://soshixos.github.io/endlessafe-ai-ops/
🔗 GitHub: https://github.com/soshixos/endlessafe-ai-ops

# Endlessafe AI Ops — Prototipe

> **English summary:** A working prototype of an internal AI assistant for a
> fire-protection & safety-equipment distributor: internal document search
> (TF-IDF RAG + Redis-style cache), invoice extraction to structured JSON,
> operational report drafting, and an accuracy / latency / cost evaluation
> harness — with human-in-the-loop review, role-based access control, and
> PII redaction. Built December 2026 by Yuni Agung Saputra to demonstrate
> AI Engineer skills for the AI Engineer role at PT Endlessafe Sinergi
> Safetindo (Glints, Bintaro, Tangerang Selatan, Rp 5–7 jt, Hybrid).
> It is a prototype — not employment, not production, and not real company data.

## Penjelasan jujur (baca dulu)

Prototipe ini dibuat **Desember 2026** sebagai bukti skill untuk melamar
**AI Engineer — PT Endlessafe Sinergi Safetindo**.
Prototipe ini **BUKAN**:
- pengalaman kerja di PT Endlessafe atau perusahaan manapun,
- sistem produksi yang sedang berjalan,
- data operasional nyata (semua SOP, invoice, dan data penjualan di `data/`
  adalah sample fiktif yang saya tulis untuk keperluan demo).

Yang **BENAR** dari prototipe ini:
- Kode Python (stdlib saja) yang benar-benar dijalankan — output di `outputs/`
  dihasilkan dari run nyata, bukan ditulis tangan.
- 4 workflow yang memetakan langsung ke tugas di lowongan.
- Test otomatis (stdlib unittest) yang lolos.

## Lowongan → bukti di prototipe

| Persyaratan / tugas lowongan | Bukti di prototipe |
|---|---|
| Pendidikan min Diploma; pengalaman 1–3 th AI/ML | S1 Agroteknologi (Jan 2026, di atas minimum). Pengalaman formal 1–3 th **belum ada** — prototipe ini bukti kerja praktiknya, bukan klaim pengalaman |
| Python + pustaka AI/ML | `src/` Python; TF-IDF retrieval, validasi, dan evaluasi diimplementasi sendiri (stdlib, tanpa dependensi) |
| Integrasi sistem via API | `src/api.py` — endpoint HTTP `/health`, `/search`, `/extract` (stdlib `http.server`); role dibaca dari header `X-Role` |
| Keamanan data | `src/security.py` — RBAC staff/supervisor/admin, klasifikasi public/internal/confidential, redaksi PII (NIK, HP, email), audit log |
| Pencarian dokumen internal | Workflow 01 — RAG atas 3 SOP, jawaban dengan citation |
| Ekstraksi data dari invoice / dokumen operasional | Workflow 02 — invoice → JSON terstruktur (nomor, tanggal, vendor, total, items) |
| Penyusunan draf laporan | Workflow 03 — draf laporan dari CSV penjualan, selalu `draft_pending_review` |
| Otomatisasi alur kerja | `src/main.py --demo` menjalankan keempat workflow end-to-end |
| Uji akurasi, konsistensi, waktu respons, biaya | Workflow 04 — `eval_report.json` (akurasi sample, latensi rata-rata) + `cost_report.json` (estimasi token/biaya per langkah) |
| Mekanisme pemeriksaan manusia | Confidence < 0,8 atau validasi gagal → `approvals.json` (status `pending`, hanya supervisor/admin yang boleh menyetujui) |
| Redis (tag skill lowongan) | `src/search.py` — `RedisCache` dengan interface GET/SETEX yang sama dengan redis-py; backend demo in-memory, tinggal ganti ke `redis.Redis(...)` bila ada server Redis |
| Computer Vision / NLP / Deep Learning (tag skill) | **Tidak diklaim.** Tag ini ada di lowongan, tapi prototipe ini fokus ke NLP/RAG + ekstraksi dokumen — yang sesuai tugasnya. CV tidak boleh diklaim menguasai CV/Deep Learning dari prototipe ini |
| Mendokumentasikan integrasi, batasan, cara pakai | README ini + `docs/process-audit.md` |

## Arsitektur

```mermaid
flowchart LR
    subgraph IN["Masuk"]
        API[API\n/search, /extract]
        CLI[CLI\nmain.py --demo]
    end
    subgraph P["Proses"]
        RAG[TF-IDF RAG\n+ Redis cache]
        LLM[LLM JSON\n/ fallback]
        SEC[RBAC + redaksi PII\n+ audit log]
    end
    subgraph OUT["Keluar"]
        JSON[outputs/*.json]
        HITL[Antrean review\napprovals.json]
        EVAL[eval + cost report]
    end
    API --> RAG --> LLM --> SEC --> JSON
    CLI --> RAG
    SEC --> HITL
    LLM --> EVAL
```

## Cara menjalankan

```bash
cd endlessafe-ai-ops
python3 src/main.py --demo                 # semua 4 workflow
python3 src/main.py --workflow search      # hanya pencarian dokumen
python3 src/main.py --workflow invoice     # hanya ekstraksi invoice
python3 src/main.py --workflow report      # hanya draf laporan
python3 src/main.py --workflow eval        # hanya evaluasi
python3 -m unittest discover -s tests -v   # test otomatis
python3 src/api.py                         # API di http://localhost:8001
```

Tanpa API key, langkah LLM memakai **rule-based fallback** (regex + keyword)
yang diberi label jelas `"mode": "rule_based_fallback"` di setiap output —
**itu bukan LLM sungguhan**. Dengan `OPENAI_API_KEY` di environment, langkah
yang sama memanggil API OpenAI (`gpt-4o-mini`, output JSON). Lihat `src/llm.py`.

Output run tersimpan di `outputs/`: `sop_answers.json`,
`invoices_extracted.json`, `approvals.json`, `report_draft.json`,
`eval_report.json`, `run_log.json`, `cost_report.json`.

## Contoh API

```bash
curl localhost:8001/health
curl -X POST localhost:8001/search -H "X-Role: staff" \
  -d '{"question": "Berapa lama komplain harus ditanggapi?"}'
curl -X POST localhost:8001/extract \
  -d '{"text": "INVOICE Nomor: INV-2026-1142 Total: Rp 32.745.000"}'
```

## Skrip demo interview (3 menit)

1. **(30 dtk)** "Lowongan ini butuh AI Engineer yang membangun solusi internal
   yang bisa diukur dan aman — bukan demo chatbot. Saya membangun prototipe ini
   supaya saya bisa menunjukkan cara saya berpikir, bukan cuma klaim di CV."
2. **(60 dtk)** Jalankan `python3 src/main.py --demo`. Tunjukkan: pertanyaan SOP
   dijawab dengan citation + cache, invoice jelas diekstrak otomatis, invoice
   ambigu masuk antrean human review (bukan ditebak), draf laporan berstatus
   `draft_pending_review`.
3. **(60 dtk)** Buka `outputs/eval_report.json` dan `cost_report.json`: akurasi
   sample, latensi, dan biaya per langkah tercatat. Buka `src/security.py`:
   staff tidak bisa membaca dokumen confidential, PII diredaksi, dan setiap
   akses tercatat di audit log.
4. **(30 dtk)** "Ini prototipe yang saya bangun Desember 2026 untuk
   mendemonstrasikan skill — bukan pengalaman kerja atau sistem produksi.
   Kalau ada akses ke proses nyata, langkah pertama saya adalah observasi
   2 minggu sebelum mengotomasi apa pun."

## Keterbatasan (jujur)

- Demo Python tanpa API key memakai fallback rule-based — bagus untuk
  menunjukkan alur end-to-end, tapi **bukan bukti kemampuan LLM**.
- Retrieval memakai TF-IDF, bukan embedding vector — cukup untuk demo SOP
  kecil; produksi memakai embedding + vector DB.
- Cache demo in-memory — interface-nya sama dengan Redis, tapi **bukan Redis
  sungguhan** sampai ada server Redis.
- Data sample fiktif; estimasi waktu di `docs/process-audit.md` adalah
  estimasi, bukan hasil pengukuran produksi.
- Computer Vision / Deep Learning tidak dicakup prototipe ini.
- Belum ada autentikasi penuh di API (hanya header `X-Role` untuk demo).

## Verifikasi yang sudah dijalankan (23 Des 2026)

```bash
python3 src/main.py --demo                  # exit 0, semua file outputs/ terisi
python3 -m unittest discover -s tests -v    # semua test lolos
python3 -m py_compile src/*.py              # OK
```
