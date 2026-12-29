import base64
import io
import json
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List
import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from backend.config import DATA_DIR
from backend.db import save_complaint

PORTAL_DATA = json.loads((DATA_DIR / "portals.json").read_text(encoding="utf-8"))


def get_portals() -> Dict[str, Any]:
    return PORTAL_DATA


def route_authority(category: str, description: str) -> tuple[str, Dict[str, Any]]:
    haystack = f"{category} {description}".lower()
    portals = PORTAL_DATA["portals"]
    for key in ("civil_supplies", "fssai", "legal_metrology", "pgrs", "nch"):
        meta = portals[key]
        if any(kw in haystack for kw in meta["categories"]):
            return key, meta
    return "nch", portals["nch"]


def _generate_qr_data_url(payload: str) -> str:
    qr = qrcode.QRCode(version=1, box_size=5, border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0F172A", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def create_complaint_draft(
    category: str,
    subject_name: str,
    location: str,
    description: str,
    complainant_name: str = "",
    complainant_phone: str = "",
    evidence_summary: str = "",
    ration_card_no: str = "",
    fps_number: str = "",
    district: str = "",
    mandal_village: str = "",
) -> Dict[str, Any]:
    auth_key, auth = route_authority(category, f"{subject_name} {description}")
    now = datetime.now()
    sla_days = int(auth["sla_days"])
    sla_due = (now + timedelta(days=sla_days)).strftime("%Y-%m-%d")
    complaint_id = f"PC-{now.strftime('%y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

    citizen_line = complainant_name.strip() or "Concerned Citizen"
    phone_line = complainant_phone.strip() or "Not Provided"
    place_parts = [p.strip() for p in (mandal_village, district, location) if p and p.strip()]
    place_line = ", ".join(dict.fromkeys(place_parts)) or "Andhra Pradesh"
    subject_line = subject_name.strip() or "Local Shop / Product"
    ev_line = evidence_summary.strip() or "Citizen voice statement attached."
    ration_extra = ""
    if ration_card_no.strip() or fps_number.strip():
        ration_extra = (
            f"Ration / Rice Card No.: {ration_card_no.strip() or 'N/A'}\n"
            f"Fair Price Shop (FPS) No.: {fps_number.strip() or 'N/A'}\n"
        )

    formal_text_en = (
        f"To,\n"
        f"The Grievance Officer,\n"
        f"{auth['authority']}\n\n"
        f"Subject: Formal Consumer Grievance — {category.title()} ({subject_line})\n"
        f"Reference Draft ID: {complaint_id}\n"
        f"Date: {now.strftime('%d-%m-%Y')}\n"
        f"{ration_extra}\n"
        f"Respected Sir/Madam,\n\n"
        f"I, {citizen_line} (Contact: {phone_line}), residing in {place_line}, wish to submit a formal complaint regarding '{subject_line}'.\n\n"
        f"Issue Details:\n{description.strip()}\n\n"
        f"Supporting Proof / Findings:\n{ev_line}\n\n"
        f"I kindly request your office to verify the above issue and take appropriate corrective/enforcement action as per applicable consumer protection norms within {sla_days} days.\n\n"
        f"Expected Resolution Target: {sla_due}\n\n"
        f"Yours faithfully,\n{citizen_line}\n"
        f"[Prepared via Praja Connect Citizen Drafting Assistant — Citizen to review and submit directly on {auth['url']}]"
    )

    summary_te = (
        f"ఫిర్యాదు డ్రాఫ్ట్ ID: {complaint_id}. సంబంధిత శాఖ: {auth['authority_te']}. "
        f"విషయం: {subject_line} ({place_line}). హెల్ప్‌లైన్: {auth['helpline']}. "
        f"గడువు తేదీ: {sla_due}. దయచేసి వివరాలు సరిచూసి అధికారిక పోర్టల్‌లో సమర్పించండి."
    )

    qr_payload = f"Praja Connect | {complaint_id} | {auth['authority']} | {subject_line} | Helpline: {auth['helpline']} | {auth['url']}"
    qr_data_url = _generate_qr_data_url(qr_payload)

    record = {
        "id": complaint_id,
        "created_at": now.isoformat(),
        "category": category,
        "subject_name": subject_line,
        "location": place_line,
        "complainant_name": citizen_line,
        "complainant_phone": phone_line,
        "description": description.strip(),
        "evidence_summary": ev_line,
        "authority_key": auth_key,
        "authority_name": auth["authority"],
        "authority_te": auth["authority_te"],
        "portal_url": auth["url"],
        "alt_url": auth.get("alt_url", ""),
        "helpline": auth["helpline"],
        "sla_days": sla_days,
        "sla_due_date": sla_due,
        "formal_text_en": formal_text_en,
        "summary_te": summary_te,
        "status": "DRAFT_READY",
        "qr_data_url": qr_data_url,
    }
    save_complaint(record)

    return {
        **record,
        "reply_en": (
            f"Your complaint draft {complaint_id} is ready and routed to {auth['authority']}. "
            f"Call {auth['helpline']} or open {auth['url']} to review and submit. You can also download the PDF and QR slip."
        ),
        "reply_te": (
            f"మీ ఫిర్యాదు డ్రాఫ్ట్ {complaint_id} సిద్ధంగా ఉంది. సంబంధిత శాఖ: {auth['authority_te']}. "
            f"హెల్ప్‌లైన్ {auth['helpline']} లేదా అధికారిక వెబ్‌సైట్‌లో సైడ్ గైడ్ సహాయంతో సమర్పించండి."
        ),
        "reply_tenglish": (
            f"Mee complaint draft {complaint_id} ready ga undi. Authority: {auth['authority']}. "
            f"Helpline {auth['helpline']} leda side guide follow ayyi official portal lo submit cheyandi."
        ),
        "trace": [
            {"step": "Authority Routed", "detail": f"Mapped '{category}' → {auth['authority']}", "status": "done"},
            {"step": "Formal Complaint Drafted", "detail": f"Reference {complaint_id} (SLA {sla_days} days, due {sla_due})", "status": "done"},
            {"step": "SQLite & QR Receipt Saved", "detail": "Stored draft and generated scannable tracking QR + PDF export.", "status": "done"},
        ],
    }


def build_complaint_pdf_bytes(record: Dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Complaint {record['id']}",
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#172554")
    teal = colors.HexColor("#2563EB")
    slate = colors.HexColor("#52627A")

    title_style = ParagraphStyle("TitleNavy", parent=styles["Heading1"], textColor=navy, fontSize=18, spaceAfter=2)
    sub_style = ParagraphStyle("SubTeal", parent=styles["Normal"], textColor=teal, fontSize=10, spaceAfter=10)
    h_style = ParagraphStyle("SecH", parent=styles["Heading3"], textColor=navy, fontSize=11, spaceBefore=10, spaceAfter=4)
    body_style = ParagraphStyle("BodyS", parent=styles["Normal"], textColor=colors.HexColor("#1E293B"), fontSize=9.5, leading=14)
    note_style = ParagraphStyle("NoteS", parent=styles["Normal"], textColor=slate, fontSize=8, leading=11)

    elements: List[Any] = [
        Paragraph("Praja Connect — Consumer Complaint Filing Packet", title_style),
        Paragraph("Citizen-Assisted Draft (Review & Submit Directly on the Official Portal)", sub_style),
    ]

    meta_rows = [
        ["Reference Draft ID", record["id"], "Status", record.get("status", "DRAFT_READY")],
        ["Category", record["category"], "SLA Due Date", record["sla_due_date"]],
        ["Routed Authority", record["authority_name"], "Helpline", record["helpline"]],
        ["Official Portal", record["portal_url"], "Location", record["location"]],
    ]
    tbl = Table(meta_rows, colWidths=[34 * mm, 64 * mm, 28 * mm, 46 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(tbl)
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("Formal Complaint Draft (Ready to Copy / Attach)", h_style))
    safe_text = record["formal_text_en"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
    elements.append(Paragraph(safe_text, body_style))
    elements.append(Spacer(1, 10))

    # Embedded QR Code
    qr_b64 = (record.get("qr_data_url") or "").split(",", 1)[-1]
    if qr_b64:
        try:
            qr_bytes = base64.b64decode(qr_b64)
            qr_img = RLImage(io.BytesIO(qr_bytes), width=32 * mm, height=32 * mm)
            qr_box = Table(
                [
                    [
                        qr_img,
                        Paragraph(
                            f"<b>Tracking & Portal QR</b><br/>Scan to view draft ID <b>{record['id']}</b>, "
                            f"helpline <b>{record['helpline']}</b>, and portal <b>{record['portal_url']}</b>.<br/>"
                            f"<i>If unresolved after {record['sla_days']} days ({record['sla_due_date']}), escalate via AP PGRS (1100) or e-Daakhil.</i>",
                            body_style,
                        ),
                    ]
                ],
                colWidths=[38 * mm, 134 * mm],
            )
            qr_box.setStyle(
                TableStyle(
                    [
                        ("BOX", (0, 0), (-1, -1), 0.75, teal),
                        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0F7FF")),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            elements.append(qr_box)
        except Exception:
            pass

    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(
            "Disclaimer: This packet is an assistive citizen draft generated by Praja Connect. "
            "It does not bypass logins, OTPs, or CAPTCHAs and does not auto-submit to government portals. "
            "Please verify all facts, receipts, and personal details before submitting officially.",
            note_style,
        )
    )

    doc.build(elements)
    return buf.getvalue()
