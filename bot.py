import datetime
import json
import os
import re
import requests
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFont

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
LINKEDIN_ACCESS_TOKEN = os.environ["LINKEDIN_ACCESS_TOKEN"]

# Distinct visual themes rotated per run so no two consecutive posts share a background
THEMES = [
    {
        "name": "Warm Ivory & Teal",
        "bg": (248, 246, 240),
        "card": (255, 255, 255),
        "card_alt": (236, 246, 244),
        "border": (203, 213, 225),
        "primary": (13, 148, 136),
        "accent": (217, 119, 6),
        "text": (15, 23, 42),
        "muted": (71, 85, 105),
        "footer_bg": (15, 23, 42),
        "footer_text": (248, 250, 252),
    },
    {
        "name": "Deep Emerald & Gold",
        "bg": (10, 31, 26),
        "card": (17, 48, 40),
        "card_alt": (23, 62, 52),
        "border": (45, 106, 90),
        "primary": (52, 211, 153),
        "accent": (251, 191, 36),
        "text": (248, 250, 252),
        "muted": (167, 243, 208),
        "footer_bg": (6, 20, 17),
        "footer_text": (248, 250, 252),
    },
    {
        "name": "Soft Sky & Royal Indigo",
        "bg": (239, 246, 255),
        "card": (255, 255, 255),
        "card_alt": (224, 231, 255),
        "border": (191, 219, 254),
        "primary": (79, 70, 229),
        "accent": (234, 88, 12),
        "text": (17, 24, 39),
        "muted": (75, 85, 99),
        "footer_bg": (30, 27, 75),
        "footer_text": (248, 250, 252),
    },
    {
        "name": "Charcoal & Warm Coral",
        "bg": (28, 25, 23),
        "card": (41, 37, 36),
        "card_alt": (56, 48, 46),
        "border": (87, 83, 78),
        "primary": (251, 113, 133),
        "accent": (56, 189, 248),
        "text": (250, 250, 249),
        "muted": (214, 211, 209),
        "footer_bg": (18, 15, 14),
        "footer_text": (250, 250, 249),
    },
    {
        "name": "Mint Mist & Navy",
        "bg": (236, 253, 245),
        "card": (255, 255, 255),
        "card_alt": (209, 250, 229),
        "border": (167, 243, 208),
        "primary": (2, 132, 199),
        "accent": (16, 185, 129),
        "text": (15, 23, 42),
        "muted": (51, 65, 85),
        "footer_bg": (12, 74, 110),
        "footer_text": (248, 250, 252),
    },
    {
        "name": "Plum Night & Amber",
        "bg": (24, 16, 36),
        "card": (38, 26, 56),
        "card_alt": (52, 36, 76),
        "border": (88, 63, 122),
        "primary": (192, 132, 252),
        "accent": (250, 204, 21),
        "text": (250, 245, 255),
        "muted": (216, 180, 254),
        "footer_bg": (15, 9, 24),
        "footer_text": (250, 245, 255),
    },
]


def get_person_urn() -> str:
    res = requests.get(
        "https://api.linkedin.com/v2/userinfo",
        headers={"Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}"},
        timeout=30,
    )
    res.raise_for_status()
    return f"urn:li:person:{res.json()['sub']}"


def load_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "arialbd.ttf" if bold else "arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _text_width(draw: ImageDraw.Draw, text: str, font) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def _wrap_to_width(draw: ImageDraw.Draw, text: str, font, max_width: int) -> list[str]:
    words = (text or "").split()
    if not words:
        return []
    lines = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if _text_width(draw, candidate, font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def pick_theme() -> dict:
    # Rotate deterministically by day + hour/minute seed so consecutive runs vary
    seed = int(datetime.datetime.utcnow().timestamp()) // 30
    return THEMES[seed % len(THEMES)]


def generate_billing_content() -> dict:
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = """
You are a friendly Medical and Dental Billing teacher who explains concepts in simple,
easy-to-understand everyday language for beginners and busy billing staff.

Pick ONE simple, everyday billing topic (avoid heavy jargon or complex coding rules). Good examples:
- Deductible vs. Coinsurance (Simple Example)
- What is an EOB vs. ERA?
- Primary vs. Secondary Insurance Order
- Why Timely Filing Matters
- Claim Scrubbing Before Sending
- Patient Balance vs. Insurance Write-off
- Dental Tooth Numbers (1 to 32) Basics
- Checking Eligibility Before the Visit

Return ONLY valid JSON with these exact keys:
- "topic": simple, easy title (max 6 words)
- "subtitle": one-line plain-English explanation (max 10 words)
- "diagram_steps": array of 4 simple steps from left to right, each with:
    - "label": short step name (max 3 words)
    - "note": simple plain-English note (max 5 words)
- "comparison_left": {"title": "Side A (max 3 words)", "points": ["short point 1", "short point 2", "short point 3"]}
- "comparison_right": {"title": "Side B (max 3 words)", "points": ["short point 1", "short point 2", "short point 3"]}
- "quick_takeaway": one easy tip in plain words (max 12 words)
- "linkedin_post": friendly, easy-to-read LinkedIn post (110-160 words, short paragraphs, 3-4 hashtags at end)
"""
    for model_name in ("gemini-3.5-flash-lite", "gemini-3.8-flash"):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            raw = (response.text or "").strip()
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
            return json.loads(raw)
        except Exception as exc:
            print(f"[Text Model Error] {model_name}: {exc}")
            if model_name == "gemini-3.8-flash":
                raise


def _draw_arrow_right(draw: ImageDraw.Draw, x1: int, x2: int, y: int, color):
    if x2 <= x1 + 10:
        return
    draw.line([(x1, y), (x2 - 8, y)], fill=color, width=4)
    draw.polygon([(x2 - 10, y - 7), (x2 - 10, y + 7), (x2, y)], fill=color)


def _render_easy_diagram_image(data: dict, theme: dict, output_path: str = "billing_diagram.png") -> str:
    width, height = 1600, 900
    img = Image.new("RGB", (width, height), color=theme["bg"])
    draw = ImageDraw.Draw(img)

    primary = theme["primary"]
    accent = theme["accent"]
    card_bg = theme["card"]
    card_alt = theme["card_alt"]
    border = theme["border"]
    text_col = theme["text"]
    muted_col = theme["muted"]

    badge_f = load_font(15, bold=True)
    title_f = load_font(36, bold=True)
    sub_f = load_font(20, bold=False)
    sec_f = load_font(18, bold=True)
    step_title_f = load_font(20, bold=True)
    body_f = load_font(17, bold=False)
    brand_f = load_font(20, bold=True)

    # Top colorful bar
    draw.rectangle([0, 0, width // 2, 10], fill=primary)
    draw.rectangle([width // 2, 0, width, 10], fill=accent)

    # Header
    badge_txt = f"EASY BILLING GUIDE  •  {theme['name'].upper()}"
    badge_w = _text_width(draw, badge_txt, badge_f) + 28
    draw.rounded_rectangle([48, 24, 48 + badge_w, 54], radius=8, fill=card_alt, outline=primary, width=2)
    draw.text((62, 30), badge_txt, fill=primary, font=badge_f)

    topic = (data.get("topic") or "Simple Billing Concept").strip()
    subtitle = (data.get("subtitle") or "Easy visual breakdown for everyday billing").strip()

    topic_lines = _wrap_to_width(draw, topic, title_f, width - 96)
    draw.text((48, 66), topic_lines[0] if topic_lines else topic, fill=text_col, font=title_f)

    sub_lines = _wrap_to_width(draw, subtitle, sub_f, width - 96)
    draw.text((48, 112), sub_lines[0] if sub_lines else subtitle, fill=muted_col, font=sub_f)

    # DIAGRAM SECTION 1: 4-Step Visual Flow Diagram (y: 152..435)
    draw.rounded_rectangle([48, 152, width - 48, 435], radius=16, fill=card_bg, outline=border, width=2)
    draw.text((72, 168), "HOW IT WORKS — VISUAL FLOW DIAGRAM", fill=primary, font=sec_f)

    steps = data.get("diagram_steps", [])[:4]
    while len(steps) < 4:
        steps.append({"label": f"Step {len(steps) + 1}", "note": "Simple billing action"})

    pad_x = 72
    gap_x = 46
    box_w = ((width - 96) - pad_x * 2 - gap_x * 3) // 4
    box_y1 = 212
    box_y2 = 402
    mid_y = (box_y1 + box_y2) // 2

    for i, st in enumerate(steps):
        bx1 = pad_x + i * (box_w + gap_x)
        bx2 = bx1 + box_w
        box_accent = accent if i == len(steps) - 1 else primary

        draw.rounded_rectangle([bx1, box_y1, bx2, box_y2], radius=14, fill=card_alt, outline=box_accent, width=2)
        draw.rounded_rectangle([bx1 + 16, box_y1 + 14, bx1 + 54, box_y1 + 42], radius=6, fill=box_accent)
        num_txt = str(i + 1)
        nw = _text_width(draw, num_txt, step_title_f)
        draw.text((bx1 + 16 + (38 - nw) // 2, box_y1 + 17), num_txt, fill=(255, 255, 255), font=step_title_f)

        lbl = str(st.get("label", ""))
        note = str(st.get("note", ""))

        lbl_lines = _wrap_to_width(draw, lbl, step_title_f, box_w - 32)
        ly = box_y1 + 56
        for line in lbl_lines[:2]:
            draw.text((bx1 + 16, ly), line, fill=text_col, font=step_title_f)
            ly += 25

        note_lines = _wrap_to_width(draw, note, body_f, box_w - 32)
        ny = box_y1 + 116
        for line in note_lines[:2]:
            draw.text((bx1 + 16, ny), line, fill=muted_col, font=body_f)
            ny += 22

        if i < len(steps) - 1:
            _draw_arrow_right(draw, bx2 + 5, bx2 + gap_x - 5, mid_y, box_accent)

    # DIAGRAM SECTION 2: Two-Column Side-by-Side Comparison Diagram (y: 456..732)
    comp_y1 = 456
    comp_y2 = 732
    col_gap = 28
    col_w = ((width - 96) - col_gap) // 2
    left_x1 = 48
    left_x2 = left_x1 + col_w
    right_x1 = left_x2 + col_gap
    right_x2 = width - 48

    left_data = data.get("comparison_left") or {"title": "Key Points A", "points": ["Clear rule 1", "Clear rule 2", "Clear rule 3"]}
    right_data = data.get("comparison_right") or {"title": "Key Points B", "points": ["Clear rule 1", "Clear rule 2", "Clear rule 3"]}

    for cx1, cx2, c_data, c_accent in (
        (left_x1, left_x2, left_data, primary),
        (right_x1, right_x2, right_data, accent),
    ):
        draw.rounded_rectangle([cx1, comp_y1, cx2, comp_y2], radius=16, fill=card_bg, outline=border, width=2)
        c_title = str(c_data.get("title", "Comparison"))
        draw.text((cx1 + 24, comp_y1 + 20), c_title, fill=c_accent, font=sec_f)
        draw.line([(cx1 + 24, comp_y1 + 50), (cx2 - 24, comp_y1 + 50)], fill=border, width=2)

        pts = (c_data.get("points") or [])[:3]
        py = comp_y1 + 68
        for pt in pts:
            wrapped = _wrap_to_width(draw, f"• {pt}", body_f, (cx2 - cx1) - 48)
            for line in wrapped[:2]:
                draw.text((cx1 + 24, py), line, fill=text_col, font=body_f)
                py += 26
            py += 10

    # QUICK TAKEAWAY BANNER (y: 752..814)
    draw.rounded_rectangle([48, 752, width - 48, 814], radius=14, fill=card_alt, outline=accent, width=2)
    tip_txt = (data.get("quick_takeaway") or "Keep every step simple and verify before submitting.").strip()
    tip_lines = _wrap_to_width(draw, f"QUICK TAKEAWAY: {tip_txt}", body_f, width - 136)
    draw.text((68, 774), tip_lines[0] if tip_lines else tip_txt, fill=text_col, font=body_f)

    # FOOTER BAR (y: 830..882)
    fy1, fy2 = 830, 882
    draw.rounded_rectangle([48, fy1, width - 48, fy2], radius=12, fill=theme["footer_bg"])
    name_txt = "MUHAMMAD ASIF"
    role_txt = "Medical & Dental Billing Made Simple"
    tag_txt = "Learn  •  Apply  •  Grow"

    name_w = _text_width(draw, name_txt, brand_f)
    tag_w = _text_width(draw, tag_txt, body_f)

    draw.text((72, fy1 + 14), name_txt, fill=accent, font=brand_f)
    draw.text((72 + name_w + 24, fy1 + 16), role_txt, fill=theme["footer_text"], font=body_f)
    draw.text((width - 72 - tag_w, fy1 + 16), tag_txt, fill=primary, font=body_f)

    img.save(output_path, format="PNG")
    return output_path


def create_beautiful_image(data: dict, output_path: str = "billing_diagram.png") -> str:
    theme = pick_theme()
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = f"""
Create a clean, easy-to-read educational diagram infographic on a {theme['name']} background
({theme['bg']}) with {theme['primary']} and {theme['accent']} accents.
Topic: {data.get('topic', 'Simple Billing Concept')} — {data.get('subtitle', '')}.
Show a clear 4-step arrow diagram and a clean side-by-side comparison box with short,
simple English text and zero clutter. Footer credit: "MUHAMMAD ASIF".
"""
    for img_model in ("gemini-3.1-flash-image", "gemini-3.1-flash-lite-image", "gemini-nano-banana-2.1"):
        try:
            response = client.models.generate_content(
                model=img_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                    image_config=types.ImageConfig(aspect_ratio="16:9"),
                ),
            )
            candidates = getattr(response, "candidates", None) or []
            for cand in candidates:
                content = getattr(cand, "content", None)
                parts = getattr(content, "parts", None) or []
                for part in parts:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        with open(output_path, "wb") as f:
                            f.write(inline.data)
                        print(f"Generated AI image using {img_model} ({theme['name']})")
                        return output_path
        except Exception as exc:
            print(f"[Image Model Error] {img_model}: {exc}")

    print(f"Rendering easy visual diagram with theme: {theme['name']}")
    return _render_easy_diagram_image(data, theme, output_path)


def publish_to_linkedin(image_path: str, post_text: str) -> None:
    person_urn = get_person_urn()
    rest_headers = {
        "Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
        "Linkedin-Version": "202611",
    }

    init_res = requests.post(
        "https://api.linkedin.com/rest/images?action=initializeUpload",
        headers=rest_headers,
        json={"initializeUploadRequest": {"owner": person_urn}},
        timeout=30,
    )
    init_res.raise_for_status()
    init_data = init_res.json()["value"]

    upload_url = init_data["uploadUrl"]
    image_urn = init_data["image"]

    with open(image_path, "rb") as f:
        upload_res = requests.put(
            upload_url,
            headers={
                "Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}",
                "Content-Type": "image/png",
            },
            data=f.read(),
            timeout=60,
        )
    upload_res.raise_for_status()

    post_payload = {
        "author": person_urn,
        "commentary": post_text,
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "content": {
            "media": {
                "title": "Easy Billing Diagram",
                "id": image_urn,
            }
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }

    post_res = requests.post(
        "https://api.linkedin.com/rest/posts",
        headers=rest_headers,
        json=post_payload,
        timeout=30,
    )
    post_res.raise_for_status()
    print("Successfully published easy diagram post to LinkedIn.")


def run():
    content = generate_billing_content()
    image_file = create_beautiful_image(content)
    publish_to_linkedin(image_file, content["linkedin_post"])


if __name__ == "__main__":
    run()
