from app.models import Customer, Invoice


class BillingService:
    def __init__(self, tax_rate: float = 0.2):
        self.tax_rate = tax_rate

    def create_invoice(self, customer: Customer, amount_cents: int) -> Invoice:
        total = int(amount_cents * (1 + self.tax_rate))
        return Invoice(f"inv-{customer.customer_id}", customer, total)

    def refund_invoice(self, invoice: Invoice) -> Invoice:
        return Invoice(invoice.invoice_id + "-refund", invoice.customer, -invoice.amount_cents)
