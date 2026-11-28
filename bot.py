import datetime
import json
import os
import base64
import re
import requests
from openai import OpenAI

# Required GitHub repository secrets:
# OPENAI_API_KEY
# LINKEDIN_ACCESS_TOKEN
#
# Optional GitHub repository variables/secrets:
# OPENAI_TEXT_MODEL (default: gpt-4.1-mini)
# OPENAI_IMAGE_MODEL (default: gpt-image-1)
# LINKEDIN_VERSION (default: 202601)
# DRY_RUN (default: true)

OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
LINKEDIN_ACCESS_TOKEN = os.environ["LINKEDIN_ACCESS_TOKEN"]

TEXT_MODEL = os.environ.get("OPENAI_TEXT_MODEL") or "gpt-4.1-mini"
IMAGE_MODEL = os.environ.get("OPENAI_IMAGE_MODEL") or "gpt-image-1"
DRY_RUN = os.environ.get("DRY_RUN", "true").strip().lower() == "true"

client = OpenAI(api_key=OPENAI_API_KEY)

THEMES = [
    {
        "name": "Warm Ivory & Teal",
        "description": "warm ivory background, deep teal headings, restrained amber accents",
    },
    {
        "name": "Deep Emerald & Gold",
        "description": "deep emerald background, crisp mint panels, elegant muted-gold accents",
    },
    {
        "name": "Soft Sky & Royal Indigo",
        "description": "soft sky-blue background, royal-indigo typography, small orange accents",
    },
    {
        "name": "Charcoal & Warm Coral",
        "description": "charcoal background, warm-coral highlights, clean pale-blue details",
    },
    {
        "name": "Mint Mist & Navy",
        "description": "very light mint background, strong navy typography, subtle green accents",
    },
    {
        "name": "Plum Night & Amber",
        "description": "deep plum background, soft-lavender panels, warm amber highlights",
    },
]


def pick_theme():
    """Rotate the visual theme over time."""
    seed = int(datetime.datetime.now(datetime.timezone.utc).timestamp()) // 30
    return THEMES[seed % len(THEMES)]


def clean_text(value, field_name, max_length=None):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"'{field_name}' must be a non-empty string.")
    value = re.sub(r"\s+", " ", value).strip()
    if max_length and len(value) > max_length:
        value = value[:max_length].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return value


def validate_content(data):
    """Validate and normalize the AI response before using it."""
    if not isinstance(data, dict):
        raise ValueError("The AI response must be a JSON object.")

    data["topic"] = clean_text(data.get("topic"), "topic", 70)
    data["subtitle"] = clean_text(data.get("subtitle"), "subtitle", 110)
    data["quick_takeaway"] = clean_text(
        data.get("quick_takeaway"), "quick_takeaway", 180
    )
    data["linkedin_post"] = clean_text(
        data.get("linkedin_post"), "linkedin_post", 3000
    )

    steps = data.get("diagram_steps")
    if not isinstance(steps, list) or len(steps) != 4:
        raise ValueError("diagram_steps must contain exactly four items.")

    normalized_steps = []
    for index, step in enumerate(steps, start=1):
        if not isinstance(step, dict):
            raise ValueError(f"Diagram step {index} must be an object.")
        normalized_steps.append(
            {
                "label": clean_text(step.get("label"), f"step {index} label", 35),
                "note": clean_text(step.get("note"), f"step {index} note", 75),
            }
        )
    data["diagram_steps"] = normalized_steps

    for key in ("comparison_left", "comparison_right"):
        panel = data.get(key)
        if not isinstance(panel, dict):
            raise ValueError(f"{key} must be an object.")
        title = clean_text(panel.get("title"), f"{key} title", 45)
        points = panel.get("points")
        if not isinstance(points, list) or len(points) != 3:
            raise ValueError(f"{key}.points must contain exactly three items.")
        data[key] = {
            "title": title,
            "points": [
                clean_text(point, f"{key} point", 65) for point in points
            ],
        }

    return data


def generate_billing_content():
    prompt = """
You are an experienced, careful Medical and Dental Billing educator.

Create one original, practical educational topic for medical or dental billing
professionals. Rotate naturally among topics such as eligibility checks,
benefit verification, prior authorization, claim submission, clean claims,
claim rejections, denials, EOBs, ERA/EFT, payment posting, coordination of
benefits, AR follow-up, documentation, patient estimates, and dental claim
attachments. Do not focus on coding rules that require payer-specific details.

The content must be useful to beginners and working billing staff.
Do not invent payer policies, deadlines, coverage guarantees, statistics,
or legal requirements. If a point varies by payer or plan, say so.

Return ONLY valid JSON with exactly these keys:
{
  "topic": "short title, maximum 6 words",
  "subtitle": "one-line explanation, maximum 10 words",
  "diagram_steps": [
    {"label": "maximum 3 words", "note": "maximum 7 words"},
    {"label": "maximum 3 words", "note": "maximum 7 words"},
    {"label": "maximum 3 words", "note": "maximum 7 words"},
    {"label": "maximum 3 words", "note": "maximum 7 words"}
  ],
  "comparison_left": {
    "title": "short title",
    "points": ["short point", "short point", "short point"]
  },
  "comparison_right": {
    "title": "short title",
    "points": ["short point", "short point", "short point"]
  },
  "quick_takeaway": "one practical tip, maximum 14 words",
  "linkedin_post": "110-160 words, friendly professional tone, short paragraphs,
  one useful question or engagement prompt, and 3-4 relevant hashtags"
}

Make the four diagram steps a logical sequence. Make the comparison genuinely
helpful and relevant to the topic. Avoid repeating the same topic wording.
Use plain English and explain abbreviations when appropriate.
"""
    response = client.chat.completions.create(
        model=TEXT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.8,
    )

    raw_content = response.choices[0].message.content
    if not raw_content:
        raise ValueError("The AI returned an empty content response.")

    try:
        parsed = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        raise ValueError(f"The AI response was not valid JSON: {exc}") from exc

    return validate_content(parsed)


def create_infographic(data, output_path="billing_diagram.png"):
    theme = pick_theme()
    steps = data["diagram_steps"]
    left = data["comparison_left"]
    right = data["comparison_right"]

    prompt = f"""
Design a premium, highly readable LinkedIn infographic for a Medical and
Dental Billing educator.

CANVAS:
- Landscape 3:2 composition, suitable for a LinkedIn feed.
- Strong editorial layout with generous margins and consistent alignment.
- Clear visual hierarchy; polished professional healthcare-business design.
- Use this palette: {theme['description']}.
- High contrast between text and background.

EXACT CONTENT TO INCLUDE:
Main title: {data['topic']}
Subtitle: {data['subtitle']}

A four-step process displayed in four clearly separated numbered cards:
1. {steps[0]['label']} — {steps[0]['note']}
2. {steps[1]['label']} — {steps[1]['note']}
3. {steps[2]['label']} — {steps[2]['note']}
4. {steps[3]['label']} — {steps[3]['note']}

Comparison panel on the left:
Title: {left['title']}
- {left['points'][0]}
- {left['points'][1]}
- {left['points'][2]}

Comparison panel on the right:
Title: {right['title']}
- {right['points'][0]}
- {right['points'][1]}
- {right['points'][2]}

Bottom takeaway strip:
{data['quick_takeaway']}

Footer, written exactly:
MUHAMMAD ASIF | Medical & Dental Billing Made Simple

DESIGN DIRECTION:
Use tasteful, simple vector-style healthcare and insurance icons. Make the
four-step sequence the visual focus, with subtle connecting arrows. Keep
comparison panels compact and balanced. Use a modern sans-serif type style,
large readable headings, and short text lines. Ensure every word is spelled
correctly and all supplied text is reproduced exactly.

IMPORTANT:
Do not invent, paraphrase, duplicate, or add any text, numbers, claims, logos,
or statistics. Do not use tiny text. Do not crop any text. Do not add a
watermark. Prioritize legibility and a clean, uncluttered composition.
"""
    result = client.images.generate(
        model=IMAGE_MODEL,
        prompt=prompt,
        size="1536x1024",
        n=1,
    )

    image_b64 = result.data[0].b64_json
    if not image_b64:
        raise ValueError("The image API returned no image data.")

    image_bytes = base64.b64decode(image_b64)
    with open(output_path, "wb") as image_file:
        image_file.write(image_bytes)

    print(f"Generated infographic using {IMAGE_MODEL} | theme: {theme['name']}")
    return output_path


def get_person_urn():
    response = requests.get(
        "https://api.linkedin.com/v2/userinfo",
        headers={"Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}"},
        timeout=30,
    )
    response.raise_for_status()

    subject = response.json().get("sub")
    if not subject:
        raise ValueError("LinkedIn userinfo response did not contain a subject ID.")

    return f"urn:li:person:{subject}"


def publish_to_linkedin(image_path, post_text):
    person_urn = get_person_urn()
    headers = {
        "Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
        "Linkedin-Version": os.environ.get("LINKEDIN_VERSION", "202601"),
    }

    init_response = requests.post(
        "https://api.linkedin.com/rest/images?action=initializeUpload",
        headers=headers,
        json={"initializeUploadRequest": {"owner": person_urn}},
        timeout=30,
    )
    init_response.raise_for_status()

    init_data = init_response.json().get("value", {})
    upload_url = init_data.get("uploadUrl")
    image_urn = init_data.get("image")
    if not upload_url or not image_urn:
        raise ValueError("LinkedIn did not return an upload URL and image URN.")

    with open(image_path, "rb") as image_file:
        upload_response = requests.put(
            upload_url,
            headers={
                "Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}",
                "Content-Type": "image/png",
            },
            data=image_file,
            timeout=60,
        )
    upload_response.raise_for_status()

    payload = {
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
                "title": "Medical and Dental Billing Infographic",
                "id": image_urn,
            }
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }

    post_response = requests.post(
        "https://api.linkedin.com/rest/posts",
        headers=headers,
        json=payload,
        timeout=30,
    )
    post_response.raise_for_status()

    print("Successfully published post to LinkedIn.")
    print(f"LinkedIn response status: {post_response.status_code}")


def run():
    print(f"Starting billing content bot | DRY_RUN={DRY_RUN}")
    content = generate_billing_content()
    image_file = create_infographic(content)

    print("\n--- Generated LinkedIn post text ---\n")
    print(content["linkedin_post"])

    if DRY_RUN:
        print("\nDRY_RUN is enabled. Publishing skipped.")
        print(f"Generated image: {image_file}")
        return

    publish_to_linkedin(image_file, content["linkedin_post"])


if __name__ == "__main__":
    run()
