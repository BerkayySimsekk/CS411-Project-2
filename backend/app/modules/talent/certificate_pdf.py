from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph
from app.modules.talent.models import CompletionApproval

_FONT_PATH = Path(reportlab.__file__).parent / "fonts" / "Vera.ttf"
pdfmetrics.registerFont(TTFont("Certificate", str(_FONT_PATH)))


def render_certificate(approval: CompletionApproval) -> bytes:
    output = BytesIO()
    width, height = 842, 595
    canvas = Canvas(output, pagesize=(width, height))
    canvas.setTitle("Certificate of Completion")
    canvas.setAuthor(approval.certificate_issuer or "")
    canvas.setStrokeColor(HexColor("#244876"))
    canvas.setLineWidth(2)
    canvas.rect(35, 35, width - 70, height - 70)

    y = height - 85
    lines = [
        (approval.certificate_issuer or "", 16, 20),
        ("Certificate of Completion", 30, 26),
        ("Awarded to", 11, 9),
        (approval.recipient_name, 25, 20),
        ("For successfully completing", 11, 9),
        (approval.course_title, 20, 26),
        (f"Issued {approval.approved_on.isoformat()}", 12, 9),
        (f"Reference {approval.certificate_reference}", 10, 0),
    ]
    for value, size, spacing in lines:
        style = ParagraphStyle(
            "CertificateLine", fontName="Certificate", fontSize=size, leading=size * 1.25,
            alignment=TA_CENTER, textColor=HexColor("#172F50"),
        )
        paragraph = Paragraph(escape(value), style)
        _, line_height = paragraph.wrap(width - 160, height)
        y -= line_height
        paragraph.drawOn(canvas, 80, y)
        y -= spacing

    canvas.showPage()
    canvas.save()
    return output.getvalue()
