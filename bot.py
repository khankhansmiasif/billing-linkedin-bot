import json
import os
import re
import requests
from google import genai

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


def generate_billing_content() -> dict:
    client = genai.Client(api_key=GEMINI_API_KEY)
    
    # Let's generate a highly valuable post first
    prompt = """
You are a Medical and Dental Revenue Cycle Management (RCM) educator.
Generate one practical, high-value educational LinkedIn post about medical or dental billing theory
(such as coordination of benefits, clean claim scrubbing, ERA/835 posting, denial prevention,
eligibility verification, timely filing, or patient balance transparency).

Return ONLY valid JSON with these exact keys:
- "topic": The exact specific billing/RCM topic (e.g., "Coordination of Benefits")
- "linkedin_post": engaging LinkedIn post text (120-200 words, clear formatting, 3-5 relevant hashtags at the end)
- "detailed_visual_prompt": A highly detailed prompt for an image generator to create a stunning,
  intricate, professional infographic/reference poster about this topic. Detail the visual sections, text labels, charts,
  workflows, and mention brand placement for "Muhammad Asif" (Revenue Cycle Educator | RCM Specialist) at the bottom.
"""
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    raw = (response.text or "").strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
    return json.loads(raw)


def create_beautiful_image(visual_prompt: str, output_path: str = "billing_diagram.png") -> str:
    # Use Gemini's imaging capabilities to design a professional RCM info-diagram
    client = genai.Client(api_key=GEMINI_API_KEY)
    
    # Augment the prompt to force the gorgeous multi-grid/flow style in the target aesthetic
    enhanced_prompt = f"""
An educational, highly detailed and professional info-graphic reference guide image about {visual_prompt}. 
Organized into multiple structured, color-coded grid sections with dark navy, bright yellow, and teal accents.
Top title block reads "MEDICAL BILLING & CODING" with a custom subtitle matching the topic and the year "2026".
The body of the infographic must be filled with informative text, tables, lists, and flow workflow diagrams 
(like a 1-to-11 chronological step life cycle or Revenue Cycle Workflow diagrams with rich visual icons).

Include diverse visual elements like accurate icons, list bullet points, check-lists, and grids detailing:
- Commonly Billed codes/terms with descriptions.
- Workflow breakdown with step arrows.
- Top Payer guides with tiny visual badges.
- Pro Tips & checklists.

At the bottom, include a prominent dark-blue branding footer reading "MUHAMMAD ASIF" in large bold yellow, 
accompanied by "Revenue Cycle Educator | RCM & Denials Specialist" on the left, 
and "Smart Billing. Stronger Revenue." along with tiny contact icons and placeholder text 
"muhammad-asif-medicalbiller.com", "asif.billing@gmail.com", "linkedin.com/in/MuhammadAsif", "@MAsifBiller" 
and a "Stay Informed. Grow Your Revenue!" banner with an info icon on the right.

The overall image must look exceptionally sharp, complex, busy, informative, and indistinguishable 
from a high-quality professional printed reference guide poster or reference chart.
"""
    # Generating the image via the Imagen models
    result = client.models.generate_images(
        model="imagen-3.0-generate-002",
        prompt=enhanced_prompt,
        config=dict(
            number_of_images=1,
            output_mime_type="image/png",
            aspect_ratio="4:3"
        )
    )
    
    # Save image
    for generated_image in result.generated_images:
        generated_image.image.save(output_path)
        break
        
    return output_path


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
