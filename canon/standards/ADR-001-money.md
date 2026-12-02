# ADR-001: Money is Decimal, never float
Status: accepted
Context: float rounding produced one-cent errors in refunds (incident INC-2291).
Decision: every monetary amount (price, amount, total, refund, discount) is a `decimal.Decimal`, quantized to 2 places with ROUND_HALF_EVEN. Pydantic models use `condecimal(max_digits=12, decimal_places=2)`. Never `float` for money.
Check: no `float` type or `float(` call for amount/price/total/refund/discount fields.
