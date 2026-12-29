import base64
import json
import re
from typing import Any, Dict, List, Optional
import httpx
from backend.config import DATA_DIR, get_gemini_key, get_gemini_model

FOOD_RULES = json.loads((DATA_DIR / "food_rules.json").read_text(encoding="utf-8"))


def compute_bmi(height_cm: Optional[float], weight_kg: Optional[float]) -> Optional[Dict[str, Any]]:
    if not height_cm or not weight_kg or height_cm <= 50 or weight_kg <= 5:
        return None
    h_m = float(height_cm) / 100.0
    bmi = round(float(weight_kg) / (h_m * h_m), 1)
    if bmi < 18.5:
        cat = "Underweight"
    elif bmi < 25.0:
        cat = "Normal"
    elif bmi < 30.0:
        cat = "Overweight"
    else:
        cat = "Obese"
    return {"value": bmi, "category": cat}


async def _extract_label_with_gemini(image_bytes: bytes, mime_type: str) -> Optional[Dict[str, Any]]:
    api_key = get_gemini_key()
    if not api_key:
        return None
    prompt = (
        "Read this packaged food label or product photo carefully and return ONLY valid JSON with keys: "
        "name (string), ingredients (comma-separated string), "
        "nutrition_per_100g ({calories, sugar_g, sodium_mg, saturated_fat_g, trans_fat_g} using numbers or 0). "
        "If the photo shows a recognizable packaged food product front, infer typical ingredients cautiously and mention '(estimated from product)' in name. "
        "Output raw JSON only."
    )
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{get_gemini_model()}:generateContent?key={api_key}"
    )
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
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
            parsed = json.loads(text)
            parsed["source"] = "gemini_vision_ocr"
            return parsed
    except Exception:
        return None


def _parse_qr_payload(qr_data: str) -> Dict[str, Any]:
    """Extract barcode digits, product name, or inline ingredients from QR/barcode text."""
    raw = (qr_data or "").strip()
    if not raw:
        return {}
    # JSON payload inside QR
    if raw.startswith("{") and raw.endswith("}"):
        try:
            obj = json.loads(raw)
            return {
                "name": str(obj.get("name") or obj.get("product") or "").strip(),
                "ingredients": str(obj.get("ingredients") or "").strip(),
                "barcode": str(obj.get("barcode") or obj.get("ean") or "").strip(),
                "nutrition_per_100g": obj.get("nutrition_per_100g") or {},
            }
        except Exception:
            pass
    # Pure EAN/UPC/GTIN barcode digits
    if re.fullmatch(r"\d{8,14}", raw):
        return {"barcode": raw}
    # URL containing a barcode
    m_ean = re.search(r"\b(\d{8,14})\b", raw)
    if m_ean and raw.startswith("http"):
        return {"barcode": m_ean.group(1), "url": raw}
    # Plain text product name / ingredients
    return {"name": raw[:100], "ingredients": raw if "," in raw else ""}


async def _lookup_openfoodfacts(barcode: str) -> Optional[Dict[str, Any]]:
    """Lookup real packaged food product details via public OpenFoodFacts API."""
    clean = re.sub(r"\D", "", barcode or "")
    if len(clean) < 8:
        return None
    url = f"https://world.openfoodfacts.org/api/v0/product/{clean}.json"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, headers={"User-Agent": "PrajaConnect/1.0"})
            if resp.status_code != 200:
                return None
            data = resp.json()
            if data.get("status") != 1:
                return None
            p = data.get("product") or {}
            name = (p.get("product_name") or p.get("generic_name") or "").strip()
            ing = (p.get("ingredients_text_en") or p.get("ingredients_text") or "").strip()
            if not name and not ing:
                return None
            nut = p.get("nutriments") or {}
            return {
                "name": f"{name or 'Packaged Product'} (Barcode {clean})",
                "barcode": clean,
                "brand": p.get("brands", ""),
                "ingredients": ing or ", ".join(p.get("allergens_tags", [])),
                "nutrition_per_100g": {
                    "calories": round(float(nut.get("energy-kcal_100g") or 0), 1),
                    "sugar_g": round(float(nut.get("sugars_100g") or 0), 1),
                    "sodium_mg": round(float(nut.get("sodium_100g") or 0) * 1000, 1),
                    "saturated_fat_g": round(float(nut.get("saturated-fat_100g") or 0), 1),
                    "trans_fat_g": round(float(nut.get("trans-fat_100g") or 0), 1),
                },
                "alternatives": [
                    "Prefer fresh whole foods with short ingredient lists.",
                    "Compare lower-sugar and lower-sodium brands before buying.",
                ],
                "source": "openfoodfacts_live_barcode",
            }
    except Exception:
        return None


def _match_sample_product(product_name: str) -> Optional[Dict[str, Any]]:
    low = (product_name or "").lower().strip()
    if not low:
        return None
    for prod in FOOD_RULES["sample_products"]:
        p_low = prod["name"].lower()
        if p_low == low or any(tok in p_low for tok in low.split() if len(tok) >= 4):
            return {**prod, "source": "sample_product_library"}
    return None


def _normalize_list(raw: Any) -> List[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(x).strip().lower() for x in raw if str(x).strip()]
    return [x.strip().lower() for x in re.split(r"[,;/|\n]+", str(raw)) if x.strip()]


async def analyze_food(
    profile: Dict[str, Any],
    product_name: str = "",
    ingredients_text: str = "",
    image_bytes: Optional[bytes] = None,
    mime_type: str = "image/jpeg",
    qr_data: str = "",
    barcode: str = "",
) -> Dict[str, Any]:
    trace: List[Dict[str, str]] = []
    prod_data: Optional[Dict[str, Any]] = None

    # 1. Check QR / Barcode first if provided
    parsed_qr = _parse_qr_payload(qr_data)
    code_to_lookup = (barcode or parsed_qr.get("barcode") or "").strip()
    if qr_data:
        trace.append({"step": "QR / Barcode Decoded", "detail": qr_data[:120], "status": "done"})
    if parsed_qr.get("ingredients") and not ingredients_text.strip():
        ingredients_text = parsed_qr["ingredients"]
    if parsed_qr.get("name") and not product_name.strip():
        product_name = parsed_qr["name"]

    if code_to_lookup:
        off_prod = await _lookup_openfoodfacts(code_to_lookup)
        if off_prod:
            prod_data = off_prod
            trace.append({
                "step": "OpenFoodFacts Barcode Lookup",
                "detail": f"Fetched real product data for {off_prod['name']}",
                "status": "done",
            })
        else:
            trace.append({
                "step": "Barcode Lookup Fallback",
                "detail": f"Barcode {code_to_lookup} not found online/offline; checking image/text/library.",
                "status": "warn",
            })

    # 2. Gemini Vision OCR for captured photo
    if not prod_data and image_bytes and get_gemini_key():
        prod_data = await _extract_label_with_gemini(image_bytes, mime_type)
        if prod_data:
            trace.append({"step": "Label Vision OCR", "detail": f"Read label via Gemini Vision: {prod_data.get('name', 'Product')}", "status": "done"})

    # 3. Direct ingredients text
    if not prod_data and ingredients_text.strip():
        matched = _match_sample_product(product_name)
        prod_data = {
            "name": product_name or (matched["name"] if matched else "Scanned Food Product"),
            "ingredients": ingredients_text.strip(),
            "nutrition_per_100g": (matched or {}).get("nutrition_per_100g", {}) or parsed_qr.get("nutrition_per_100g", {}),
            "alternatives": (matched or {}).get("alternatives", ["Prefer fresh whole foods with short ingredient lists."]),
            "source": "qr_or_user_ingredients",
        }
        trace.append({"step": "Ingredients Loaded", "detail": f"Parsed provided ingredients for {prod_data['name']}.", "status": "done"})

    # 4. Local sample library
    if not prod_data:
        matched = _match_sample_product(product_name)
        if matched:
            prod_data = matched
            trace.append({"step": "Product Matched", "detail": f"Loaded ingredient data for '{matched['name']}'.", "status": "done"})
        else:
            prod_data = {**FOOD_RULES["sample_products"][0], "source": "sample_demo_product"}
            trace.append({
                "step": "Demo Product Fallback",
                "detail": "Add GEMINI_API_KEY for live custom photo OCR, scan an EAN barcode, or enter ingredients; evaluated sample product.",
                "status": "warn",
            })

    name = prod_data.get("name", "Food Product")
    ing_str = str(prod_data.get("ingredients", ""))
    ing_low = ing_str.lower()
    nutrition = prod_data.get("nutrition_per_100g") or {}

    user_allergies = _normalize_list(profile.get("allergies"))
    user_diseases = _normalize_list(profile.get("diseases"))
    age = profile.get("age")
    bmi_info = compute_bmi(profile.get("height_cm"), profile.get("weight_kg"))

    score = 100
    allergen_harms: List[Dict[str, Any]] = []
    disease_harms: List[Dict[str, Any]] = []
    junk_harms: List[Dict[str, Any]] = []
    general_allergens_present: List[str] = []

    # 1. Allergen cross-check
    for a_key, a_info in FOOD_RULES["allergens"].items():
        hit_kw = [kw for kw in a_info["keywords"] if kw in ing_low]
        if not hit_kw:
            continue
        general_allergens_present.append(a_info["label"])
        user_has = any(
            (a_key in ua) or any(kw in ua for kw in a_info["keywords"]) or (ua in a_info["label"].lower())
            for ua in user_allergies
        )
        if user_has:
            score -= 50
            allergen_harms.append({
                "allergen": a_info["label"],
                "allergen_te": a_info["label_te"],
                "matched_ingredients": hit_kw,
                "severity": "critical",
                "harm": a_info["harm"],
            })

    # 2. Junk ingredients check
    for junk in FOOD_RULES["junk_ingredients"]:
        hit_kw = [kw for kw in junk["keywords"] if kw in ing_low]
        if hit_kw:
            score -= int(junk["penalty"])
            junk_harms.append({
                "ingredient": junk["label"],
                "matched_keywords": hit_kw,
                "severity": junk["severity"],
                "harm": junk["harm"],
            })

    # 3. Disease / health-condition conflicts
    for d_key, d_info in FOOD_RULES["diseases"].items():
        user_has_d = any(
            d_key in ud
            or ("bp" in ud and d_key == "hypertension")
            or ("blood pressure" in ud and d_key == "hypertension")
            or ("sugar" in ud and d_key == "diabetes")
            or ("cholesterol" in ud and d_key == "heart")
            or ("weight" in ud and d_key == "obesity")
            or ("ulcer" in ud and d_key == "acidity")
            or ("gastr" in ud and d_key == "acidity")
            or ("gluten" in ud and d_key == "celiac")
            for ud in user_diseases
        )
        if not user_has_d:
            continue
        hit_risk = [kw for kw in d_info["risk_ingredients"] if kw in ing_low]
        nut_notes: List[str] = []
        if d_info.get("max_sugar_g") and float(nutrition.get("sugar_g") or 0) > d_info["max_sugar_g"]:
            nut_notes.append(f"Sugar {nutrition['sugar_g']}g/100g exceeds {d_info['max_sugar_g']}g caution threshold")
        if d_info.get("max_sodium_mg") and float(nutrition.get("sodium_mg") or 0) > d_info["max_sodium_mg"]:
            nut_notes.append(f"Sodium {nutrition['sodium_mg']}mg/100g exceeds {d_info['max_sodium_mg']}mg caution threshold")
        if d_info.get("max_sat_fat_g") and float(nutrition.get("saturated_fat_g") or 0) > d_info["max_sat_fat_g"]:
            nut_notes.append(f"Saturated fat {nutrition['saturated_fat_g']}g/100g is elevated")
        if d_info.get("max_calories") and float(nutrition.get("calories") or 0) > d_info["max_calories"]:
            nut_notes.append(f"High energy density ({nutrition['calories']} kcal/100g)")

        if hit_risk or nut_notes:
            score -= 22
            disease_harms.append({
                "condition": d_info["label"],
                "matched_ingredients": hit_risk,
                "nutrition_flags": nut_notes,
                "severity": "high",
                "harm": d_info["warning"],
            })

    # Age & BMI awareness note
    profile_notes: List[str] = []
    if bmi_info:
        profile_notes.append(f"BMI {bmi_info['value']} ({bmi_info['category']})")
        if bmi_info["value"] >= 25 and (float(nutrition.get("sugar_g") or 0) > 10 or float(nutrition.get("calories") or 0) > 400):
            score -= 6
            profile_notes.append("Product is calorie/sugar dense relative to your weight goal.")
    try:
        age_int = int(age) if age not in (None, "") else None
    except ValueError:
        age_int = None
    if age_int is not None:
        if age_int < 14 and any(j["ingredient"] in ("Artificial Food Dyes", "Added Caffeine") for j in junk_harms):
            score -= 8
            profile_notes.append("Not recommended for children due to synthetic dyes or caffeine.")
        elif age_int >= 60 and any("High Sodium" in j["ingredient"] for j in junk_harms):
            profile_notes.append("Seniors should limit high-sodium packaged foods.")

    score = max(0, min(100, score))
    if allergen_harms or score < 40:
        verdict = "AVOID"
    elif score < 72 or disease_harms:
        verdict = "CAUTION"
    else:
        verdict = "SAFE"

    user_name = (profile.get("name") or "").strip() or "you"
    advice_points: List[str] = []
    if allergen_harms:
        advice_points.append("DO NOT CONSUME — matched allergen in your saved health profile.")
    if disease_harms:
        advice_points.append(
            f"Limit or avoid due to your condition(s): {', '.join(h['condition'] for h in disease_harms)}."
        )
    if junk_harms:
        advice_points.append(
            f"Contains {len(junk_harms)} risky additive/junk flag(s): {', '.join(j['ingredient'] for j in junk_harms[:3])}."
        )
    if not advice_points:
        advice_points.append("No major allergen or disease conflicts found against your saved profile.")

    if allergen_harms:
        a_names = ", ".join(h["allergen"] for h in allergen_harms)
        reply_en = f"CRITICAL ALERT for {user_name}! Avoid {name}. It contains {a_names}, which matches your saved allergy profile. Final verdict: AVOID."
        reply_te = f"{user_name} గారికి ముఖ్యమైన హెచ్చరిక! {name} తినకండి. ఇందులో మీ అలర్జీకి సంబంధించిన {a_names} ఉన్నాయి. తుది నిర్ణయం: తీసుకోకండి (AVOID)."
        reply_teng = f"{user_name} gariki important alert! {name} tinakandi. Indulo mee allergy ki sambandhinchina {a_names} unnayi. Final verdict: AVOID."
    elif verdict == "AVOID":
        reply_en = f"Final verdict: AVOID {name}. Safety score is {score}/100 with {len(junk_harms)} junk ingredient flag(s) and {len(disease_harms)} health profile risk(s)."
        reply_te = f"తుది నిర్ణయం: {name} ను తీసుకోకపోవడం మంచిది. సేఫ్టీ స్కోర్ {score}/100. ఇందులో {len(junk_harms)} జంక్ పదార్థాలు మరియు {len(disease_harms)} ఆరోగ్య హెచ్చరికలు ఉన్నాయి."
        reply_teng = f"Final verdict: {name} avoid cheyandi. Safety score {score}/100. Indulo {len(junk_harms)} junk flags mariyu {len(disease_harms)} health risks unnayi."
    elif verdict == "CAUTION":
        reply_en = f"Final verdict: Use CAUTION with {name}. Safety score is {score}/100. Review sugar, sodium, or additive risks linked to your profile before eating."
        reply_te = f"తుది నిర్ణయం: {name} విషయంలో జాగ్రత్తగా ఉండండి. సేఫ్టీ స్కోర్ {score}/100. మీ ఆరోగ్య ప్రొఫైల్‌కు సంబంధించిన చక్కెర, ఉప్పు హెచ్చరికలను పరిశీలించండి."
        reply_teng = f"Final verdict: {name} vishayamlo caution ga undandi. Safety score {score}/100. Mee profile ki sambandhinchina sugar, sodium warnings check cheyandi."
    else:
        reply_en = f"Final verdict: {name} looks relatively SAFE for your profile with a safety score of {score}/100 and no matching allergen conflicts."
        reply_te = f"తుది నిర్ణయం: {name} మీ ఆరోగ్య ప్రొఫైల్‌కు సురక్షితంగా కనిపిస్తోంది. సేఫ్టీ స్కోర్ {score}/100. ఎలాంటి అలర్జీ సమస్యలు గుర్తించబడలేదు."
        reply_teng = f"Final verdict: {name} mee health profile ki relatively SAFE ga undi. Safety score {score}/100. Allergy conflicts levu."

    trace.append({
        "step": "Profile & Label Cross-Check",
        "detail": f"Checked {len(user_allergies)} allergies, {len(user_diseases)} condition(s), and {len(FOOD_RULES['junk_ingredients'])} additive rules.",
        "status": "done",
    })
    trace.append({
        "step": "Final Safety Verdict Ready",
        "detail": f"{verdict} ({score}/100) — Allergens: {len(allergen_harms)}, Health risks: {len(disease_harms)}, Junk: {len(junk_harms)}.",
        "status": "done",
    })

    return {
        "product_name": name,
        "barcode": prod_data.get("barcode", code_to_lookup),
        "ingredients": ing_str,
        "nutrition_per_100g": nutrition,
        "source": prod_data.get("source", "local_rules"),
        "safety_score": score,
        "verdict": verdict,
        "advice_points": advice_points,
        "bmi": bmi_info,
        "profile_summary": {
            "name": profile.get("name", ""),
            "age": profile.get("age", ""),
            "gender": profile.get("gender", ""),
            "blood_group": profile.get("blood_group", ""),
            "allergies": user_allergies,
            "diseases": user_diseases,
        },
        "profile_notes": profile_notes,
        "allergen_harms": allergen_harms,
        "disease_harms": disease_harms,
        "junk_harms": junk_harms,
        "general_allergens_present": general_allergens_present,
        "safer_alternatives": prod_data.get("alternatives", ["Prefer fresh whole foods with minimal processing."]),
        "disclaimer": FOOD_RULES["disclaimer"],
        "reply_en": reply_en,
        "reply_te": reply_te,
        "reply_tenglish": reply_teng,
        "trace": trace,
    }
