from app.models import Customer
from app.services.billing import BillingService


def main() -> None:
    service = BillingService()
    invoice = service.create_invoice(Customer("c1", "a@example.com"), 1000)
    print(invoice, invoice.is_large())
