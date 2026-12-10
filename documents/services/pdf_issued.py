"""PDF de un documento emitido (factura, ticket, presupuesto, rectificativa, proforma)."""
from django.template.loader import render_to_string
from django.utils import timezone

from documents.services.taxes import percentage_of
from documents.utils import _logo_as_data_uri, render_pdf_from_html

TITLES = {
    "invoice": "Factura", "corrected_invoice": "Factura rectificativa", "receipt": "Ticket",
    "quote": "Presupuesto", "proforma": "Factura proforma",
}
# Rótulos de número y fecha según el tipo
LABELS = {
    "invoice": ("Nº de factura", "Fecha factura"),
    "corrected_invoice": ("Nº de factura", "Fecha factura"),
    "receipt": ("Nº de ticket", "Fecha ticket"),
    "quote": ("Nº de presupuesto", "Fecha presupuesto"),
    "proforma": ("Nº de proforma", "Fecha proforma"),
}


def _prepare_lines(lines):
    """Atributos solo para el PDF: título (1.ª línea del concepto), detalle (resto) y total con IVA."""
    for line in lines:
        title, _, detail = line.description.strip().partition("\n")
        line.title, line.detail = title.strip(), detail.strip()
        amount = line.amount or 0
        line.total_with_tax = amount + percentage_of(amount, line.tax_rate or 0)
    return lines


def build_context(document) -> dict:
    from documents.services.issuing import build_snapshots

    issued = document.issued
    if issued.issuer_snapshot:                      # aprobado: datos congelados
        issuer, recipient = issued.issuer_snapshot, issued.recipient_snapshot
    else:                                           # borrador: datos actuales
        issuer, recipient = build_snapshots(document.client, document.company)
    tax_lines = list(document.tax_lines.all())
    lines = _prepare_lines(list(document.lines.all()))
    number_label, date_label = LABELS.get(document.document_type, ("Número", "Fecha"))
    iban = (issuer.get("iban") or "").replace(" ", "")
    return {
        "doc": document,
        "issued": issued,
        "title": TITLES.get(document.document_type, "Documento"),
        "number_label": number_label,
        "date_label": date_label,
        "issuer": issuer,
        "iban_display": " ".join(iban[i:i + 4] for i in range(0, len(iban), 4)),
        "recipient": recipient,
        "lines": lines,
        "vat_lines": [t for t in tax_lines if t.kind == "vat"],
        "surcharge_lines": [t for t in tax_lines if t.kind == "surcharge"],
        "withholding_lines": [t for t in tax_lines if t.kind == "withholding"],
        "has_discounts": issued.global_discount_pct > 0 or any(l.discount_pct > 0 for l in lines),
        "rectified": issued.rectifies if issued.rectifies_id else None,
        "rectification_reason": document.rectification_reason or "",
        "is_quote": document.document_type in ("quote", "proforma"),
        "is_draft": document.status == "draft",
        "logo_data_uri": _logo_as_data_uri(document.client),
        "footer": document.client.billing_settings.footer_notes
        if hasattr(document.client, "billing_settings") else "",
        "generated_at": timezone.now(),
    }


def render_issued_html(document) -> str:
    return render_to_string("private/documents/issued_pdf.html", build_context(document))


def render_issued_pdf(document) -> bytes:
    return render_pdf_from_html(render_issued_html(document))
