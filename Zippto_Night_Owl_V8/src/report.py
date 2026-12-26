import io, textwrap
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader


def pdf(body, images):
    b = io.BytesIO()
    c = Canvas(b, pagesize=(595, 842))
    c.setTitle("Zippto | Night Owl Analytics V4.0")
    c.setFillColorRGB(0.04, 0.11, 0.2)
    c.rect(0, 0, 595, 842, fill=1, stroke=0)
    c.setFillColorRGB(0.29, 0.86, 0.74)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(
        48, 765, "ZIP PTO    /    BUSINESS INTELLIGENCE".replace("ZIP PTO", "ZIPPTO")
    )
    c.rect(48, 510, 64, 5, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 39)
    c.drawString(48, 443, "Night Owl")
    c.drawString(48, 396, "Analytics")
    c.setFont("Helvetica", 15)
    c.drawString(48, 342, "Analyst workbook   /   V4.0")
    c.drawString(48, 60, "Review approval status and limitations before distribution.")
    c.showPage()
    y = 790
    for line in body.splitlines():
        title = line.startswith("#")
        for part in textwrap.wrap(line, 55 if title else 92) or [""]:
            if y < 55:
                c.showPage()
                y = 790
            c.setFillColorRGB(0.08, 0.18, 0.29)
            c.setFont("Helvetica-Bold" if title else "Courier", 15 if title else 9)
            c.drawString(40, y, part)
            y -= 24 if title else 13
    for img in images:
        c.showPage()
        c.drawImage(
            ImageReader(io.BytesIO(img)), 35, 80, 525, 680, preserveAspectRatio=True
        )
    c.save()
    return b.getvalue()
