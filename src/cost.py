#!/usr/bin/env python3
"""Token / cost tracking. The job requires cost to be recorded and
monitorable, so every LLM step records its (estimated) token use here.
Estimates use ~4 chars/token; real usage replaces the estimate with the
usage block returned by the provider. Prices are gpt-4o-mini list prices
at build time — labelled ESTIMASI in the report.
"""
PRICE_PER_1K_INPUT = 0.00015   # USD, gpt-4o-mini (estimasi)
PRICE_PER_1K_OUTPUT = 0.0006   # USD, gpt-4o-mini (estimasi)


class CostTracker:
    def __init__(self):
        self.entries = []

    @staticmethod
    def _tokens(text):
        return max(1, len(text) // 4)

    def record(self, step, input_text, output_text, mode):
        in_tok = self._tokens(input_text)
        out_tok = self._tokens(output_text)
        cost_usd = (in_tok / 1000 * PRICE_PER_1K_INPUT
                    + out_tok / 1000 * PRICE_PER_1K_OUTPUT) if mode == "openai" else 0.0
        self.entries.append({"step": step, "mode": mode,
                             "input_tokens_est": in_tok,
                             "output_tokens_est": out_tok,
                             "cost_usd_est": round(cost_usd, 6)})

    def summary(self):
        total = round(sum(e["cost_usd_est"] for e in self.entries), 6)
        return {"total_cost_usd_est": total, "currency_note": "USD, ESTIMASI",
                "entries": self.entries}
