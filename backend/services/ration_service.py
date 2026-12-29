import json
import re
from typing import Any, Dict, List, Optional
from backend.config import DATA_DIR

PDS_RULES = json.loads((DATA_DIR / "pds_rules.json").read_text(encoding="utf-8"))
RATION_CARDS_DATA = json.loads((DATA_DIR / "sample_ration_cards.json").read_text(encoding="utf-8"))


def get_card_types() -> Dict[str, Any]:
    return {
        **PDS_RULES,
        "ap_districts": RATION_CARDS_DATA.get("ap_districts", []),
        "sample_card_numbers": list(RATION_CARDS_DATA.get("cards", {}).keys()),
    }


def get_sample_ration_cards() -> Dict[str, Any]:
    return RATION_CARDS_DATA


def lookup_ration_card(card_number: str) -> Dict[str, Any]:
    """Validate an AP Ration/Rice Card number and fetch demo details when present."""
    raw = re.sub(r"[\s\-]+", "", (card_number or "").strip().upper())
    if not raw:
        return {
            "found": False,
            "valid_format": False,
            "card_number": "",
            "message_en": "Please enter a Ration / Rice Card number.",
            "message_te": "దయచేసి రేషన్ / రైస్ కార్డ్ నంబర్ నమోదు చేయండి.",
            "message_tenglish": "Dayachesi Ration / Rice Card number enter cheyandi.",
            "official_portals": ["https://epds1.ap.gov.in/", "https://aepos.ap.gov.in/"],
        }

    # AP Rice/Ration Card formats: WAP/AAY/PHH/ANN + 8-13 digits, OR 10-16 digit numeric Rice Card ID
    valid_fmt = bool(re.fullmatch(r"[A-Z]{2,4}\d{8,14}|\d{10,16}", raw))
    cards = RATION_CARDS_DATA.get("cards", {})
    if raw in cards:
        c = cards[raw]
        return {
            "found": True,
            "valid_format": True,
            "source": "sample_demo_registry",
            "card_number": raw,
            "card": c,
            "dataset_note": RATION_CARDS_DATA["dataset_note"],
            "official_portals": ["https://epds1.ap.gov.in/", "https://aepos.ap.gov.in/"],
            "reply_en": (
                f"Loaded sample ration card {raw} for {c['holder_name']} ({c['members']} members, "
                f"FPS {c['fps_number']}, {c['district']})."
            ),
            "reply_te": (
                f"{c['holder_name']} గారి నమూనా రేషన్ కార్డ్ {raw} వివరాలు లభించాయి "
                f"({c['members']} మంది, FPS {c['fps_number']}, {c['district']})."
            ),
            "reply_tenglish": (
                f"{c['holder_name']} sample ration card {raw} details vachayi "
                f"({c['members']} members, FPS {c['fps_number']}, {c['district']})."
            ),
            "trace": [
                {"step": "Ration Card Format Valid", "detail": f"Card ID: {raw}", "status": "done"},
                {"step": "Sample PDS Record Matched", "detail": f"{c['holder_name']} | {c['card_type']} | {c['members']} members | {c['fps_number']}", "status": "done"},
            ],
        }

    return {
        "found": False,
        "valid_format": valid_fmt,
        "source": "official_portal_required",
        "card_number": raw,
        "official_portals": ["https://epds1.ap.gov.in/", "https://aepos.ap.gov.in/"],
        "message_en": (
            f"Card format {'looks valid' if valid_fmt else 'needs checking (expected e.g. WAP1234567890 or 12-15 digits)'}. "
            "Live AP Civil Supplies servers (epds1.ap.gov.in / aepos.ap.gov.in) require citizen OTP/CAPTCHA and have no open public JSON API, "
            "so real-time fetching cannot happen automatically. Please verify your live status on the official portal and enter your member count & FPS number below to calculate your exact quota."
        ),
        "message_te": (
            f"కార్డ్ నంబర్ ఫార్మాట్ {'సరిగ్గా ఉంది' if valid_fmt else 'తనిఖీ చేయండి (ఉదా: WAP1234567890)'}. "
            "లైవ్ ఏపీ పౌర సరఫరాల వెబ్‌సైట్ (epds1.ap.gov.in / aepos.ap.gov.in) OTP/CAPTCHA రక్షణలో ఉంటుంది, ఓపెన్ API లేదు. "
            "అధికారిక పోర్టల్‌లో మీ కార్డ్ వివరాలు చూసి, ఇక్కడ సభ్యుల సంఖ్య & FPS నంబర్ నమోదు చేసి కోటా లెక్కించండి."
        ),
        "message_tenglish": (
            f"Card format {'valid ga undi' if valid_fmt else 'check cheyandi (eg: WAP1234567890)'}. "
            "Live AP PDS servers (epds1.ap.gov.in / aepos.ap.gov.in) OTP/CAPTCHA tho protect chesi untayi, open API ledu. "
            "Official portal lo real details chusi ikkada members & FPS number enter cheyandi."
        ),
        "trace": [
            {"step": "Ration Card Format Check", "detail": f"{raw} → {'Valid format' if valid_fmt else 'Non-standard format'}", "status": "done" if valid_fmt else "warn"},
            {"step": "Live Portal Required", "detail": "Not in local sample registry; citizen guided to official epds1.ap.gov.in / aepos.ap.gov.in.", "status": "warn"},
        ],
    }


def check_ration_allocation(
    card_type: str = "rice_bpl",
    members: int = 4,
    received_rice_kg: Optional[float] = None,
    received_sugar_kg: Optional[float] = None,
    received_dal_kg: Optional[float] = None,
    extra_cash_demanded: float = 0.0,
) -> Dict[str, Any]:
    cards = PDS_RULES["cards"]
    key = card_type if card_type in cards else "rice_bpl"
    rule = cards[key]
    members = max(1, min(15, int(members or 1)))

    if rule["mode"] == "fixed_rice":
        entitled_rice = float(rule["fixed_rice_kg"])
    else:
        entitled_rice = min(float(rule["rice_max_kg"]), float(rule["rice_kg_per_member"]) * members)

    entitled_sugar = float(rule["sugar_kg_per_card"])
    entitled_dal = float(rule["toor_dal_kg_per_card"])

    rec_rice = entitled_rice if received_rice_kg is None else max(0.0, float(received_rice_kg))
    rec_sugar = entitled_sugar if received_sugar_kg is None else max(0.0, float(received_sugar_kg))
    rec_dal = entitled_dal if received_dal_kg is None else max(0.0, float(received_dal_kg))

    short_rice = round(max(0.0, entitled_rice - rec_rice), 2)
    short_sugar = round(max(0.0, entitled_sugar - rec_sugar), 2)
    short_dal = round(max(0.0, entitled_dal - rec_dal), 2)

    mv = rule["market_value_rs"]
    op = rule["official_prices_rs"]
    estimated_loss_rs = round(
        short_rice * mv["rice"] + short_sugar * mv["sugar"] + short_dal * mv["toor_dal"] + max(0.0, float(extra_cash_demanded or 0)),
        2,
    )
    official_total_cost = round(
        entitled_rice * op["rice"] + entitled_sugar * op["sugar"] + entitled_dal * op["toor_dal"],
        2,
    )

    items = [
        {
            "item": "Rice (బియ్యం)",
            "unit": "kg",
            "entitled": entitled_rice,
            "received": rec_rice,
            "shortfall": short_rice,
            "official_price_per_unit": op["rice"],
            "est_loss_rs": round(short_rice * mv["rice"], 2),
        },
        {
            "item": "Sugar (పంచదార)",
            "unit": "kg",
            "entitled": entitled_sugar,
            "received": rec_sugar,
            "shortfall": short_sugar,
            "official_price_per_unit": op["sugar"],
            "est_loss_rs": round(short_sugar * mv["sugar"], 2),
        },
        {
            "item": "Toor Dal / Red Gram (కందిపప్పు)",
            "unit": "kg",
            "entitled": entitled_dal,
            "received": rec_dal,
            "shortfall": short_dal,
            "official_price_per_unit": op["toor_dal"],
            "est_loss_rs": round(short_dal * mv["toor_dal"], 2),
        },
    ]

    has_shortfall = (short_rice + short_sugar + short_dal) > 0 or float(extra_cash_demanded or 0) > 0
    if has_shortfall:
        parts = []
        if short_rice > 0:
            parts.append(f"{short_rice:g} kg rice")
        if short_sugar > 0:
            parts.append(f"{short_sugar:g} kg sugar")
        if short_dal > 0:
            parts.append(f"{short_dal:g} kg toor dal")
        if extra_cash_demanded > 0:
            parts.append(f"₹{extra_cash_demanded:g} extra cash demanded")
        short_str = ", ".join(parts)
        reply_en = (
            f"Shortfall detected! For your {rule['label']} ({members} members), you are short by {short_str}. "
            f"Estimated value loss is ₹{estimated_loss_rs:.0f}. Follow the side guide to file a Civil Supplies complaint."
        )
        reply_te = (
            f"రేషన్ లోపం గుర్తించబడింది! మీ {rule['label_te']} ({members} మంది) కార్డుకు {short_str} తక్కువ వచ్చింది. "
            f"సుమారు ₹{estimated_loss_rs:.0f} నష్టం. పక్కన ఉన్న గైడ్ చూసి వెంటనే సివిల్ సప్లైస్ ఫిర్యాదు చేయండి."
        )
        reply_teng = (
            f"Ration shortfall dorikindi! Mee {rule['label']} ({members} members) card ki {short_str} takkuva vachindi. "
            f"Estimated loss ₹{estimated_loss_rs:.0f}. Side guide follow ayyi Civil Supplies complaint ivvandi."
        )
    else:
        reply_en = (
            f"For your {rule['label']} with {members} members, your monthly entitlement is "
            f"{entitled_rice:g} kg rice, {entitled_sugar:g} kg sugar, and {entitled_dal:g} kg toor dal "
            f"(estimated subsidized total ₹{official_total_cost:.0f}). Everything received matches!"
        )
        reply_te = (
            f"మీ {rule['label_te']} ({members} మంది) నెలవారీ కోటా: {entitled_rice:g} కేజీల బియ్యం, "
            f"{entitled_sugar:g} కేజీల పంచదార, {entitled_dal:g} కేజీల కందిపప్పు. అన్నీ సరిగ్గా అందాయి!"
        )
        reply_teng = (
            f"Mee {rule['label']} ({members} members) nelavari quota: {entitled_rice:g} kg biyyam, "
            f"{entitled_sugar:g} kg panchadara, {entitled_dal:g} kg kandipappu. Anni sarigga andayi!"
        )

    return {
        "status": "SHORTFALL_FOUND" if has_shortfall else "ENTITLEMENT_OK",
        "card_type": key,
        "card_label": rule["label"],
        "card_label_te": rule["label_te"],
        "members": members,
        "items": items,
        "extra_cash_demanded": round(float(extra_cash_demanded or 0), 2),
        "official_total_cost_rs": official_total_cost,
        "estimated_loss_rs": estimated_loss_rs,
        "dataset_note": PDS_RULES["dataset_note"],
        "reply_en": reply_en,
        "reply_te": reply_te,
        "reply_tenglish": reply_teng,
        "trace": [
            {"step": "PDS Rule Loaded", "detail": f"Card: {rule['label']}, Members: {members}", "status": "done"},
            {"step": "Quota Math Verified", "detail": f"Entitled {entitled_rice:g} kg rice, {entitled_sugar:g} kg sugar, {entitled_dal:g} kg dal.", "status": "done"},
            {"step": "Shortfall Audit", "detail": f"Status: {'SHORTFALL_FOUND' if has_shortfall else 'OK'} | Est. loss ₹{estimated_loss_rs:.0f}", "status": "done"},
        ],
    }
