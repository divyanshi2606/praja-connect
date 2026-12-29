import json
import re
from typing import Any, Dict, List, Optional
import httpx
from backend.config import get_gemini_key, get_gemini_model
from backend.services.voice_service import normalize_voice_lang


async def _ask_gemini_aha(question: str, mode: str, profile: Dict[str, Any]) -> Optional[str]:
    api_key = get_gemini_key()
    if not api_key:
        return None
    lang_instr = (
        "Reply strictly in simple, natural Telugu script (తెలుగు)."
        if mode == "te-IN"
        else (
            "Reply strictly in friendly Tenglish (Telugu written using English alphabet, easy to read)."
            if mode == "tenglish"
            else "Reply in clear, simple Indian English."
        )
    )
    safe_profile = {
        k: v
        for k, v in (profile or {}).items()
        if k not in ("aadhaar_no", "phone") and v
    }
    prompt = (
        f"You are Aha, the friendly voice AI assistant inside Praja Connect (an Andhra Pradesh consumer protection, "
        f"food safety, ration/PDS, fair-price, and grievance drafting web app). "
        f"{lang_instr} Keep the answer concise (2-4 short sentences), helpful, accurate, and practical. "
        f"Never give medical diagnoses or ask users to bypass government CAPTCHAs/OTPs. "
        f"User non-sensitive profile context: {json.dumps(safe_profile, ensure_ascii=False)}\n"
        f"User question: {question}"
    )
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{get_gemini_model()}:generateContent?key={api_key}"
    )
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 320},
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, json=body)
            if resp.status_code == 200:
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                if text:
                    return text
    except Exception:
        pass
    return None


def _local_aha_reply(question: str, profile: Dict[str, Any]) -> Dict[str, str]:
    q = (question or "").lower()
    name = (profile.get("name") or "").strip()
    greet = f"{name}, " if name else ""
    allergies = str(profile.get("allergies") or "").strip()
    diseases = str(profile.get("diseases") or "").strip()
    ration_no = str(profile.get("ration_card_no") or "").strip()

    if any(k in q for k in ["service charge", "gst", "extra charge", "mrp", "bill", "carry bag", "బిల్లు", "ఛార్జ్"]):
        return {
            "en": f"{greet}under Indian consumer rules, service charge in restaurants is strictly voluntary, selling packaged goods above printed MRP is illegal, and extra fees for logo carry bags are prohibited. Open Bill Guard, upload or snap the bill photo, and tap Escalate to draft a Legal Metrology / NCH (1915) complaint.",
            "te": f"{greet}భారత వినియోగదారుల నిబంధనల ప్రకారం హోటల్ సర్వీస్ ఛార్జ్ తప్పనిసరి కాదు, MRP కంటే ఎక్కువ వసూలు చేయడం చట్టవిరుద్ధం, మరియు లోగో క్యారీ బ్యాగ్‌కు అదనపు డబ్బు అడగకూడదు. బిల్ గార్డ్‌లో ఫోటో అప్‌లోడ్ చేసి, సమస్య ఉంటే NCH (1915) ఫిర్యాదు డ్రాఫ్ట్ చేయండి.",
            "tenglish": f"{greet}consumer rules prakaram restaurant service charge compulsory kadu, MRP kanna ekkuva charge cheyadam illegal, logo carry bag fee kuda adagakudadu. Bill Guard lo photo upload chesi NCH (1915) complaint draft ready cheyandi.",
        }

    if any(k in q for k in ["ration", "pds", "rice card", "dealer", "fps", "biyyam", "రేషన్", "బియ్యం"]):
        card_note = f" Your saved card number is {ration_no}." if ration_no else ""
        return {
            "en": f"{greet}for AP Rice/BPL cards, monthly quota is 5 kg rice per member (max 25 kg sample norm), plus sugar & toor dal; AAY cards get 35 kg fixed rice. If your FPS dealer gives less or asks extra cash, use Ration Guard to calculate the exact loss and follow the side guide to complain on aepos.ap.gov.in / PGRS (1100) or call 1967.{card_note}",
            "te": f"{greet}ఏపీ రైస్/తెల్ల కార్డుకు నెలకు ప్రతి సభ్యునికి 5 కేజీల బియ్యం, AAY కార్డుకు 35 కేజీల బియ్యం మరియు చక్కెర, కందిపప్పు అందుతాయి. డీలర్ తక్కువ ఇస్తే లేదా అదనపు డబ్బు అడిగితే, రేషన్ గార్డ్‌లో నష్టం లెక్కించి సైడ్ గైడ్ ద్వారా 1967 / PGRS 1100 / aepos.ap.gov.in లో ఫిర్యాదు చేయండి.",
            "tenglish": f"{greet}AP Rice/BPL card ki per member 5 kg biyyam (AAY ki 35 kg) ostayi. Dealer takkuva iste leda extra dabbulu adigithe, Ration Guard lo check chesi side guide prakaram 1967 / PGRS 1100 / aepos.ap.gov.in lo complaint ivvandi.",
        }

    if any(k in q for k in ["food", "allerg", "diabetes", "bp", "qr", "barcode", "label", "eat", "safe", "junk", "అలర్జీ", "షుగర్", "తిండి"]):
        prof_hint = ""
        if allergies or diseases:
            prof_hint = f" I checked your profile (Allergies: {allergies or 'none'}, Conditions: {diseases or 'none'})."
        return {
            "en": f"{greet}open Food & Health Guard and tap Scan Label / QR Camera to scan a packet photo or barcode.{prof_hint} Praja Connect compares ingredients against your allergies, health conditions, and junk additives, then reads out a voice verdict advising whether to avoid it.",
            "te": f"{greet}ఫుడ్ & హెల్త్ గార్డ్ ఓపెన్ చేసి 'Scan Label / QR Camera' నొక్కి ప్రొడక్ట్ ఫోటో లేదా బార్‌కోడ్ స్కాన్ చేయండి. మీ ప్రొఫైల్‌లోని అలర్జీలు, షుగర్/బీపీ వివరాలు మరియు జంక్ పదార్థాలతో పోల్చి, దాన్ని తినవచ్చో లేదో వాయిస్ నోట్‌లో చెబుతాను.",
            "tenglish": f"{greet}Food & Health Guard open chesi Scan Label / QR Camera tho packet photo leda barcode scan cheyandi. Mee allergies mariyu health conditions tho compare chesi, product avoid cheyalo ledo voice note lo cheptanu.",
        }

    if any(k in q for k in ["price", "tomato", "onion", "dal", "expensive", "spike", "ధర", "రేటు"]):
        return {
            "en": f"{greet}use Fair-Price Check to speak or type any item name in Telugu, English, or Tenglish along with the quoted price. It compares the rate against AP Rythu Bazaar sample benchmarks and flags unusual price spikes.",
            "te": f"{greet}ఫెయిర్ ప్రైస్ చెక్‌లో ఏ వస్తువు పేరైనా తెలుగు, ఇంగ్లీష్ లేదా టెంగ్లిష్‌లో చెప్పి ధర వేయండి. ఏపీ రైతు బజార్ సగటు ధరలతో పోల్చి అధిక ధర ఉంటే వెంటనే హెచ్చరిస్తాను.",
            "tenglish": f"{greet}Fair-Price Check lo item peru mariyu shop price chepthe, AP market benchmark rates tho compare chesi spike undo ledo ventane cheptanu.",
        }

    if any(k in q for k in ["complaint", "file", "portal", "nch", "fssai", "pgrs", "pdf", "qr", "ఫిర్యాదు", "కంప్లైంట్"]):
        return {
            "en": f"{greet}go to Complaint Assistant, fill or speak your problem, and tap Generate Draft. Then follow the step-by-step Side Guide to submit directly on the official portal (NCH 1915, FSSAI 1800-112-100, AP Civil Supplies 1967, or PGRS 1100) with your PDF + QR packet.",
            "te": f"{greet}కంప్లైంట్ అసిస్టెంట్‌లోకి వెళ్లి మీ సమస్యను వాయిస్ లేదా టెక్స్ట్‌తో చెప్పి డ్రాఫ్ట్ తయారు చేయండి. తర్వాత పక్కనే ఉన్న స్టెప్-బై-స్టెప్ గైడ్ చూసి NCH (1915), FSSAI (1800-112-100), రేషన్ (1967) లేదా PGRS (1100) అధికారిక పోర్టల్‌లో సమర్పించండి.",
            "tenglish": f"{greet}Complaint Assistant loki velli problem cheppi Draft generate cheyandi. Pakkane unna step-by-step side guide follow ayyi official portal lo (NCH 1915 / FSSAI / 1967 / PGRS 1100) PDF + QR tho submit cheyandi.",
        }

    if any(k in q for k in ["voice", "mic", "telugu", "language", "sarvam", "tenglish", "వాయిస్", "భాష"]):
        return {
            "en": f"{greet}you can switch website text between English and Telugu from the top bar, and pick English, Telugu, or Tenglish for voice inputs & AI voice answers. For natural Telugu speech-to-text and voice output on any device, add your Sarvam AI API key using the AI Keys button in the top bar.",
            "te": f"{greet}పై బార్‌లో వెబ్‌సైట్ భాషను తెలుగు లేదా ఇంగ్లీష్‌కు మార్చుకోవచ్చు. వాయిస్ కోసం ఇంగ్లీష్, తెలుగు, టెంగ్లిష్ అనే 3 ఆప్షన్లు ఉన్నాయి. అన్ని ఫోన్లలో స్పష్టమైన తెలుగు వాయిస్ కోసం పై బార్‌లోని AI Keys బటన్‌లో మీ Sarvam API కీని జత చేయండి.",
            "tenglish": f"{greet}top bar lo website language English/Telugu switch cheyachu, voice ki English/Telugu/Tenglish 3 options unnayi. Clear Telugu voice conversion kosam top bar AI Keys button lo mee Sarvam API key paste cheyandi.",
        }

    if any(k in q for k in ["profile", "aadhar", "aadhaar", "health", "bmi", "ప్రొఫైల్", "ఆధార్"]):
        return {
            "en": f"{greet}open Food & Health Guard → Personal Profile. Tap the top-right mic icon to hear Aha ask for every column (including Ration Card No., Aadhaar No., District, Mandal/Village, FPS No., and health details) in separate English or Telugu recordings. All profile data stays strictly on your device in localStorage.",
            "te": f"{greet}ఫుడ్ & హెల్త్ గార్డ్ → ప్రొఫైల్ సెక్షన్‌లో కుడి వైపు పైన ఉన్న మైక్ ఐకాన్ నొక్కండి. తెలుగు లేదా ఇంగ్లీష్‌లో ప్రతి కాలమ్ (రేషన్ కార్డ్, ఆధార్, జిల్లా, మండలం, FPS నంబర్, ఆరోగ్య వివరాలు) అడుగుతాను. మీ డేటా మీ ఫోన్/బ్రౌజర్‌లో మాత్రమే సురక్షితంగా ఉంటుంది.",
            "tenglish": f"{greet}Food & Health Guard -> Profile section top-right mic icon click cheyandi. English leda Telugu lo separate recordings tho prathi column details cheppochu. Mee data device lo localStorage lo matrame safe ga untundi.",
        }

    if any(k in q for k in ["hi", "hello", "namaskaram", "namaste", "aha", "who are you", "నమస్కారం", "హలో", "హాయ్"]):
        return {
            "en": f"Namaskaram {greet}I am Aha, your Praja Connect AI voice assistant! Ask me anything about wrong bills, MRP rules, food allergies & barcode scanning, AP ration quotas, market prices, or how to file an official consumer complaint.",
            "te": f"నమస్కారం {greet}నేను ఆహా (Aha), మీ ప్రజా కనెక్ట్ AI వాయిస్ అసిస్టెంట్! తప్పు బిల్లులు, అధిక MRP, ఫుడ్ అలర్జీలు & QR స్కాన్, ఏపీ రేషన్ కోటా, మార్కెట్ ధరలు లేదా అధికారిక ఫిర్యాదు చేయడం గురించి నన్ను ఏదైనా అడగండి.",
            "tenglish": f"Namaskaram {greet}nenu Aha, mee Praja Connect AI voice assistant! Wrong bills, MRP rules, food allergies & QR scan, AP ration quota, market rates leda complaint filing gurinchi edaina adagandi.",
        }

    return {
        "en": f"{greet}I'm Aha from Praja Connect! I can help with: (1) Wrong/over-MRP bills, (2) Food label & QR health checks, (3) AP Ration Card quotas & lookup, (4) Fair-Price checks, and (5) Step-by-step complaint filing guides. Try asking 'How do I complain about less ration?' or 'Is service charge mandatory?'.",
        "te": f"{greet}నేను ఆహా (Aha), ప్రజా కనెక్ట్ అసిస్టెంట్! నేను మీకు బిల్లు తనిఖీ, ఫుడ్ & QR ఆరోగ్య స్కాన్, ఏపీ రేషన్ కోటా, మార్కెట్ ధరలు మరియు ఫిర్యాదు గైడ్‌లలో సహాయం చేస్తాను. ఉదాహరణకు 'రేషన్ తక్కువ వస్తే ఎలా ఫిర్యాదు చేయాలి?' అని అడగండి.",
        "tenglish": f"{greet}nenu Aha, Praja Connect assistant! Bills check, food QR health scan, AP ration quota, fair-price check mariyu complaint guides lo help chestanu. 'Ration takkuva vaste ela complain cheyali?' ani try cheyandi.",
    }


async def chat_with_aha(
    message: str, language: str = "te-IN", profile: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    mode = normalize_voice_lang(language)
    prof = profile or {}
    clean_msg = (message or "").strip()
    if not clean_msg:
        clean_msg = "hello"

    gemini_reply = await _ask_gemini_aha(clean_msg, mode, prof)
    if gemini_reply:
        return {
            "ok": True,
            "name": "Aha",
            "engine": "gemini_ai",
            "language": mode,
            "reply": gemini_reply,
            "reply_en": gemini_reply if mode == "en-IN" else _local_aha_reply(clean_msg, prof)["en"],
            "reply_te": gemini_reply if mode == "te-IN" else _local_aha_reply(clean_msg, prof)["te"],
            "reply_tenglish": gemini_reply if mode == "tenglish" else _local_aha_reply(clean_msg, prof)["tenglish"],
        }

    local = _local_aha_reply(clean_msg, prof)
    selected = local["te"] if mode == "te-IN" else (local["tenglish"] if mode == "tenglish" else local["en"])
    return {
        "ok": True,
        "name": "Aha",
        "engine": "praja_connect_knowledge_base",
        "language": mode,
        "reply": selected,
        "reply_en": local["en"],
        "reply_te": local["te"],
        "reply_tenglish": local["tenglish"],
    }


def parse_profile_voice_text(text: str) -> Dict[str, Any]:
    """Extract structured profile fields from natural spoken English/Telugu/Tenglish dictation."""
    raw = (text or "").strip()
    low = raw.lower()
    extracted: Dict[str, Any] = {}

    # Name
    m_name = re.search(
        r"(?:my name is|name is|name|peru|పేరు)\s*[:\-]?\s*([A-Za-z\u0C00-\u0C7F ]{2,35}?)(?=[,.;]|\s+(?:age|gender|phone|mobile|height|weight|blood|allerg|disease|ration|aadhar|aadhaar|district|mandal|village|fps|vayasu|వయస్సు|ఫోన్|జిల్లా)|$)",
        raw,
        re.IGNORECASE,
    )
    if m_name:
        extracted["name"] = m_name.group(1).strip()

    # Age
    m_age = re.search(r"(?:age|vayasu|వయస్సు)\s*(?:is|:)?\s*(\d{1,3})", low)
    if m_age and 1 <= int(m_age.group(1)) <= 120:
        extracted["age"] = m_age.group(1)

    # Gender
    if re.search(r"\b(?:female|woman|girl|mahila|మహిళ|స్త్రీ)\b", low):
        extracted["gender"] = "Female"
    elif re.search(r"\b(?:male|man|boy|purush|పురుషుడు|అబ్బాయి)\b", low):
        extracted["gender"] = "Male"
    elif re.search(r"\b(?:other|ఇతర)\b", low):
        extracted["gender"] = "Other"

    # Phone (10 digits)
    digits_raw = re.sub(r"(\d)\s+(?=\d)", r"\1", raw)
    m_phone = re.search(r"(?:phone|mobile|contact|number|ఫోన్|మొబైల్)\s*(?:no|number|is|:)?\s*([6-9]\d{9})", digits_raw, re.IGNORECASE)
    if m_phone:
        extracted["phone"] = m_phone.group(1)

    # Aadhaar (12 digits)
    m_aadhaar = re.search(r"(?:aadhaar|aadhar|adhaar|ఆధార్)\s*(?:no|number|is|:)?\s*(\d{12})", digits_raw, re.IGNORECASE)
    if not m_aadhaar:
        m_aadhaar = re.search(r"\b(\d{12})\b", digits_raw)
    if m_aadhaar and m_aadhaar.group(1) != extracted.get("phone"):
        extracted["aadhaar_no"] = m_aadhaar.group(1)

    # Ration Card Number (alphanumeric WAP/AAY/PHH/ANN or 10-15 digits after keyword)
    m_ration = re.search(
        r"(?:ration\s*card|rice\s*card|ration|రేషన్\s*కార్డ్|కార్డ్)\s*(?:no|number|is|:)?\s*([A-Z]{2,4}\d{8,14}|\d{10,16})",
        digits_raw,
        re.IGNORECASE,
    )
    if m_ration:
        extracted["ration_card_no"] = m_ration.group(1).upper()

    # FPS Number
    m_fps = re.search(
        r"(?:fps|fair\s*price\s*shop|shop\s*number|షాప్\s*నంబర్)\s*(?:no|number|is|:)?\s*([A-Z0-9\-]{4,16})",
        digits_raw,
        re.IGNORECASE,
    )
    if m_fps:
        extracted["fps_number"] = m_fps.group(1).upper()

    # Height (cm)
    m_height = re.search(r"(?:height|ఎత్తు)\s*(?:is|:)?\s*(\d{2,3}(?:\.\d+)?)\s*(?:cm|centimeter)?", low)
    if m_height and 50 <= float(m_height.group(1)) <= 250:
        extracted["height_cm"] = float(m_height.group(1))

    # Weight (kg)
    m_weight = re.search(r"(?:weight|బరువు)\s*(?:is|:)?\s*(\d{2,3}(?:\.\d+)?)\s*(?:kg|kilo)?", low)
    if m_weight and 5 <= float(m_weight.group(1)) <= 300:
        extracted["weight_kg"] = float(m_weight.group(1))

    # Blood group
    m_blood = re.search(r"\b(AB|A|B|O)\s*(\+|\-|positive|negative|పాజిటివ్|నెగటివ్)\b", raw, re.IGNORECASE)
    if m_blood:
        sign = "+" if m_blood.group(2).lower() in ("+", "positive", "పాజిటివ్") else "-"
        extracted["blood_group"] = f"{m_blood.group(1).upper()}{sign}"

    # Allergies
    m_allergy = re.search(
        r"(?:allergies|allergy|allergic to|అలర్జీ|అలర్జీలు)\s*(?:is|are|:)?\s*([A-Za-z\u0C00-\u0C7F ,]+?)(?=[.;]|\s+(?:disease|health|diabetes|ration|aadhar|aadhaar|district|mandal|village|fps|height|weight|blood|జబ్బు|వ్యాధులు|జిల్లా)|$)",
        raw,
        re.IGNORECASE,
    )
    if m_allergy:
        extracted["allergies"] = m_allergy.group(1).strip(" ,")

    # Diseases
    m_dis = re.search(
        r"(?:diseases|disease|health\s*problems?|conditions?|వ్యాధులు|ఆరోగ్య\s*సమస్యలు)\s*(?:is|are|:)?\s*([A-Za-z\u0C00-\u0C7F ,]+?)(?=[.;]|\s+(?:allerg|ration|aadhar|aadhaar|district|mandal|village|fps|జిల్లా|మండలం)|$)",
        raw,
        re.IGNORECASE,
    )
    if m_dis:
        extracted["diseases"] = m_dis.group(1).strip(" ,")
    else:
        found_d = [
            label
            for kw, label in [
                ("diabetes", "Diabetes"),
                ("sugar", "Diabetes"),
                ("షుగర్", "Diabetes"),
                ("high bp", "High BP"),
                ("hypertension", "Hypertension"),
                ("బీపీ", "High BP"),
                ("asthma", "Asthma"),
                ("kidney", "Kidney"),
                ("heart", "Heart"),
                ("acidity", "Acidity"),
            ]
            if kw in low
        ]
        if found_d:
            extracted["diseases"] = ", ".join(dict.fromkeys(found_d))

    # District
    m_dist = re.search(
        r"(?:district|జిల్లా)\s*(?:is|:)?\s*([A-Za-z\u0C00-\u0C7F ()]+?)(?=[,.;]|\s+(?:mandal|village|fps|ration|aadhar|aadhaar|మండలం|గ్రామం)|$)",
        raw,
        re.IGNORECASE,
    )
    if m_dist:
        extracted["district"] = m_dist.group(1).strip()

    # Mandal / Village
    m_mv = re.search(
        r"(?:mandal|village|mandal/village|మండలం|గ్రామం)\s*(?:is|:)?\s*([A-Za-z\u0C00-\u0C7F /]+?)(?=[,.;]|\s+(?:fps|fair\s*price|ration|aadhar|aadhaar|district|జిల్లా)|$)",
        raw,
        re.IGNORECASE,
    )
    if m_mv:
        extracted["mandal_village"] = m_mv.group(1).strip()

    return {"ok": True, "extracted": extracted, "count": len(extracted)}
