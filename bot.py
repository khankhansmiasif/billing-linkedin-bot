import datetime
import json
import os
import base64
import requests
from openai import OpenAI

OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
LINKEDIN_ACCESS_TOKEN = os.environ["LINKEDIN_ACCESS_TOKEN"]
TEXT_MODEL = os.environ.get("OPENAI_TEXT_MODEL", "gpt-4.1-mini")
IMAGE_MODEL = os.environ.get("OPENAI_IMAGE_MODEL", "gpt-image-1")
DRY_RUN = os.environ.get("DRY_RUN", "true").lower() == "true"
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
    steps = data.get("diagram_steps", [])
    if len(steps) < 4:
        raise ValueError("Content response must contain four diagram steps.")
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
    result = client.images.generate(model=IMAGE_MODEL, prompt=prompt, size="1536x1024", n=1)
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

def publish_to_linkedin(image_path, post_text):
    person_urn = get_person_urn()
    headers = {
        "Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
        "Linkedin-Version": os.environ.get("LINKEDIN_VERSION", "202601"),
    }

    init_res = requests.post(
        "https://api.linkedin.com/rest/images?action=initializeUpload",
        headers=headers,
        json={"initializeUploadRequest": {"owner": person_urn}},
        timeout=30,
    )
    init_res.raise_for_status()
    init_data = init_res.json()["value"]
    upload_url, image_urn = init_data["uploadUrl"], init_data["image"]

    with open(image_path, "rb") as f:
        upload_res = requests.put(
            upload_url,
            headers={"Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}", "Content-Type": "image/png"},
            data=f.read(),
            timeout=60,
        )
    upload_res.raise_for_status()

    payload = {
        "author": person_urn,
        "commentary": post_text,
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "content": {"media": {"title": "Medical and Dental Billing Infographic", "id": image_urn}},
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    post_res = requests.post(
        "https://api.linkedin.com/rest/posts",
        headers=headers,
        json=payload,
        timeout=30,
    )
    post_res.raise_for_status()
    print("Successfully published post to LinkedIn.")

def run():
    content = generate_billing_content()
    image_file = create_infographic(content)
    print("\n--- Generated LinkedIn post text ---\n")
    print(content["linkedin_post"])
    if DRY_RUN:
        print("\nDRY_RUN is enabled. Publishing skipped. Image and text generated.")
        return
    publish_to_linkedin(image_file, content["linkedin_post"])

if __name__ == "__main__":
    run()
