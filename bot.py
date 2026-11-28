import json
import os
import re
import textwrap
import requests
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageFont

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
LINKEDIN_ACCESS_TOKEN = os.environ["LINKEDIN_ACCESS_TOKEN"]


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


def generate_billing_content() -> dict:
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = """
You are a senior Medical and Dental Revenue Cycle Management (RCM) educator and architect.
Generate one deeply practical, high-value educational LinkedIn post on a specific RCM topic
(such as Coordination of Benefits, Clean Claim Scrubbing, ERA/835 Posting & CARC/RARC Denials,
Eligibility & Benefit Breakdowns, Timely Filing & Appeals, or Patient Responsibility Transparency).

Return ONLY valid JSON with these exact keys:
- "topic": concise topic title (max 6 words)
- "subtitle": sharp subheadline (max 9 words)
- "workflow_steps": array of 5 objects, each with:
    - "step": short stage title (max 3 words)
    - "detail": concise technical action (max 8 words)
- "reference_rows": array of 5 strings formatted as "CODE / TERM — Concise meaning or rule" (max 9 words each)
- "denial_traps": array of 4 concise denial/pitfall bullets (max 8 words each)
- "pro_tip": one crisp takeaway sentence (max 14 words)
- "linkedin_post": engaging LinkedIn post text (130-200 words, scannable spacing, 3-5 hashtags at the end)
- "visual_prompt": detailed prompt describing a crisp, information-rich RCM reference infographic
  and workflow diagram with dark navy, teal, and gold accents for "Muhammad Asif | RCM Specialist".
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


def _draw_arrow_down(draw: ImageDraw.Draw, x: int, y1: int, y2: int, color):
    draw.line([(x, y1), (x, y2)], fill=color, width=3)
    draw.polygon([(x - 6, y2 - 8), (x + 6, y2 - 8), (x, y2 + 2)], fill=color)


def _render_detailed_rcm_infographic(data: dict, output_path: str) -> str:
    width, height = 1600, 900
    bg_color = (9, 15, 28)          # Deep midnight navy
    panel_bg = (17, 27, 46)        # Elevated slate card
    panel_alt = (22, 35, 58)       # Highlighted sub-card
    border_teal = (20, 184, 166)   # Teal accent
    border_gold = (245, 158, 11)   # Gold/amber accent
    border_coral = (244, 63, 94)   # Alert/denial accent
    text_white = (248, 250, 252)
    text_muted = (148, 163, 184)
    text_soft = (203, 213, 225)

    img = Image.new("RGB", (width, height), color=bg_color)
    draw = ImageDraw.Draw(img)

    # Top accent strip
    draw.rectangle([0, 0, width, 10], fill=border_teal)
    draw.rectangle([width // 2, 0, width, 10], fill=border_gold)

    # Header block
    kicker_f = load_font(16, bold=True)
    title_f = load_font(34, bold=True)
    sub_f = load_font(20, bold=False)
    sec_h_f = load_font(19, bold=True)
    step_t_f = load_font(18, bold=True)
    body_f = load_font(16, bold=False)
    small_f = load_font(15, bold=False)
    brand_f = load_font(22, bold=True)

    topic = data.get("topic", "Revenue Cycle Management")
    subtitle = data.get("subtitle", "End-to-End Medical & Dental Billing Architecture")

    draw.rounded_rectangle([40, 26, 290, 56], radius=8, fill=panel_alt, outline=border_teal, width=2)
    draw.text((54, 32), "RCM ARCHITECTURE GUIDE", fill=border_teal, font=kicker_f)

    draw.text((40, 66), topic[:52], fill=text_white, font=title_f)
    draw.text((40, 110), subtitle[:85], fill=text_muted, font=sub_f)

    # Divider line under header
    draw.line([(40, 148), (width - 40, 148)], fill=(30, 41, 59), width=2)

    # LEFT COLUMN (x: 40..780): 5-Step Sequential Workflow Diagram
    left_x1, left_y1, left_x2, left_y2 = 40, 168, 780, 812
    draw.rounded_rectangle([left_x1, left_y1, left_x2, left_y2], radius=16, fill=panel_bg, outline=(36, 54, 84), width=2)
    draw.text((64, 186), "01 / CORE OPERATIONAL WORKFLOW", fill=border_teal, font=sec_h_f)

    steps = data.get("workflow_steps", [])[:5]
    while len(steps) < 5:
        steps.append({"step": f"Stage {len(steps) + 1}", "detail": "Verify accuracy, code rules, and payer compliance."})

    node_h = 84
    node_gap = 22
    cur_y = 224
    for idx, st in enumerate(steps):
        ny2 = cur_y + node_h
        accent = border_gold if idx == len(steps) - 1 else border_teal
        draw.rounded_rectangle([64, cur_y, 756, ny2], radius=12, fill=panel_alt, outline=accent, width=2)

        # Step badge
        draw.rounded_rectangle([80, cur_y + 16, 132, ny2 - 16], radius=8, fill=accent)
        draw.text((92, cur_y + 28), f"0{idx + 1}", fill=bg_color, font=step_t_f)

        st_title = str(st.get("step", ""))[:32]
        st_detail = str(st.get("detail", ""))[:62]
        draw.text((150, cur_y + 15), st_title, fill=text_white, font=step_t_f)
        draw.text((150, cur_y + 44), st_detail, fill=text_soft, font=body_f)

        if idx < len(steps) - 1:
            _draw_arrow_down(draw, 410, ny2 + 2, ny2 + node_gap - 2, border_teal)
        cur_y = ny2 + node_gap

    # RIGHT TOP PANEL (x: 804..1560, y: 168..515): Key Codes, Rules & Payer Matrix
    rx1, ry1, rx2, ry2 = 804, 168, 1560, 515
    draw.rounded_rectangle([rx1, ry1, rx2, ry2], radius=16, fill=panel_bg, outline=(36, 54, 84), width=2)
    draw.text((828, 186), "02 / QUICK REFERENCE & PAYER LOGIC", fill=border_gold, font=sec_h_f)

    rows = data.get("reference_rows", [])[:5]
    while len(rows) < 5:
        rows.append("COB / 835 — Validate primary payment before secondary submission")

    row_y = 226
    for r_idx, row in enumerate(rows):
        row_h = 48
        draw.rounded_rectangle([828, row_y, 1536, row_y + row_h], radius=8, fill=panel_alt)
        draw.rectangle([828, row_y, 836, row_y + row_h], fill=border_gold if r_idx % 2 == 0 else border_teal)
        wrapped = textwrap.wrap(str(row), width=78)
        draw.text((852, row_y + 14), wrapped[0] if wrapped else "", fill=text_white, font=body_f)
        row_y += 56

    # RIGHT BOTTOM PANEL (x: 804..1560, y: 535..812): Denial Traps + Pro Tip
    by1, by2 = 535, 812
    draw.rounded_rectangle([rx1, by1, rx2, by2], radius=16, fill=panel_bg, outline=(36, 54, 84), width=2)
    draw.text((828, 553), "03 / HIGH-RISK DENIAL TRAPS", fill=border_coral, font=sec_h_f)

    traps = data.get("denial_traps", [])[:4]
    while len(traps) < 4:
        traps.append("Missing eligibility proof or outdated payer rules")

    ty = 588
    for trap in traps:
        t_lines = textwrap.wrap(f"• {trap}", width=76)
        draw.text((832, ty), t_lines[0] if t_lines else "", fill=text_soft, font=small_f)
        ty += 25

    # Pro tip callout strip
    draw.rounded_rectangle([828, 696, 1536, 792], radius=10, fill=(19, 50, 56), outline=border_teal, width=2)
    draw.text((846, 706), "PRO TIP", fill=border_teal, font=kicker_f)
    tip_lines = textwrap.wrap(data.get("pro_tip", "Audit front-end data before claims leave the queue."), width=74)
    tip_y = 730
    for line in tip_lines[:2]:
        draw.text((846, tip_y), line, fill=text_white, font=small_f)
        tip_y += 24

    # FOOTER BAR (y: 830..882)
    draw.rounded_rectangle([40, 830, 1560, 882], radius=12, fill=panel_alt, outline=(36, 54, 84), width=2)
    draw.text((64, 843), "MUHAMMAD ASIF", fill=border_gold, font=brand_f)
    draw.text((255, 846), "Medical & Dental RCM / Billing Educator", fill=text_white, font=body_f)
    draw.text((1120, 846), "Clean Claims  •  Faster Cashflow  •  Zero Guesswork", fill=border_teal, font=body_f)

    img.save(output_path, format="PNG")
    return output_path


def create_beautiful_image(data: dict, output_path: str = "billing_diagram.png") -> str:
    client = genai.Client(api_key=GEMINI_API_KEY)
    visual_prompt = data.get("visual_prompt") or (
        f"Detailed educational RCM infographic and workflow diagram for {data.get('topic', 'RCM Billing')}."
    )
    prompt = f"""
Create a sharp, high-resolution, professional LinkedIn infographic diagram for Medical & Dental RCM.
Topic: {data.get('topic', 'RCM Billing Theory')} — {data.get('subtitle', '')}

Visual layout:
- Dark navy background (#090F1C) with structured cards, directional arrows, and clean teal (#14B8A6) and gold (#F59E0B) accents.
- Multi-section layout showing step-by-step workflow, key codes/terms, and denial prevention rules with crisp, legible text.
- Footer credit: "MUHAMMAD ASIF | Medical & Dental RCM / Billing Educator".

Details: {visual_prompt}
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
                        print(f"Generated AI infographic using {img_model}")
                        return output_path
        except Exception as exc:
            print(f"[Image Model Error] {img_model}: {exc}")

    print("Rendering structured multi-panel RCM architectural infographic.")
    return _render_detailed_rcm_infographic(data, output_path)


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
                "title": "RCM Architecture & Billing Diagram",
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
    print("Successfully published detailed visual RCM post to LinkedIn.")


def run():
    content = generate_billing_content()
    image_file = create_beautiful_image(content)
    publish_to_linkedin(image_file, content["linkedin_post"])


if __name__ == "__main__":
    run()
