import json
from typing import Any, Dict, List, Optional
from backend.config import DATA_DIR

MARKET_DATA = json.loads((DATA_DIR / "market_prices.json").read_text(encoding="utf-8"))


def get_catalog() -> Dict[str, Any]:
    return MARKET_DATA


def _find_item(query: str) -> Optional[Dict[str, Any]]:
    q = (query or "").strip().lower()
    if not q:
        return None
    # Exact alias match first
    for item in MARKET_DATA["items"]:
        if q == item["name"].lower() or q in [a.lower() for a in item["aliases"]]:
            return item
    # Substring match
    for item in MARKET_DATA["items"]:
        if any(a.lower() in q or q in a.lower() for a in item["aliases"]):
            return item
    return None


def check_market_price(
    product_query: str,
    quoted_price: Optional[float] = None,
    district: str = "Small Town (AP Avg)",
) -> Dict[str, Any]:
    trace: List[Dict[str, str]] = [
        {"step": "Product Lookup", "detail": f"Searching market benchmark for '{product_query}' in {district}.", "status": "done"}
    ]
    item = _find_item(product_query)
    if not item:
        suggestions = [i["name"] for i in MARKET_DATA["items"][:8]]
        return {
            "found": False,
            "query": product_query,
            "suggestions": suggestions,
            "reply_en": f"I could not find '{product_query}' in the current market benchmark list. Try Tomato, Onion, Rice, Toor Dal, Milk, Oil, Eggs, or LPG Cylinder.",
            "reply_te": f"ప్రస్తుత మార్కెట్ లిస్ట్‌లో '{product_query}' దొరకలేదు. టమాట, ఉల్లిపాయ, బియ్యం, కందిపప్పు, పాలు, నూనె, గుడ్లు లేదా గ్యాస్ సిలిండర్ ప్రయత్నించండి.",
            "reply_tenglish": f"Market list lo '{product_query}' dorakaledu. Tomato, Onion, Rice, Toor Dal, Milk, Oil, Eggs leda LPG try cheyandi.",
            "trace": trace,
        }

    mult = float(MARKET_DATA["districts"].get(district, 1.0))
    bench = round(item["benchmark"] * mult, 1)
    p_min = round(item["min"] * mult, 1)
    p_max = round(item["max"] * mult, 1)

    result: Dict[str, Any] = {
        "found": True,
        "item": item["name"],
        "item_te": item["name_te"],
        "category": item["category"],
        "unit": item["unit"],
        "district": district,
        "benchmark_price": bench,
        "fair_min": p_min,
        "fair_max": p_max,
        "dataset_note": MARKET_DATA["dataset_note"],
        "last_updated": MARKET_DATA["last_updated"],
    }

    if quoted_price is None or float(quoted_price) <= 0:
        result["status"] = "INFO_ONLY"
        result["quoted_price"] = None
        result["variance_pct"] = 0.0
        result["excess_rs"] = 0.0
        result["reply_en"] = (
            f"In {district}, {item['name']} typically sells around ₹{bench:.0f} per {item['unit']} "
            f"(fair range ₹{p_min:.0f}–₹{p_max:.0f})."
        )
        result["reply_te"] = (
            f"{district} లో {item['name_te']} సాధారణ ధర {item['unit']} కు సుమారు ₹{bench:.0f} "
            f"(సరైన పరిధి ₹{p_min:.0f}–₹{p_max:.0f})."
        )
        result["reply_tenglish"] = (
            f"{district} lo {item['name']} normal rate {item['unit']} ki sumaru ₹{bench:.0f} "
            f"(fair range ₹{p_min:.0f}–₹{p_max:.0f})."
        )
    else:
        qp = float(quoted_price)
        variance_pct = round(((qp - bench) / bench) * 100.0, 1)
        excess_rs = round(max(0.0, qp - p_max), 2)
        if qp <= p_max:
            status = "FAIR_DEAL" if qp <= bench else "NORMAL_RANGE"
            reply_en = (
                f"₹{qp:.0f} per {item['unit']} for {item['name']} is within the normal range "
                f"(₹{p_min:.0f}–₹{p_max:.0f}, avg ₹{bench:.0f})."
            )
            reply_te = (
                f"{item['name_te']} {item['unit']} కు ₹{qp:.0f} సరైన ధర పరిధిలోనే ఉంది "
                f"(₹{p_min:.0f}–₹{p_max:.0f}, సగటు ₹{bench:.0f})."
            )
            reply_teng = f"{item['name']} ₹{qp:.0f} fair range lone undi (₹{p_min:.0f}–₹{p_max:.0f}, avg ₹{bench:.0f})."
        elif variance_pct <= 35:
            status = "HIGH_PRICE"
            reply_en = (
                f"Heads up! ₹{qp:.0f} for {item['name']} is {variance_pct:+.1f}% above the local average "
                f"(₹{bench:.0f}, fair range ₹{p_min:.0f}–₹{p_max:.0f}). You may be overpaying ₹{excess_rs:.0f} per {item['unit']}."
            )
            reply_te = (
                f"జాగ్రత్త! {item['name_te']} ధర ₹{qp:.0f} స్థానిక సగటు (₹{bench:.0f}) కంటే {variance_pct:.0f}% ఎక్కువగా ఉంది. "
                f"సరైన పరిధి ₹{p_min:.0f}–₹{p_max:.0f}. {item['unit']} కు ₹{excess_rs:.0f} అదనంగా చెల్లిస్తున్నారు."
            )
            reply_teng = f"Jagratta! {item['name']} ₹{qp:.0f} average (₹{bench:.0f}) kanna {variance_pct:.0f}% ekkuva undi. ₹{excess_rs:.0f} extra."
        else:
            status = "UNUSUAL_SPIKE"
            reply_en = (
                f"Unusual price spike! ₹{qp:.0f} for {item['name']} is {variance_pct:+.1f}% above the benchmark "
                f"(₹{bench:.0f}). That is ₹{excess_rs:.0f} above fair range — consider reporting overpricing!"
            )
            reply_te = (
                f"అసాధారణ ధర పెరుగుదల! {item['name_te']} ₹{qp:.0f} సాధారణ ధర (₹{bench:.0f}) కంటే {variance_pct:.0f}% ఎక్కువగా ఉంది! "
                f"అధిక ధరకు ఫిర్యాదు చేయడానికి 'Report Overpricing' నొక్కండి."
            )
            reply_teng = f"Unusual price spike! {item['name']} ₹{qp:.0f} normal rate (₹{bench:.0f}) kanna {variance_pct:.0f}% ekkuva! Complaint ivvadaniki Report Overpricing click cheyandi."

        result.update({
            "status": status,
            "quoted_price": qp,
            "variance_pct": variance_pct,
            "excess_rs": excess_rs,
            "reply_en": reply_en,
            "reply_te": reply_te,
            "reply_tenglish": reply_teng,
        })

    trace.append({
        "step": "Price Variance Computed",
        "detail": f"Benchmark ₹{bench:.0f} (₹{p_min:.0f}–₹{p_max:.0f}) | Status: {result['status']} ({result.get('variance_pct', 0):+.1f}%)",
        "status": "done",
    })
    result["trace"] = trace
    return result
