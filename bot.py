import datetime
import json
import os
import requests
from openai import OpenAI

OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
LINKEDIN_ACCESS_TOKEN = os.environ["LINKEDIN_ACCESS_TOKEN"]
TEXT_MODEL = os.environ.get("OPENAI_TEXT_MODEL", "gpt-5.5")
IMAGE_MODEL = os.environ.get("OPENAI_IMAGE_MODEL", "gpt-image-2.5-flare")
client = OpenAI(api_key=OPENAI_API_KEY)

THEMES = [
    {"name": "Warm Ivory & Teal", "description": "warm ivory background, teal and amber accents"},
    {"name": "Deep Emerald & Gold", "description": "deep emerald background, mint and gold accents"},
    {"name": "Soft Sky & Royal Indigo", "description": "soft sky-blue background, indigo and orange accents"},
    {"name": "Charcoal & Warm Coral", "description": "charcoal background, coral and sky-blue accents"},
    {"name": "Mint Mist & Navy", "description": "mint background, navy and green accents"},
    {"name": "Plum Night & Amber", "description": "plum background, purple and amber accents"},
]

def pick_theme():
    seed = int(datetime.datetime.utcnow().timestamp()) // 30
    return THEMES[seed % len(THEMES)]


def generate_billing_content():
    prompt = """
You are a friendly Medical and Dental Billing teacher explaining concepts to beginners and billing staff.
Pick one useful, everyday medical or dental billing topic. Avoid complicated or highly specific coding claims.
Return ONLY valid JSON with these keys:
- topic: short title (maximum 6 words)
- subtitle: one-line explanation (maximum 10 words)
- diagram_steps: exactly 4 objects, each with label (maximum 3 words) and note (maximum 7 words)
- comparison_left: object with title and exactly 3 short points
- comparison_right: object with title and exactly 3 short points
- quick_takeaway: one practical tip (maximum 14 words)
- linkedin_post: friendly educational post, 110-160 words, short paragraphs and 3-4 hashtags
Use clear, practical, accurate wording. Do not invent payer policies or guarantee outcomes.
"""
    response = client.chat.completions.create(
        model=TEXT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content)


def create_infographic(data, output_path="billing_diagram.png"):
    theme = pick_theme()
    steps = data.get("diagram_steps", [])[:4]
    left = data.get("comparison_left", {})
    right = data.get("comparison_right", {})
    prompt = f"""
Create a polished, premium LinkedIn educational infographic for a medical and dental billing educator.
Topic: {data.get('topic', '')}
Subtitle: {data.get('subtitle', '')}
Four-step process, in order:
1. {steps[0].get('label','')} — {steps[0].get('note','')}
2. {steps[1].get('label','')} — {steps[1].get('note','')}
3. {steps[2].get('label','')} — {steps[2].get('note','')}
4. {steps[3].get('label','')} — {steps[3].get('note','')}
Comparison panel A: {left.get('title','')} — {', '.join(left.get('points', []))}
Comparison panel B: {right.get('title','')} — {', '.join(right.get('points', []))}
Takeaway: {data.get('quick_takeaway','')}
Brand footer text: MUHAMMAD ASIF | Medical & Dental Billing Made Simple
Visual style: {theme['description']}; sophisticated editorial infographic, excellent typography,
clear hierarchy, large numbered step cards, connected arrows, tasteful healthcare/insurance
vector illustrations, iconography, rounded panels, clean spacing, subtle depth and balanced layout.
Make all listed text legible and spelled exactly as provided. Do not add extra facts or text.
Landscape layout for LinkedIn, not a plain slide, no watermark.
"""
    result = client.images.generate(
        model=IMAGE_MODEL,
        prompt=prompt,
        size="1536x1024",
        n=1,
    )
    import base64
    image_bytes = base64.b64decode(result.data[0].b64_json)
    with open(output_path, "wb") as f:
        f.write(image_bytes)
    print(f"Generated infographic using {IMAGE_MODEL} | theme: {theme['name']}")
    return output_path


def get_person_urn():
    res = requests.get(
        "https://api.linkedin.com/v2/userinfo",
        headers={"Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}"},
        timeout=30,
    )
    res.raise_for_status()
    return f"urn:li:person:{res.json()['sub']}"

