from dataclasses import dataclass


@dataclass
class Customer:
    customer_id: str
    email: str


@dataclass
class Invoice:
    invoice_id: str
    customer: Customer
    amount_cents: int

    def is_large(self) -> bool:
        return self.amount_cents > 100_000
