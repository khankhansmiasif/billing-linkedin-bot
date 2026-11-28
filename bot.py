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
You are a Medical and Dental Revenue Cycle Management (RCM) educator.
Generate one practical, high-value educational LinkedIn post about medical or dental billing theory
(such as coordination of benefits, clean claim scrubbing, ERA/835 posting, denial prevention,
eligibility verification, timely filing, or patient balance transparency).

Return ONLY valid JSON with these exact keys:
- "topic": Short exact topic title (max 6 words)
- "linkedin_post": Engaging LinkedIn post text (120-200 words, clear line breaks, 3-5 hashtags at the end)
- "detailed_visual_prompt": Detailed visual description of a clean, structured, high-resolution
  educational flow diagram or multi-panel infographic explaining this exact topic, with clear arrows,
  step labels, and concise key points. Do NOT include placeholder URLs or clutter.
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
            print(f"Text model {model_name} failed: {exc}")
            if model_name == "gemini-3.8-flash":
                raise


def _clean_diagram_fallback(topic: str, output_path: str) -> str:
    width, height = 1200, 675
    bg = (11, 18, 32)
    card_bg = (22, 33, 54)
    teal = (20, 184, 166)
    amber = (245, 158, 11)
    white = (248, 250, 252)
    muted = (148, 163, 184)

    img = Image.new("RGB", (width, height), color=bg)
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, width, 10], fill=teal)
    kicker_font = load_font(18, bold=True)
    heading_font = load_font(36, bold=True)
    step_title_font = load_font(22, bold=True)
    step_body_font = load_font(18, bold=False)
    footer_font = load_font(18, bold=False)

    draw.text((60, 42), "RCM WORKFLOW DIAGRAM", fill=teal, font=kicker_font)
    title_wrapped = textwrap.wrap(topic or "Revenue Cycle Process", width=48)
    y = 74
    for line in title_wrapped[:2]:
        draw.text((60, y), line, fill=white, font=heading_font)
        y += 44

    stages = [
        ("01", "Verify & Screen", "Confirm active coverage, payer rules, and COB order."),
        ("02", "Code & Scrub", "Validate codes, modifiers, and claim attachments."),
        ("03", "Submit & Track", "Transmit clean claim and monitor clearinghouse status."),
        ("04", "Reconcile & Resolve", "Post ERA/835 accurately and work denials fast."),
    ]

    start_x = 60
    card_w = 248
    gap = 29
    top_y = 210
    card_h = 340

    for i, (num, st_title, st_desc) in enumerate(stages):
        x1 = start_x + i * (card_w + gap)
        x2 = x1 + card_w
        border_col = amber if i == 3 else teal

        draw.rounded_rectangle(
            [x1, top_y, x2, top_y + card_h],
            radius=16,
            fill=card_bg,
            outline=border_col,
            width=2,
        )
        draw.text((x1 + 20, top_y + 20), f"STEP {num}", fill=border_col, font=kicker_font)

        ty = top_y + 58
        for line in textwrap.wrap(st_title, width=20):
            draw.text((x1 + 20, ty), line, fill=white, font=step_title_font)
            ty += 28

        by = top_y + 135
        for line in textwrap.wrap(st_desc, width=24):
            draw.text((x1 + 20, by), line, fill=muted, font=step_body_font)
            by += 26

        if i < len(stages) - 1:
            arrow_y = top_y + card_h // 2
            draw.line([x2 + 5, arrow_y, x2 + gap - 5, arrow_y], fill=teal, width=3)

    draw.text(
        (60, 610),
        "Muhammad Asif  •  Medical & Dental RCM / Billing Educator",
        fill=muted,
        font=footer_font,
    )

    img.save(output_path, format="PNG")
    return output_path


def create_beautiful_image(
    topic: str, visual_prompt: str, output_path: str = "billing_diagram.png"
) -> str:
    client = genai.Client(api_key=GEMINI_API_KEY)
    diagram_prompt = f"""
Create a sharp, visually appealing, structured educational diagram infographic about "{topic}"
for medical and dental Revenue Cycle Management (RCM).

Visual layout requirements:
- Clean dark navy/slate background (#0B1220 / #162136) with crisp teal (#14B8A6) and gold (#F59E0B) accents.
- Clear diagram flow with connected nodes, directional arrows, and well-organized sections.
- Crisp, readable text with short labels and bullet points—no overlapping text or garbled letters.
- Topic details to illustrate: {visual_prompt}
- Include a clean bottom credit: "Muhammad Asif | RCM & Billing Educator".
"""
    for img_model in ("gemini-2.5-flash-image", "gemini-3.1-flash-image"):
        try:
            response = client.models.generate_content(
                model=img_model,
                contents=diagram_prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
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
            print(f"Image model {img_model} failed: {exc}")

    print("Falling back to structured workflow diagram.")
    return _clean_diagram_fallback(topic, output_path)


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
                "title": "Billing Reference & Diagram",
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
    print("Successfully published visual billing post to LinkedIn.")


def run():
    content = generate_billing_content()
    image_file = create_beautiful_image(
        content.get("topic", "RCM Billing Theory"),
        content.get("detailed_visual_prompt", ""),
    )
    publish_to_linkedin(image_file, content["linkedin_post"])


if __name__ == "__main__":
    run()
