"""Generate crisp sample bill and food label PNGs for instant hackathon demo."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "sample_assets"
OUT.mkdir(parents=True, exist_ok=True)


def _font(size: int, bold: bool = False):
    candidates = [
        "C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_receipt(filename: str, shop: str, inv: str, rows, subtotal: str, tax: str, total: str, warn_lines=None):
    w, h = 680, 900
    img = Image.new("RGB", (w, h), "#FFFDF7")
    d = ImageDraw.Draw(img)
    d.rectangle([18, 18, w - 18, h - 18], outline="#CBD5E1", width=3)

    f_title = _font(28, bold=True)
    f_head = _font(20, bold=True)
    f_body = _font(19, bold=False)
    f_small = _font(16, bold=False)

    y = 48
    d.text((w // 2, y), shop, fill="#0F172A", font=f_title, anchor="mm")
    y += 38
    d.text((w // 2, y), f"Bill No: {inv}   |   Date: 29-12-2026", fill="#475569", font=f_small, anchor="mm")
    y += 28
    d.line([(40, y), (w - 40, y)], fill="#334155", width=2)
    y += 26

    d.text((48, y), "ITEM", fill="#0F172A", font=f_head)
    d.text((400, y), "QTY", fill="#0F172A", font=f_head)
    d.text((485, y), "RATE", fill="#0F172A", font=f_head)
    d.text((575, y), "AMT", fill="#0F172A", font=f_head)
    y += 34
    d.line([(40, y), (w - 40, y)], fill="#94A3B8", width=1)
    y += 22

    warn_lines = set(warn_lines or [])
    for idx, (name, qty, rate, amt) in enumerate(rows):
        color = "#B91C1C" if idx in warn_lines else "#1E293B"
        if idx in warn_lines:
            d.rectangle([38, y - 6, w - 38, y + 30], fill="#FEE2E2")
        d.text((48, y), name, fill=color, font=f_body)
        d.text((408, y), qty, fill=color, font=f_body)
        d.text((485, y), rate, fill=color, font=f_body)
        d.text((572, y), amt, fill=color, font=f_body)
        y += 48

    y += 10
    d.line([(40, y), (w - 40, y)], fill="#334155", width=2)
    y += 28
    d.text((48, y), "Printed Subtotal:", fill="#334155", font=f_body)
    d.text((558, y), subtotal, fill="#0F172A", font=f_body)
    y += 40
    d.text((48, y), "GST / Tax:", fill="#334155", font=f_body)
    d.text((558, y), tax, fill="#0F172A", font=f_body)
    y += 44
    d.rectangle([38, y - 8, w - 38, y + 40], fill="#E2E8F0")
    d.text((48, y), "PRINTED GRAND TOTAL:", fill="#0F172A", font=f_head)
    d.text((535, y), total, fill="#B91C1C" if warn_lines else "#0D9488", font=f_title)
    y += 80
    d.text((w // 2, y), "Thank you — Sample Demo Bill for GrahakRaksha", fill="#64748B", font=f_small, anchor="mm")
    img.save(OUT / filename)


def draw_food_label():
    w, h = 760, 500
    img = Image.new("RGB", (w, h), "#FFFBEB")
    d = ImageDraw.Draw(img)
    d.rectangle([16, 16, w - 16, h - 16], outline="#F59E0B", width=4)
    d.rectangle([16, 16, w - 16, 94], fill="#0F172A")
    d.text((w // 2, 55), "CHOCO PEANUT ENERGY COOKIES (SAMPLE LABEL)", fill="#FFFFFF", font=_font(24, bold=True), anchor="mm")

    y = 126
    d.text((42, y), "INGREDIENTS:", fill="#92400E", font=_font(21, bold=True))
    y += 36
    lines = [
        "Refined Wheat Flour (Maida), Sugar, Palm Oil, Peanuts (12%),",
        "Milk Solids, Invert Syrup, Soy Lecithin (E322), Partially",
        "Hydrogenated Vegetable Oil, Artificial Vanilla Flavour.",
    ]
    for ln in lines:
        d.text((42, y), ln, fill="#1E293B", font=_font(19))
        y += 32

    y += 22
    d.text((42, y), "NUTRITION INFO (per 100g):", fill="#0F172A", font=_font(20, bold=True))
    y += 34
    d.text((42, y), "Energy: 495 kcal  |  Sugar: 28.0 g  |  Sodium: 240 mg", fill="#1E293B", font=_font(19))
    y += 32
    d.text((42, y), "Sat. Fat: 11.2 g  |  Trans Fat: 0.8 g", fill="#B91C1C", font=_font(19, bold=True))
    y += 56
    d.rectangle([42, y, w - 42, y + 52], fill="#FEE2E2", outline="#DC2626", width=2)
    d.text((w // 2, y + 26), "CONTAINS: PEANUT, WHEAT (GLUTEN), MILK, SOY", fill="#991B1B", font=_font(19, bold=True), anchor="mm")
    img.save(OUT / "sample_food_label.png")


if __name__ == "__main__":
    draw_receipt(
        "sample_overcharged_bill.png",
        "SRI LAKSHMI GENERAL & DINER",
        "INV-2026-4419",
        [
            ("Sona Masoori Rice 5kg", "1", "270", "270"),
            ("Sunflower Oil 1L (MRP 140)", "2", "155", "310"),
            ("Masala Dosa", "2", "80", "160"),
            ("Masala Dosa (duplicate)", "2", "80", "160"),
            ("Water Bottle 1L (MRP 20)", "1", "35", "35"),
            ("Service Charge (10%)", "1", "94", "94"),
            ("Carry Bag / Packing Fee", "1", "25", "25"),
        ],
        "Rs 1054",
        "Rs 47",
        "Rs 1150",
        warn_lines=[1, 3, 4, 5, 6],
    )
    draw_receipt(
        "sample_clean_bill.png",
        "RYTHU MITRA FRESH MART",
        "INV-2026-1082",
        [
            ("Tomato 2kg", "2", "34", "68"),
            ("Onion 2kg", "2", "42", "84"),
            ("Toor Dal 1kg (MRP 155)", "1", "148", "148"),
            ("Iodised Salt 1kg", "1", "26", "26"),
        ],
        "Rs 326",
        "Rs 0",
        "Rs 326",
    )
    draw_food_label()
    print("Generated sample assets in:", OUT)
