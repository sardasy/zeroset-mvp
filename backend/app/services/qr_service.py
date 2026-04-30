"""QR token generation + A4 label PDF.

Token strategy: UUID v4 → urlsafe-base64 (22 chars).
PDF: 16 labels per A4 page (4 columns × 4 rows), each label 50mm × 50mm.
"""

from __future__ import annotations

import base64
import io
import uuid
from dataclasses import dataclass

import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.config import settings


@dataclass(frozen=True)
class QRLabel:
    asset_no: str
    qr_token: str


def generate_qr_token() -> str:
    """22-char URL-safe token from UUIDv4."""
    raw = uuid.uuid4().bytes
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def asset_url(qr_token: str) -> str:
    return f"{settings.pwa_base_url}/a/{qr_token}"


def _make_qr_image_reader(qr_token: str) -> ImageReader:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(asset_url(qr_token))
    qr.make(fit=True)
    pil_img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    buf.seek(0)
    return ImageReader(buf)


def render_label_pdf(labels: list[QRLabel]) -> bytes:
    """Render 16 labels per A4 page.

    Layout: 4 cols × 4 rows, each cell 50mm × 50mm.
    QR image: 35mm × 35mm, centered in cell.
    Asset number: 8pt Helvetica, below QR.
    """
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    page_w, page_h = A4

    cols, rows = 4, 4
    per_page = cols * rows
    cell = 50 * mm
    pad = 5 * mm
    margin_x = (page_w - cols * cell) / 2
    margin_y = (page_h - rows * cell) / 2
    qr_size = 35 * mm

    for idx, label in enumerate(labels):
        page_pos = idx % per_page
        if page_pos == 0 and idx > 0:
            pdf.showPage()

        col = page_pos % cols
        row = page_pos // cols

        # (x, y) = bottom-left corner of this cell
        x = margin_x + col * cell
        y = page_h - margin_y - (row + 1) * cell

        qr_x = x + (cell - qr_size) / 2
        qr_y = y + pad + 8  # leave room for text below

        pdf.drawImage(
            _make_qr_image_reader(label.qr_token),
            qr_x,
            qr_y,
            width=qr_size,
            height=qr_size,
            preserveAspectRatio=True,
            mask="auto",
        )

        pdf.setFont("Helvetica", 8)
        pdf.drawCentredString(x + cell / 2, y + 2, label.asset_no)

    pdf.showPage()
    pdf.save()
    return buf.getvalue()
