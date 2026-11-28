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


def generate_billing_content() -> dict:
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = """
You are a senior Medical and Dental Revenue Cycle Management (RCM) educator.
Generate one practical, high-value educational LinkedIn post about medical or dental billing
(such as Coordination of Benefits, Dental Tooth Charting & CDT Coding, ANSI 835 / ERA Posting,
Claim Scrubbing & 837/5010 Files, CARC/RARC Denial Management, Eligibility Verification,
Timely Filing, or Patient Ledger & EOB Reconciliation).

Return ONLY valid JSON with these exact keys:
- "topic": concise topic title (max 6 words)
- "subtitle": sharp subheadline (max 9 words)
- "domain": either "dental" or "medical_era" or "rcm_flow"
- "workflow_steps": array of 5 objects, each with:
    - "step": short stage title (max 3 words)
    - "detail": concise technical action (max 7 words)
- "reference_rows": array of 5 strings formatted as "CODE / TERM — Short rule" (max 8 words each)
- "denial_traps": array of 4 concise denial/pitfall bullets (max 7 words each)
- "pro_tip": one crisp takeaway sentence (max 12 words)
- "linkedin_post": engaging LinkedIn post text (130-200 words, clear line breaks, 3-5 hashtags at the end)
- "visual_prompt": detailed prompt for a clean, sharp educational diagram/infographic with
  clear labels, visual diagrams (such as tooth numbering diagram, 835 ERA file flow, or claim
  lifecycle diagram), and credit "Muhammad Asif | Medical & Dental RCM Educator".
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
    if y2 <= y1 + 8:
        return
    draw.line([(x, y1), (x, y2 - 6)], fill=color, width=3)
    draw.polygon([(x - 6, y2 - 8), (x + 6, y2 - 8), (x, y2)], fill=color)


def _draw_arrow_right(draw: ImageDraw.Draw, x1: int, x2: int, y: int, color):
    if x2 <= x1 + 8:
        return
    draw.line([(x1, y), (x2 - 6, y)], fill=color, width=3)
    draw.polygon([(x2 - 8, y - 6), (x2 - 8, y + 6), (x2, y)], fill=color)


def _draw_tooth_diagram(draw: ImageDraw.Draw, x1: int, y1: int, x2: int, y2: int, teal, gold, white, muted):
    """Draws a clean Universal 4-quadrant dental arch diagram inside the given box."""
    draw.rounded_rectangle([x1, y1, x2, y2], radius=12, fill=(13, 21, 38), outline=(42, 62, 96), width=2)
    lbl_f = load_font(14, bold=True)
    num_f = load_font(13, bold=True)

    draw.text((x1 + 16, y1 + 12), "UNIVERSAL TOOTH ARCH & QUADRANTS (1–32)", fill=gold, font=lbl_f)

    # Crosshair axes dividing Q1, Q2, Q3, Q4
    mid_x = (x1 + x2) // 2
    mid_y = y1 + 115
    draw.line([(x1 + 24, mid_y), (x2 - 24, mid_y)], fill=(51, 71, 108), width=2)
    draw.line([(mid_x, y1 + 42), (mid_x, y2 - 18)], fill=(51, 71, 108), width=2)

    quadrants = [
        ("Q1: UR (1–8)", x1 + 24, y1 + 44, list(range(1, 9)), teal),
        ("Q2: UL (9–16)", mid_x + 18, y1 + 44, list(range(9, 17)), teal),
        ("Q3: LL (17–24)", mid_x + 18, mid_y + 12, list(range(17, 25)), gold),
        ("Q4: LR (25–32)", x1 + 24, mid_y + 12, list(range(25, 33)), gold),
    ]

    for q_label, qx, qy, teeth, col in quadrants:
        draw.text((qx, qy), q_label, fill=muted, font=num_f)
        ty = qy + 22
        box_size = 28
        gap = 5
        for idx, t_num in enumerate(teeth):
            tx = qx + idx * (box_size + gap)
            draw.rounded_rectangle([tx, ty, tx + box_size, ty + 32], radius=6, fill=(24, 38, 64), outline=col, width=2)
            label = str(t_num)
            tw = _text_width(draw, label, num_f)
            draw.text((tx + (box_size - tw) // 2, ty + 8), label, fill=white, font=num_f)


def _draw_era_file_diagram(draw: ImageDraw.Draw, x1: int, y1: int, x2: int, y2: int, teal, gold, white, muted):
    """Draws an 835/ERA & 837 EDI file exchange flow diagram inside the given box."""
    draw.rounded_rectangle([x1, y1, x2, y2], radius=12, fill=(13, 21, 38), outline=(42, 62, 96), width=2)
    lbl_f = load_font(14, bold=True)
    box_t_f = load_font(14, bold=True)
    sub_f = load_font(12, bold=False)

    draw.text((x1 + 16, y1 + 12), "EDI 837 / 835 ERA FILE & REMITTANCE DIAGRAM", fill=gold, font=lbl_f)

    nodes = [
        ("837P / 837D", "Claim File", teal),
        ("Clearinghouse", "277CA Scrub", teal),
        ("Payer Adjud.", "CLP / CAS", gold),
        ("835 ERA", "Auto-Post", teal),
    ]

    pad_x = 18
    gap_x = 22
    usable_w = (x2 - x1) - pad_x * 2 - gap_x * (len(nodes) - 1)
    nw = usable_w // len(nodes)
    ny1 = y1 + 52
    ny2 = y2 - 22
    cy = (ny1 + ny2) // 2

    for i, (top_txt, bot_txt, col) in enumerate(nodes):
        nx1 = x1 + pad_x + i * (nw + gap_x)
        nx2 = nx1 + nw
        draw.rounded_rectangle([nx1, ny1, nx2, ny2], radius=10, fill=(22, 35, 58), outline=col, width=2)

        w1 = _text_width(draw, top_txt, box_t_f)
        w2 = _text_width(draw, bot_txt, sub_f)
        draw.text((nx1 + (nw - w1) // 2, ny1 + 22), top_txt, fill=white, font=box_t_f)
        draw.text((nx1 + (nw - w2) // 2, ny1 + 48), bot_txt, fill=muted, font=sub_f)

        if i < len(nodes) - 1:
            _draw_arrow_right(draw, nx2 + 3, nx2 + gap_x - 3, cy, col)


def _render_detailed_rcm_infographic(data: dict, output_path: str) -> str:
    width, height = 1600, 900
    bg_color = (9, 15, 28)
    panel_bg = (17, 27, 46)
    panel_alt = (22, 35, 58)
    border_teal = (20, 184, 166)
    border_gold = (245, 158, 11)
    border_coral = (244, 63, 94)
    text_white = (248, 250, 252)
    text_muted = (148, 163, 184)
    text_soft = (203, 213, 225)

    img = Image.new("RGB", (width, height), color=bg_color)
    draw = ImageDraw.Draw(img)

    # Top accent bar
    draw.rectangle([0, 0, width // 2, 10], fill=border_teal)
    draw.rectangle([width // 2, 0, width, 10], fill=border_gold)

    badge_f = load_font(15, bold=True)
    title_f = load_font(32, bold=True)
    sub_f = load_font(19, bold=False)
    sec_h_f = load_font(18, bold=True)
    step_t_f = load_font(17, bold=True)
    body_f = load_font(15, bold=False)
    small_f = load_font(14, bold=False)
    brand_f = load_font(20, bold=True)

    topic = (data.get("topic") or "Revenue Cycle Management").strip()
    subtitle = (data.get("subtitle") or "End-to-End Medical & Dental Billing Architecture").strip()
    domain = (data.get("domain") or "").lower()
    combined_text = f"{topic} {subtitle}".lower()

    # Header
    badge_txt = "RCM & BILLING VISUAL GUIDE"
    badge_w = _text_width(draw, badge_txt, badge_f) + 28
    draw.rounded_rectangle([40, 22, 40 + badge_w, 50], radius=8, fill=panel_alt, outline=border_teal, width=2)
    draw.text((54, 28), badge_txt, fill=border_teal, font=badge_f)

    title_lines = _wrap_to_width(draw, topic, title_f, width - 80)
    draw.text((40, 58), title_lines[0] if title_lines else topic, fill=text_white, font=title_f)

    sub_lines = _wrap_to_width(draw, subtitle, sub_f, width - 80)
    draw.text((40, 98), sub_lines[0] if sub_lines else subtitle, fill=text_muted, font=sub_f)

    draw.line([(40, 134), (width - 40, 134)], fill=(30, 41, 59), width=2)

    # LEFT COLUMN (x: 40..780, y: 150..816): 5-step process flow
    left_x1, left_y1, left_x2, left_y2 = 40, 150, 780, 816
    draw.rounded_rectangle([left_x1, left_y1, left_x2, left_y2], radius=16, fill=panel_bg, outline=(36, 54, 84), width=2)
    draw.text((64, 166), "01 / OPERATIONAL FLOW DIAGRAM", fill=border_teal, font=sec_h_f)

    steps = data.get("workflow_steps", [])[:5]
    while len(steps) < 5:
        steps.append({"step": f"Step {len(steps) + 1}", "detail": "Verify accuracy, codes, and payer rules."})

    node_h = 92
    node_gap = 26
    cur_y = 200
    for idx, st in enumerate(steps):
        ny2 = cur_y + node_h
        accent = border_gold if idx == len(steps) - 1 else border_teal
        draw.rounded_rectangle([64, cur_y, 756, ny2], radius=12, fill=panel_alt, outline=accent, width=2)

        draw.rounded_rectangle([80, cur_y + 18, 134, ny2 - 18], radius=8, fill=accent)
        num_str = f"0{idx + 1}"
        num_w = _text_width(draw, num_str, step_t_f)
        draw.text((80 + (54 - num_w) // 2, cur_y + 28), num_str, fill=bg_color, font=step_t_f)

        st_title = " ".join(_wrap_to_width(draw, str(st.get("step", "")), step_t_f, 565)[:1])
        st_detail = " ".join(_wrap_to_width(draw, str(st.get("detail", "")), body_f, 565)[:1])
        draw.text((152, cur_y + 16), st_title, fill=text_white, font=step_t_f)
        draw.text((152, cur_y + 46), st_detail, fill=text_soft, font=body_f)

        if idx < len(steps) - 1:
            _draw_arrow_down(draw, 410, ny2 + 2, ny2 + node_gap - 2, border_teal)
        cur_y = ny2 + node_gap

    # RIGHT TOP PANEL (x: 804..1560, y: 150..448): Visual Diagram + Reference Codes
    rx1, ry1, rx2, ry2 = 804, 150, 1560, 448
    draw.rounded_rectangle([rx1, ry1, rx2, ry2], radius=16, fill=panel_bg, outline=(36, 54, 84), width=2)
    draw.text((828, 166), "02 / VISUAL DIAGRAM & KEY CODES", fill=border_gold, font=sec_h_f)

    is_dental = domain == "dental" or any(k in combined_text for k in ("dental", "tooth", "cdt", "crown", "endodontic", "periodontal"))
    if is_dental:
        _draw_tooth_diagram(draw, 828, 198, 1536, 342, border_teal, border_gold, text_white, text_muted)
    else:
        _draw_era_file_diagram(draw, 828, 198, 1536, 342, border_teal, border_gold, text_white, text_muted)

    rows = data.get("reference_rows", [])[:3]
    while len(rows) < 3:
        rows.append("835 / CARC — Match payer adjustment codes to contract rules")
    ref_y = 352
    for r_idx, row in enumerate(rows):
        wrapped = _wrap_to_width(draw, str(row), small_f, 690)
        line_txt = wrapped[0] if wrapped else ""
        col = border_gold if r_idx % 2 == 0 else border_teal
        draw.text((832, ref_y + r_idx * 28), f"▸ {line_txt}", fill=text_white if r_idx == 0 else text_soft, font=small_f)

    # RIGHT BOTTOM PANEL (x: 804..1560, y: 466..816): Denial Traps & Pro Tip
    by1, by2 = 466, 816
    draw.rounded_rectangle([rx1, by1, rx2, by2], radius=16, fill=panel_bg, outline=(36, 54, 84), width=2)
    draw.text((828, 482), "03 / DENIAL TRAPS & ACTION CHECKLIST", fill=border_coral, font=sec_h_f)

    traps = data.get("denial_traps", [])[:4]
    while len(traps) < 4:
        traps.append("Incomplete COB or unverified eligibility before billing")

    ty = 514
    for trap in traps:
        t_lines = _wrap_to_width(draw, str(trap), small_f, 675)
        draw.text((834, ty), f"• {t_lines[0] if t_lines else ''}", fill=text_soft, font=small_f)
        ty += 28

    # Pro tip box inside right-bottom card
    tip_y1 = 636
    tip_y2 = 796
    draw.rounded_rectangle([828, tip_y1, 1536, tip_y2], radius=12, fill=(18, 46, 54), outline=border_teal, width=2)
    draw.text((848, tip_y1 + 14), "PRO TIP", fill=border_teal, font=badge_f)

    tip_text = (data.get("pro_tip") or "Audit front-end eligibility and coding before claim submission.").strip()
    tip_lines = _wrap_to_width(draw, tip_text, body_f, 665)
    cur_tip_y = tip_y1 + 44
    for line in tip_lines[:3]:
        draw.text((848, cur_tip_y), line, fill=text_white, font=body_f)
        cur_tip_y += 28

    # FOOTER BAR (y: 832..884) with clean non-overlapping alignment
    fy1, fy2 = 832, 884
    draw.rounded_rectangle([40, fy1, 1560, fy2], radius=12, fill=panel_alt, outline=(36, 54, 84), width=2)

    name_txt = "MUHAMMAD ASIF"
    role_txt = "Medical & Dental RCM / Billing Educator"
    tagline_txt = "Clean Claims  •  Faster Cashflow"

    name_w = _text_width(draw, name_txt, brand_f)
    role_w = _text_width(draw, role_txt, body_f)
    tag_w = _text_width(draw, tagline_txt, body_f)

    name_x = 64
    sep_x = name_x + name_w + 18
    role_x = sep_x + 18
    tag_x = width - 64 - tag_w

    draw.text((name_x, fy1 + 14), name_txt, fill=border_gold, font=brand_f)
    draw.line([(sep_x, fy1 + 12), (sep_x, fy2 - 12)], fill=(71, 85, 105), width=2)
    if role_x + role_w + 24 < tag_x:
        draw.text((role_x, fy1 + 16), role_txt, fill=text_white, font=body_f)
    draw.text((tag_x, fy1 + 16), tagline_txt, fill=border_teal, font=body_f)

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

Requirements:
- Clean dark navy background (#090F1C) with structured cards, arrows, and teal (#14B8A6) + gold (#F59E0B) accents.
- Include clear diagrams (such as dental arch/quadrant diagram, 835/ERA remittance flow, or claim workflow)
  with crisp, legible English labels and zero overlapping or cut-off text.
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

    print("Rendering aligned multi-panel RCM diagram.")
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
    print("Successfully published visual RCM post to LinkedIn.")


def run():
    content = generate_billing_content()
    image_file = create_beautiful_image(content)
    publish_to_linkedin(image_file, content["linkedin_post"])


if __name__ == "__main__":
    run()
