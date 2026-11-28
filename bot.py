import json
import os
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
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "arialbd.ttf" if bold else "arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def generate_billing_content() -> dict:
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = """
    You are a medical and dental billing / RCM educator.
    Pick ONE practical billing theory concept (rotate across medical billing, dental billing,
    CDT/CPT coding, COB, timely filing, ERA/EOB, modifiers, or A/R denial prevention).
    Do NOT use any real patient or clinic data.

    Return ONLY valid JSON with these exact keys:
    - "card_tag": short category label (e.g. "DENTAL BILLING • COB" or "MEDICAL RCM • MODIFIERS")
    - "card_title": short punchy headline for the image (max 7 words)
    - "card_points": list of 3 short bullet takeaways for the image (each max 10 words)
    - "linkedin_post": a clear, practical LinkedIn post (120-180 words) explaining the theory
      and ending with 3-5 relevant hashtags (#MedicalBilling #DentalBilling #RCM #RevenueCycle).
    """
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={"response_mime_type": "application/json"},
    )
    return json.loads(response.text)


def create_card_image(data: dict, output_path: str = "billing_card.png") -> str:
    width, height = 1200, 1200
    bg_color = (15, 23, 42)
    card_bg = (30, 41, 59)
    accent = (20, 184, 166)
    warm_accent = (249, 115, 22)
    text_white = (248, 250, 252)
    text_muted = (148, 163, 184)

    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([50, 50, width - 50, height - 50], radius=28, fill=card_bg, outline=accent, width=3)

    font_tag = load_font(26, bold=True)
    font_title = load_font(52, bold=True)
    font_body = load_font(34, bold=False)
    font_footer = load_font(24, bold=False)

    draw.text((100, 105), data["card_tag"].upper(), fill=warm_accent, font=font_tag)

    y = 170
    for line in textwrap.wrap(data["card_title"], width=28):
        draw.text((100, y), line, fill=text_white, font=font_title)
        y += 66

    y += 20
    draw.line([(100, y), (width - 100, y)], fill=accent, width=3)
    y += 45

    for point in data["card_points"][:3]:
        wrapped = textwrap.wrap(f"• {point}", width=44)
        for idx, line in enumerate(wrapped):
            x_offset = 100 if idx == 0 else 124
            draw.text((x_offset, y), line, fill=text_white, font=font_body)
            y += 48
        y += 28

    draw.text((100, height - 115), "Mohammad Asif • Medical & Dental Billing RCM", fill=text_muted, font=font_footer)

    img.save(output_path)
    return output_path


def post_to_linkedin(image_path: str, caption: str):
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
                    "relationshipType": "OWNER",
                    "identifier": "urn:li:userGeneratedContent",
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
            data=f,
            timeout=60,
        )
    upload_res.raise_for_status()

    post_payload = {
        "author": person_urn,
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": caption},
                "shareMediaCategory": "IMAGE",
                "media": [
                    {
                        "status": "READY",
                        "description": {"text": "Billing theory visual card"},
                        "media": asset_urn,
                        "title": {"text": "Billing Theory Breakdown"},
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
    print("Successfully published to LinkedIn:", post_res.json().get("id"))


def main():
    content = generate_billing_content()
    image_file = create_card_image(content)
    post_to_linkedin(image_file, content["linkedin_post"])


if __name__ == "__main__":
    main()
