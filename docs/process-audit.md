# Audit Proses — Endlessafe AI Ops (AS-IS vs TO-BE)

Konteks: PT Endlessafe Sinergi Safetindo adalah distributor fire protection
dan safety equipment (Bintaro, Tangerang Selatan). Semua angka waktu di bawah
ini adalah **ESTIMASI** untuk keperluan demo — bukan hasil pengukuran di
perusahaan nyata, karena saya tidak punya akses ke proses internal mereka.

## 1. Pencarian dokumen internal (SOP)

- AS-IS: staf mencari SOP di folder bersama / chat grup; jawaban tergantung
  siapa yang ditanya. ESTIMASI: 15–30 menit per pertanyaan, jawaban bisa beda.
- TO-BE: tanya lewat satu endpoint; sistem retrieve SOP yang relevan, jawab
  dengan citation, dan catat pertanyaan yang tidak terjawab untuk perbaikan SOP.
- Ukuran keberhasilan: waktu jawab < 1 menit, jawaban selalu disertai citation,
  pertanyaan tanpa jawaban tercatat.

## 2. Ekstraksi invoice / dokumen operasional

- AS-IS: staf mengetik manual nomor, tanggal, dan total invoice ke spreadsheet.
  ESTIMASI: 5–10 menit per invoice, rawan salah ketik pada total.
- TO-BE: invoice diekstrak ke JSON terstruktur, divalidasi otomatis; confidence
  < 0,8 atau validasi gagal → antrean human review, tidak masuk sistem.
- Ukuran keberhasilan: akurasi ekstraksi pada sample berlabel, % invoice yang
  lolos otomatis vs masuk review, dan nol invoice ambigu yang lolos diam-diam.

## 3. Draf laporan operasional

- AS-IS: laporan bulanan disusun manual dari spreadsheet penjualan.
- TO-BE: draf dibuat dari data CSV yang sama, selalu berstatus
  `draft_pending_review` — manusia mereview sebelum dipakai untuk keputusan.
- Ukuran keberhasilan: waktu penyusunan draf turun, dan setiap laporan yang
  dipakai punya jejak review.

## 4. Keamanan data

- AS-IS (asumsi umum, bukan klaim tentang perusahaan): dokumen tersebar di
  chat dan folder bersama tanpa klasifikasi akses yang jelas.
- TO-BE: klasifikasi public / internal / confidential, role staff /
  supervisor / admin, redaksi PII (NIK, no HP, email) di output, dan audit
  log untuk setiap akses ke dokumen confidential.
- Ukuran keberhasilan: nol akses confidential oleh role yang tidak berhak
  (tercatat di audit log), PII tidak muncul di output demo.

## 5. Biaya dan monitoring

- Setiap langkah LLM mencatat estimasi token dan biaya (lihat `cost_report.json`).
- Setiap run mencatat latensi dan akurasi sample (lihat `eval_report.json`).
- Prinsip: jangan scale-up sebelum biaya per invoice / per pertanyaan diketahui.

## Langkah pertama bila diberi akses nyata

Observasi 2 minggu: duduk dengan tim gudang, CS, dan finance; catat proses
yang sebenarnya; baru tentukan workflow mana yang diotomasi pertama.
Jangan mengotomasi proses yang belum dipahami.
