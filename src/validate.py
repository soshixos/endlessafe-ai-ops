#!/usr/bin/env python3
"""Validation for every AI output before it is stored or shown.
An output that fails validation goes to human review — never silently
into the operational record.
"""


def validate_invoice(result):
    errors = []
    f = result.get("fields", {})
    if not f.get("nomor"):
        errors.append("nomor invoice kosong")
    if not f.get("tanggal"):
        errors.append("tanggal kosong")
    if not f.get("total"):
        errors.append("total kosong")
    if result.get("confidence", 0) < 0.8:
        errors.append("confidence di bawah 0,8")
    return len(errors) == 0, errors


def validate_answer(result):
    errors = []
    if not result.get("answer"):
        errors.append("jawaban kosong")
    if not result.get("citations"):
        errors.append("tanpa citation")
    if result.get("confidence", 0) < 0.5:
        errors.append("confidence di bawah 0,5")
    return len(errors) == 0, errors


def validate_report(result):
    errors = []
    if not result.get("title") or not result.get("body"):
        errors.append("draf laporan tidak lengkap")
    if not result.get("needs_human_review"):
        errors.append("draf laporan harus ditandai butuh review manusia")
    return len(errors) == 0, errors
