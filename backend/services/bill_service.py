import base64
import json
import re
from typing import Any, Dict, List, Optional
import httpx
from backend.config import get_gemini_key, get_gemini_model

SUSPICIOUS_FEE_KEYWORDS = [
    ("service charge", "Voluntary/discretionary service charge — legally optional for consumers (CCPA guidelines)."),
    ("packing", "Unexpected packing charge — verify if clearly disclosed before ordering."),
    ("carry bag", "Carry bag fee — extra charge for branded/logo bags is prohibited in consumer rulings."),
    ("handling", "Unexplained handling/convenience fee added to bill."),
    ("tip", "Staff tip added without explicit citizen consent."),
    ("convenience", "Unjustified convenience fee on a standard counter bill."),
    ("extra", "Unexplained extra charge detected on receipt."),
    ("misc", "Vague miscellaneous fee without item details."),
]

SAMPLE_BILLS: Dict[str, Dict[str, Any]] = {
    "sample_overcharged_bill.png": {
        "shop_name": "Sri Lakshmi General & Family Diner",
        "bill_no": "INV-2026-4419",
        "date": "2026-12-29",
        "ocr_engine": "sample_demo_bill",
        "items": [
            {"name": "Sona Masoori Rice (5 kg)", "qty": 1, "unit_price": 270, "amount": 270, "mrp": 270},
            {"name": "Sunflower Oil (1L)", "qty": 2, "unit_price": 155, "amount": 310, "mrp": 140},
            {"name": "Masala Dosa", "qty": 2, "unit_price": 80, "amount": 160, "mrp": None},
            {"name": "Masala Dosa", "qty": 2, "unit_price": 80, "amount": 160, "mrp": None},
            {"name": "Packaged Water Bottle (1L)", "qty": 1, "unit_price": 35, "amount": 35, "mrp": 20},
            {"name": "Service Charge (10%)", "qty": 1, "unit_price": 94, "amount": 94, "mrp": None},
            {"name": "Carry Bag / Packing Fee", "qty": 1, "unit_price": 25, "amount": 25, "mrp": None},
        ],
        "printed_subtotal": 1054,
        "printed_tax": 47,
        "printed_total": 1150,
    },
    "sample_clean_bill.png": {
        "shop_name": "Rythu Mitra Fresh Mart",
        "bill_no": "INV-2026-1082",
        "date": "2026-12-29",
        "ocr_engine": "sample_demo_bill",
        "items": [
            {"name": "Tomato (2 kg)", "qty": 2, "unit_price": 34, "amount": 68, "mrp": None},
            {"name": "Onion (2 kg)", "qty": 2, "unit_price": 42, "amount": 84, "mrp": None},
            {"name": "Toor Dal (1 kg)", "qty": 1, "unit_price": 148, "amount": 148, "mrp": 155},
            {"name": "Iodised Salt (1 kg)", "qty": 1, "unit_price": 26, "amount": 26, "mrp": 28},
        ],
        "printed_subtotal": 326,
        "printed_tax": 0,
        "printed_total": 326,
    },
}


async def _extract_bill_with_gemini(image_bytes: bytes, mime_type: str) -> Optional[Dict[str, Any]]:
    api_key = get_gemini_key()
    if not api_key:
        return None
    prompt = (
        "Read this bill/receipt photo carefully and return ONLY valid JSON with keys: "
        "shop_name (string), bill_no (string), date (string), "
        "items (array of {name, qty, unit_price, amount, mrp}), "
        "printed_subtotal (number), printed_tax (number), printed_total (number). "
        "Use null for unknown mrp. Output raw JSON only without markdown fences."
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{get_gemini_model()}:generateContent?key={api_key}"
    body = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": mime_type or "image/jpeg",
                            "data": base64.b64encode(image_bytes).decode("utf-8"),
                        }
                    },
                ]
            }
        ],
        "generationConfig": {"temperature": 0.1},
    }
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=body)
            if resp.status_code != 200:
                return None
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
            parsed = json.loads(text)
            parsed["ocr_engine"] = "gemini_vision_ocr"
            return parsed
    except Exception:
        return None


def _parse_receipt_text(raw_text: str, voice_note: str) -> Dict[str, Any]:
    """Deterministic fallback parser when user pastes bill lines or describes charges by voice."""
    items: List[Dict[str, Any]] = []
    printed_total: Optional[float] = None
    printed_tax = 0.0

    for line in (raw_text or "").splitlines():
        clean = line.strip()
        if not clean:
            continue
        low = clean.lower()
        m_total = re.search(r"\b(?:total|grand total|net payable|paid)\b[^0-9]*(\d+(?:\.\d+)?)", low)
        if m_total:
            printed_total = float(m_total.group(1))
            continue
        m_tax = re.search(r"\b(?:gst|tax|cgst|sgst)\b[^0-9]*(\d+(?:\.\d+)?)", low)
        if m_tax:
            printed_tax += float(m_tax.group(1))
            continue
        # Match "Item Name  2 x 80 = 160" or "Item Name  160"
        m_qty = re.search(r"^(.+?)\s+(\d+(?:\.\d+)?)\s*[xX*]\s*(\d+(?:\.\d+)?)\s*(?:=)?\s*(\d+(?:\.\d+)?)?$", clean)
        if m_qty:
            name = m_qty.group(1).strip(" -:")
            qty = float(m_qty.group(2))
            unit_p = float(m_qty.group(3))
            amt = float(m_qty.group(4)) if m_qty.group(4) else round(qty * unit_p, 2)
            items.append({"name": name, "qty": qty, "unit_price": unit_p, "amount": amt, "mrp": None})
            continue
        m_simple = re.search(r"^(.+?)\s+(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)\s*$", clean, re.IGNORECASE)
        if m_simple:
            name = m_simple.group(1).strip(" -:")
            amt = float(m_simple.group(2))
            items.append({"name": name, "qty": 1, "unit_price": amt, "amount": amt, "mrp": None})

    # If user only spoke the problem in voice note without OCR/text items
    if not items and voice_note:
        amt_match = re.findall(r"(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)\s*(?:rs|rupees?|రూపాయలు)?", voice_note, re.IGNORECASE)
        extra_amt = float(amt_match[0]) if amt_match else 0.0
        if extra_amt > 0:
            items.append({
                "name": f"Reported Charge ({voice_note[:40]})",
                "qty": 1,
                "unit_price": extra_amt,
                "amount": extra_amt,
                "mrp": None,
            })

    computed_sum = round(sum(float(i["amount"]) for i in items), 2)
    return {
        "shop_name": "Uploaded Bill / Receipt",
        "bill_no": "USER-UPLOAD",
        "date": "2026-12-29",
        "ocr_engine": "text_and_voice_parser",
        "items": items,
        "printed_subtotal": computed_sum,
        "printed_tax": round(printed_tax, 2),
        "printed_total": printed_total if printed_total is not None else round(computed_sum + printed_tax, 2),
    }


def audit_bill_data(bill: Dict[str, Any], voice_note: str = "") -> Dict[str, Any]:
    """Pure-code deterministic forensic bill audit — zero math hallucinations."""
    items = bill.get("items") or []
    findings: List[Dict[str, Any]] = []
    seen_items: Dict[str, int] = {}
    computed_items_sum = 0.0
    extra_recoverable = 0.0

    normalized_items = []
    for idx, it in enumerate(items):
        name = str(it.get("name") or f"Item {idx+1}").strip()
        qty = float(it.get("qty") or 1)
        unit_price = float(it.get("unit_price") or it.get("amount") or 0)
        amount = float(it.get("amount") if it.get("amount") is not None else qty * unit_price)
        mrp = float(it["mrp"]) if it.get("mrp") not in (None, "", 0, "0") else None
        expected_line = round(qty * unit_price, 2)
        computed_items_sum += amount

        row_flags: List[str] = []

        # 1. Line arithmetic check
        if abs(expected_line - amount) > 0.5:
            diff = round(amount - expected_line, 2)
            row_flags.append("MATH_ERROR")
            findings.append({
                "severity": "high",
                "type": "Line Math Error",
                "item": name,
                "amount": abs(diff),
                "detail": f"{qty} × ₹{unit_price:.2f} should be ₹{expected_line:.2f}, but billed ₹{amount:.2f} (diff ₹{diff:+.2f}).",
            })
            if diff > 0:
                extra_recoverable += diff

        # 2. Over-MRP check
        if mrp is not None and unit_price > mrp + 0.01:
            over = round((unit_price - mrp) * qty, 2)
            row_flags.append("OVER_MRP")
            findings.append({
                "severity": "high",
                "type": "Over-MRP Charge",
                "item": name,
                "amount": over,
                "detail": f"Charged ₹{unit_price:.2f} per unit against printed MRP ₹{mrp:.2f} — illegal excess of ₹{over:.2f}.",
            })
            extra_recoverable += over

        # 3. Suspicious extra fee check
        low_name = name.lower()
        for kw, reason in SUSPICIOUS_FEE_KEYWORDS:
            if kw in low_name:
                row_flags.append("EXTRA_FEE")
                findings.append({
                    "severity": "high" if kw in ("service charge", "carry bag", "extra") else "medium",
                    "type": "Suspicious Extra Fee",
                    "item": name,
                    "amount": amount,
                    "detail": f"₹{amount:.2f} — {reason}",
                })
                extra_recoverable += amount
                break

        # 4. Duplicate line detection
        key = f"{low_name}|{qty}|{unit_price}"
        if key in seen_items:
            row_flags.append("DUPLICATE")
            findings.append({
                "severity": "high",
                "type": "Possible Duplicate Entry",
                "item": name,
                "amount": amount,
                "detail": f"'{name}' (₹{amount:.2f}) appears twice on this bill — confirm if you actually received it twice.",
            })
            extra_recoverable += amount
        else:
            seen_items[key] = idx

        normalized_items.append({
            "name": name,
            "qty": qty,
            "unit_price": unit_price,
            "mrp": mrp,
            "amount": amount,
            "flags": row_flags,
        })

    printed_tax = float(bill.get("printed_tax") or 0)
    computed_grand = round(computed_items_sum + printed_tax, 2)
    printed_total = float(bill.get("printed_total") or computed_grand)
    total_diff = round(printed_total - computed_grand, 2)

    if abs(total_diff) > 1.0:
        findings.append({
            "severity": "high",
            "type": "Wrong Grand Total",
            "item": "Bill Total",
            "amount": abs(total_diff),
            "detail": f"Items (₹{computed_items_sum:.2f}) + Tax (₹{printed_tax:.2f}) = ₹{computed_grand:.2f}, but printed total is ₹{printed_total:.2f} (mismatch ₹{total_diff:+.2f}).",
        })
        if total_diff > 0:
            extra_recoverable += total_diff

    # Also check voice note clues
    low_voice = (voice_note or "").lower()
    if any(k in low_voice for k in ["extra", "wrong", "service charge", "gst", "over", "double", "twice", "తప్పు", "ఎక్కువ", "రెండుసార్లు"]):
        voice_context = f"Voice concern noted: \"{voice_note.strip()}\""
    else:
        voice_context = voice_note.strip() if voice_note else "No extra voice note provided."

    extra_recoverable = round(extra_recoverable, 2)
    status = "ISSUES_FOUND" if findings else "CLEAN_BILL"

    if findings:
        top_issues = ", ".join(sorted({f["type"] for f in findings}))
        reply_en = (
            f"Warning! I checked the bill from {bill.get('shop_name', 'the shop')} and found {len(findings)} issue(s): "
            f"{top_issues}. Estimated extra or disputed amount is ₹{extra_recoverable:.0f}. "
            f"You can tap 'File Complaint' to draft an official consumer complaint right away."
        )
        reply_te = (
            f"జాగ్రత్త! {bill.get('shop_name', 'ఈ షాప్')} బిల్లులో {len(findings)} సమస్యలు గుర్తించాను ({top_issues}). "
            f"సుమారు ₹{extra_recoverable:.0f} అదనపు లేదా తప్పు ఛార్జీ కనిపిస్తోంది. "
            f"వెంటనే ఫిర్యాదు డ్రాఫ్ట్ చేయడానికి 'File Complaint' బటన్ నొక్కండి."
        )
        reply_teng = (
            f"Jagratta! {bill.get('shop_name', 'ee shop')} bill lo {len(findings)} issues dorikayi ({top_issues}). "
            f"Sumaru ₹{extra_recoverable:.0f} extra charge undi. Ventane Complaint draft cheyandi."
        )
    else:
        reply_en = (
            f"Good news! The bill from {bill.get('shop_name', 'the shop')} totals ₹{printed_total:.2f} accurately "
            f"with no extra fees, duplicate charges, or over-MRP issues detected."
        )
        reply_te = (
            f"శుభవార్త! {bill.get('shop_name', 'ఈ షాప్')} బిల్లు మొత్తం ₹{printed_total:.2f} సరిగ్గా ఉంది. "
            f"ఎలాంటి అదనపు ఛార్జీలు, డూప్లికేట్ ఐటమ్స్ లేదా అధిక MRP గుర్తించబడలేదు."
        )
        reply_teng = (
            f"Good news! {bill.get('shop_name', 'ee shop')} bill total ₹{printed_total:.2f} correct ga undi. "
            f"Extra charges leda over-MRP levu."
        )

    return {
        "status": status,
        "shop_name": bill.get("shop_name", "Shop"),
        "bill_no": bill.get("bill_no", ""),
        "date": bill.get("date", ""),
        "ocr_engine": bill.get("ocr_engine", "local_deterministic"),
        "items": normalized_items,
        "computed_items_sum": round(computed_items_sum, 2),
        "printed_tax": round(printed_tax, 2),
        "computed_grand_total": computed_grand,
        "printed_total": round(printed_total, 2),
        "total_mismatch": total_diff,
        "extra_recoverable_rs": extra_recoverable,
        "findings": findings,
        "voice_context": voice_context,
        "reply_en": reply_en,
        "reply_te": reply_te,
        "reply_tenglish": reply_teng,
    }


async def analyze_bill(
    image_bytes: Optional[bytes] = None,
    filename: str = "",
    mime_type: str = "image/jpeg",
    sample_id: str = "",
    bill_text: str = "",
    voice_note: str = "",
) -> Dict[str, Any]:
    trace: List[Dict[str, str]] = []
    bill_data: Optional[Dict[str, Any]] = None

    if sample_id and sample_id in SAMPLE_BILLS:
        bill_data = SAMPLE_BILLS[sample_id]
        trace.append({"step": "Bill Loaded", "detail": f"Loaded demo sample: {sample_id}", "status": "done"})
    elif filename in SAMPLE_BILLS:
        bill_data = SAMPLE_BILLS[filename]
        trace.append({"step": "Bill Matched", "detail": f"Recognized sample bill: {filename}", "status": "done"})
    elif image_bytes and get_gemini_key():
        trace.append({"step": "Vision OCR", "detail": "Calling Gemini Vision to read bill lines...", "status": "done"})
        bill_data = await _extract_bill_with_gemini(image_bytes, mime_type)
        if not bill_data:
            trace.append({"step": "OCR Fallback", "detail": "Vision unavailable; using text/voice parser.", "status": "warn"})

    if not bill_data:
        if bill_text or voice_note:
            bill_data = _parse_receipt_text(bill_text, voice_note)
            trace.append({"step": "Receipt Parser", "detail": f"Parsed {len(bill_data['items'])} line(s) from text/voice.", "status": "done"})
        else:
            bill_data = SAMPLE_BILLS["sample_overcharged_bill.png"]
            trace.append({
                "step": "Photo Captured (Demo OCR Mode)",
                "detail": "No GEMINI_API_KEY configured for arbitrary photo OCR; audited with sample receipt. Add GEMINI_API_KEY in .env for live OCR on any custom bill.",
                "status": "warn",
            })

    result = audit_bill_data(bill_data, voice_note=voice_note)
    trace.append({
        "step": "Deterministic Math Audit",
        "detail": f"Checked {len(result['items'])} lines; found {len(result['findings'])} issue(s); disputed ₹{result['extra_recoverable_rs']:.0f}.",
        "status": "done",
    })
    trace.append({"step": "Voice Explanation Ready", "detail": "Prepared Telugu & English spoken summary.", "status": "done"})
    result["trace"] = trace
    return result
