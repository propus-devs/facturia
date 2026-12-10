"""Componentes de UI compartidos: iconos y badges de estado.

Un único registro: el mismo concepto usa siempre el mismo icono y el mismo tono
en todas las pantallas (listado, dashboard, detalle...).

    {% icon "approve" %}
    {% badge "status" doc.status %}
    {% badge "review" doc.review_key %}
    {% badge "processing" doc.processing_status %}
"""
from pathlib import Path

from django import template
from django.conf import settings
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()

# --- Iconos de acciones / conceptos (Font Awesome 6) ---------------------------
ICONS = {
    "approve": "fa-solid fa-check",
    "reject": "fa-solid fa-xmark",
    "save": "fa-solid fa-floppy-disk",
    "archive": "fa-solid fa-box-archive",
    "unarchive": "fa-solid fa-box-open",
    "rectify": "fa-solid fa-pen-to-square",
    "retry": "fa-solid fa-rotate-right",
    "view": "fa-regular fa-eye",
    "upload": "fa-solid fa-cloud-arrow-up",
    "camera": "fa-solid fa-camera",
    "download": "fa-solid fa-download",
    "filter": "fa-solid fa-filter",
    "search": "fa-solid fa-magnifying-glass",
    "back": "fa-solid fa-arrow-left",
    "next": "fa-solid fa-arrow-right",
    "new": "fa-solid fa-plus",
    "edit": "fa-solid fa-pen",
    "delete": "fa-solid fa-trash",
    "list": "fa-solid fa-list",
    "grid": "fa-solid fa-table-cells-large",
    "document": "fa-regular fa-file-lines",
    "folder": "fa-regular fa-folder",
    "drive": "fa-solid fa-folder-tree",
    "warning": "fa-solid fa-triangle-exclamation",
    "history": "fa-solid fa-clock-rotate-left",
    "extract": "fa-solid fa-wand-magic-sparkles",
    "income": "fa-solid fa-arrow-trend-up",
    "expense": "fa-solid fa-arrow-trend-down",
    "balance": "fa-solid fa-scale-balanced",
    "movements": "fa-solid fa-money-bill-transfer",
    "categories": "fa-solid fa-tags",
    "caret": "fa-solid fa-chevron-down",
    "home": "fa-solid fa-house",
    "finance": "fa-solid fa-coins",
    "metrics": "fa-solid fa-chart-line",
    "profile": "fa-solid fa-user",
    "clients": "fa-solid fa-building",
    "admin": "fa-solid fa-user-shield",
    "menu": "fa-solid fa-bars",
    "collapse": "fa-solid fa-angles-left",
    "logout": "fa-solid fa-right-from-bracket",
    "sales": "fa-solid fa-file-invoice-dollar",
    "quote": "fa-solid fa-file-signature",
    "settings": "fa-solid fa-gear",
    "pdf": "fa-regular fa-file-pdf",
    "void": "fa-solid fa-ban",
    "send": "fa-solid fa-paper-plane",
    "external": "fa-solid fa-arrow-up-right-from-square",
}

# --- Badges: (icono, tono, etiqueta) -------------------------------------------
BADGES = {
    "status": {
        "pending": ("fa-solid fa-hourglass-half", "info", "Pendiente"),
        "approved": ("fa-solid fa-circle-check", "success", "Aprobado"),
        "rejected": ("fa-solid fa-circle-xmark", "danger", "Rechazado"),
        "archived": ("fa-solid fa-box-archive", "neutral", "Archivado"),
    },
    "issued": {
        "draft": ("fa-solid fa-pencil", "neutral", "Borrador"),
        "approved": ("fa-solid fa-circle-check", "success", "Emitida"),
        "voided": ("fa-solid fa-ban", "danger", "Anulada"),
    },
    "review": {
        "auto": ("fa-solid fa-robot", "success", "Auto"),
        "manual": ("fa-solid fa-user-check", "info", "Manual"),
        "recommended": ("fa-solid fa-eye", "warning", "Recomendada"),
        "required": ("fa-solid fa-circle-exclamation", "danger", "Obligatoria"),
    },
    "reconcile": {
        "reconciled": ("fa-solid fa-link", "success", "Conciliado"),
        "pending": ("fa-solid fa-clock", "warning", "Sin conciliar"),
    },
    "processing": {
        "uploaded": ("fa-solid fa-cloud-arrow-up", "info", "Subido"),
        "queued": ("fa-solid fa-hourglass-start", "info", "En cola"),
        "processing": ("fa-solid fa-spinner fa-spin", "info", "Extrayendo"),
        "failed": ("fa-solid fa-triangle-exclamation", "danger", "Error"),
    },
}


@register.simple_tag
def icon(name, extra=""):
    classes = ICONS.get(name, "fa-solid fa-circle")
    return format_html('<i class="{} {}" aria-hidden="true"></i>', classes, extra)


@register.simple_tag
def badge(kind, value, label=None):
    spec = BADGES.get(kind, {}).get(value)
    if spec is None:
        return ""
    icon_cls, tone, default_label = spec
    return format_html(
        '<span class="badge-status tone-{}" data-{}="{}"><i class="{}" aria-hidden="true"></i><span>{}</span></span>',
        tone, kind, value, icon_cls, label or default_label,
    )


@register.simple_tag
def badge_compact(kind, value, label=None):
    """Badge de solo icono (mismo tono e icono que `badge`); el texto va en title/aria-label."""
    spec = BADGES.get(kind, {}).get(value)
    if spec is None:
        return ""
    icon_cls, tone, default_label = spec
    text = label or default_label
    return format_html(
        '<span class="badge-status badge-icon tone-{}" data-{}="{}" role="img" title="{}" aria-label="{}"><i class="{}" aria-hidden="true"></i></span>',
        tone, kind, value, text, text, icon_cls,
    )


MONTHS_ES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


# Fuentes de los PDF (static/fonts, licencia OFL): Inter para el texto, Manrope para títulos.
PDF_FONTS = (("Inter", 400), ("Inter", 600), ("Inter", 700), ("Manrope", 700), ("Manrope", 800))


@register.simple_tag
def pdf_fonts():
    """Reglas @font-face con rutas locales: WeasyPrint no descarga nada de la red."""
    folder = Path(settings.BASE_DIR) / "static" / "fonts"
    return mark_safe("\n".join(
        f'@font-face {{ font-family: "{family}"; font-weight: {weight}; '
        f'src: url("{(folder / f"{family.lower()}-{weight}.ttf").as_uri()}"); }}'
        for family, weight in PDF_FONTS
    ))


@register.filter
def eur(value):
    """Importe a la española para los PDF: 3915.03 -> '3.915,03 €' (punto de millares)."""
    if value is None or value == "":
        return ""
    text = f"{value:,.2f}".translate(str.maketrans(",.", ".,"))
    return f"{text}\u00a0€"


@register.filter
def pretty_date(value):
    """date/datetime -> 'Feb. 05 de 2024' (mes abreviado de 3 letras, siempre igual)."""
    if not value:
        return ""
    return f"{MONTHS_ES[value.month - 1]}. {value.day:02d} de {value.year}"


@register.simple_tag
def badge_icon(spec, extra=""):
    """Icono de un badge a partir de «tipo:valor» (p. ej. 'review:required'); mismo icono que el badge."""
    kind, _, value = spec.partition(":")
    entry = BADGES.get(kind, {}).get(value)
    return format_html('<i class="{} {}" aria-hidden="true"></i>', entry[0] if entry else "fa-solid fa-circle", extra)
