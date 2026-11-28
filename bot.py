import json
import os
import re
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
- "topic": The exact specific billing/RCM topic (e.g., "Coordination of Benefits")
- "linkedin_post": engaging LinkedIn post text (120-200 words, clear formatting, 3-5 relevant hashtags at the end)
- "detailed_visual_prompt": A highly detailed prompt for an image generator to create a clean,
  structured, high-contrast educational diagram/infographic about this topic with clear labels,
  workflow steps or comparison boxes, and clean typography.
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
        except Exception:
            if model_name == "gemini-3.8-flash":
                raise


def _fallback_diagram(topic_prompt: str, output_path: str) -> str:
    img = Image.new("RGB", (1200, 628), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 1200, 12], fill=(20, 184, 166))
    title_font = load_font(38, bold=True)
    body_font = load_font(22, bold=False)
    draw.text((70, 60), "RCM & BILLING DIAGRAM", fill=(20, 184, 166), font=body_font)
    draw.text((70, 105), "Medical & Dental Revenue Cycle Workflow", fill=(248, 250, 252), font=title_font)

    steps = ["1. Eligibility & COB", "2. Coding & Scrubbing", "3. Claim Submission", "4. ERA / 835 & Denials"]
    box_w = 240
    gap = 30
    for idx, step in enumerate(steps):
        x1 = 70 + idx * (box_w + gap)
        x2 = x1 + box_w
        draw.rounded_rectangle([x1, 220, x2, 420], radius=16, fill=(30, 41, 59), outline=(20, 184, 166), width=3)
        draw.text((x1 + 20, 295), step, fill=(248, 250, 252), font=body_font)

    draw.text((70, 510), topic_prompt[:110], fill=(148, 163, 184), font=body_font)
    img.save(output_path, format="PNG")
    return output_path


def create_beautiful_image(visual_prompt: str, output_path: str = "billing_diagram.png") -> str:
    client = genai.Client(api_key=GEMINI_API_KEY)
    enhanced_prompt = f"""
Create a sharp, clean, well-organized educational infographic and diagram for Medical & Dental RCM:
{visual_prompt}

Design guidelines:
- Dark navy and slate background (#0F172A / #1E293B) with teal (#14B8A6) and warm gold/amber accents.
- Structured multi-box diagram or workflow chart with arrows, clear headings, and concise bullet points.
- Crisp, legible English text and clean icons; avoid tiny unreadable clutter or overlapping text.
- Include a subtle footer credit: "Muhammad Asif | RCM & Billing Educator".
"""
    for img_model in ("gemini-3.1-flash-lite-image", "gemini-3.1-flash-image"):
        try:
            response = client.models.generate_content(
                model=img_model,
                contents=enhanced_prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                ),
            )
            for part in response.parts:
                if getattr(part, "inline_data", None) and part.inline_data.data:
                    with open(output_path, "wb") as f:
                        f.write(part.inline_data.data)
                    return output_path
        except Exception:
            continue

    return _fallback_diagram(visual_prompt, output_path)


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
    image_file = create_beautiful_image(content["detailed_visual_prompt"])
    publish_to_linkedin(image_file, content["linkedin_post"])


if __name__ == "__main__":
    run()
