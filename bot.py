import json
import os
import re
import textwrap
import requests
from google import genai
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
- "title": short card headline (max 8 words)
- "subtitle": short subheadline (max 10 words)
- "key_takeaways": array of 3 concise bullet strings (each max 10 words)
- "linkedin_post": engaging LinkedIn post text (120-200 words, clear formatting, 3-5 relevant hashtags at the end)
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


def create_card_image(data: dict, output_path: str = "billing_card.png") -> str:
    width, height = 1200, 628
    bg_color = (15, 23, 42)        # Deep slate-blue
    accent_color = (20, 184, 166)  # Teal
    text_color = (248, 250, 252)   # Crisp off-white
    muted_color = (148, 163, 184)  # Slate gray

    img = Image.new("RGB", (width, height), color=bg_color)
    draw = ImageDraw.Draw(img)

    # Top accent bar and left badge stripe
    draw.rectangle([0, 0, width, 10], fill=accent_color)
    draw.rectangle([70, 75, 82, 550], fill=accent_color)

    badge_font = load_font(20, bold=True)
    title_font = load_font(44, bold=True)
    subtitle_font = load_font(26, bold=False)
    bullet_font = load_font(24, bold=False)

    draw.text((110, 75), "RCM & BILLING THEORY", fill=accent_color, font=badge_font)

    y = 120
    for line in textwrap.wrap(data.get("title", "Billing Concept"), width=34):
        draw.text((110, y), line, fill=text_color, font=title_font)
        y += 54

    y += 10
    for line in textwrap.wrap(data.get("subtitle", ""), width=52):
        draw.text((110, y), line, fill=muted_color, font=subtitle_font)
        y += 34

    y += 24
    for item in data.get("key_takeaways", [])[:3]:
        wrapped = textwrap.wrap(f"• {item}", width=54)
        for idx, line in enumerate(wrapped):
            x_offset = 110 if idx == 0 else 128
            draw.text((x_offset, y), line, fill=text_color, font=bullet_font)
            y += 34
        y += 8

    img.save(output_path, format="PNG")
    return output_path


def publish_to_linkedin(image_path: str, post_text: str) -> None:
    person_urn = get_person_urn()
    headers = {
        "Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
    }

    register_payload = {
        "registerUploadRequest": {
            "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"],
            "owner": person_urn,
            "serviceRelationships": [
                {
                    "identifier": "urn:li:userGeneratedContent",
                    "relationshipType": "IMPLICIT_BINDING",
                }
            ],
        }
    }
    reg_res = requests.post(
        "https://api.linkedin.com/v2/assets?action=registerUpload",
        headers=headers,
        json=register_payload,
        timeout=30,
    )
    reg_res.raise_for_status()
    reg_data = reg_res.json()

    upload_url = reg_data["value"]["uploadMechanism"][
        "com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest"
    ]["uploadUrl"]
    asset_urn = reg_data["value"]["asset"]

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
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": post_text},
                "shareMediaCategory": "IMAGE",
                "media": [
                    {
                        "status": "READY",
                        "description": {"text": "RCM & Billing Educational Card"},
                        "media": asset_urn,
                        "title": {"text": "Billing Theory Card"},
                    }
                ],
            }
        },
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
    }

    post_res = requests.post(
        "https://api.linkedin.com/v2/ugcPosts",
        headers=headers,
        json=post_payload,
        timeout=30,
    )
    post_res.raise_for_status()
    print("Successfully published billing post to LinkedIn.")


def run():
    content = generate_billing_content()
    image_file = create_card_image(content)
    publish_to_linkedin(image_file, content["linkedin_post"])


if __name__ == "__main__":
    run()
