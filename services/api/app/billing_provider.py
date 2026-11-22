from typing import Protocol


class BillingProvider(Protocol):
    def event(self, action: str, plan) -> dict: ...


class MockBillingProvider:
    def event(self, action, plan):
        status = {"refund": "refunded", "payment_failed": "failed", "cancel": "renewal_cancelled"}
        return {"source_type": "mock", "status": status.get(action, "simulated"),
                "display_amount_cents": plan.terms["display_price_cents"],
                "actual_amount_cents": 0, "currency": "USD"}


class FuturePaymentProvider:
    def event(self, action, plan):
        raise RuntimeError("live_billing_disabled")
