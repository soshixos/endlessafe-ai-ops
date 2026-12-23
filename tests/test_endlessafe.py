#!/usr/bin/env python3
"""Stdlib tests — run: python3 -m unittest discover -s tests -v"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from search import TfIdfIndex, RedisCache  # noqa: E402
from security import can_access, can_approve, redact_pii  # noqa: E402
from validate import validate_invoice  # noqa: E402
from llm import fallback_extract_invoice  # noqa: E402


class TestSearch(unittest.TestCase):
    def test_finds_complaint_sla(self):
        idx = TfIdfIndex([{"source": "a.md", "text": "Komplain harus ditanggapi maksimal 1x24 jam sejak diterima."},
                          {"source": "b.md", "text": "APAR dicek setiap bulan."}])
        top = idx.search("Berapa lama komplain harus ditanggapi?")
        self.assertEqual(top[0]["source"], "a.md")


class TestCache(unittest.TestCase):
    def test_setex_get(self):
        c = RedisCache()
        c.setex("k", 60, "v")
        self.assertEqual(c.get("k"), "v")
        self.assertTrue(c.exists("k"))


class TestSecurity(unittest.TestCase):
    def test_staff_cannot_read_confidential(self):
        self.assertFalse(can_access("staff", "confidential"))
        self.assertTrue(can_access("supervisor", "confidential"))

    def test_only_supervisor_approves(self):
        self.assertFalse(can_approve("staff"))
        self.assertTrue(can_approve("supervisor"))

    def test_redact_pii(self):
        out = redact_pii("NIK 3273010101900001 HP 081234567890 a@b.com")
        self.assertNotIn("3273010101900001", out)
        self.assertNotIn("081234567890", out)
        self.assertNotIn("a@b.com", out)


class TestInvoice(unittest.TestCase):
    def test_clear_invoice_extracts(self):
        text = open(os.path.join(os.path.dirname(__file__), "..",
                                 "data/invoices/invoice-01-apar.txt"), encoding="utf-8").read()
        r = fallback_extract_invoice(text, "invoice-01-apar.txt")
        self.assertEqual(r["fields"]["nomor"], "INV-2026-1142")
        self.assertEqual(r["fields"]["total"], "Rp 32.745.000")
        self.assertTrue(validate_invoice(r)[0])

    def test_ambiguous_invoice_goes_to_review(self):
        text = open(os.path.join(os.path.dirname(__file__), "..",
                                 "data/invoices/invoice-03-ragu.txt"), encoding="utf-8").read()
        r = fallback_extract_invoice(text, "invoice-03-ragu.txt")
        self.assertTrue(r["needs_human_review"])
        self.assertLess(r["confidence"], 0.8)


if __name__ == "__main__":
    unittest.main()
