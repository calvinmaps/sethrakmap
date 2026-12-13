export class ApiClient {
  constructor(baseUrl) {
    this.baseUrl = baseUrl;
  }

  async fetchInvoice(invoiceId) {
    const res = await fetch(`${this.baseUrl}/invoices/${invoiceId}`);
    return res.json();
  }
}

export function formatAmount(amountCents) {
  return (amountCents / 100).toFixed(2);
}
