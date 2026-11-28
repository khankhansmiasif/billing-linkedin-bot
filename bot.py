import datetime
import os
import random
import textwrap
import requests
from PIL import Image, ImageDraw, ImageFont

LINKEDIN_ACCESS_TOKEN = os.environ.get("LINKEDIN_ACCESS_TOKEN", "")
DRY_RUN = os.environ.get("DRY_RUN", "true").strip().lower() == "true"

# No OpenAI or other paid AI API is used by this version.
WIDTH, HEIGHT = 1536, 1024

THEMES = [
    {"bg": "#F7F3E8", "ink": "#123C43", "accent": "#D49A43", "card": "#FFFFFF"},
    {"bg": "#123C35", "ink": "#E8FFF5", "accent": "#D5B56C", "card": "#21554A"},
    {"bg": "#DCEEFF", "ink": "#20366B", "accent": "#F28A45", "card": "#FFFFFF"},
    {"bg": "#242833", "ink": "#FFF0EA", "accent": "#FF7F72", "card": "#353D4C"},
    {"bg": "#E5F5EE", "ink": "#18354A", "accent": "#55A985", "card": "#FFFFFF"},
    {"bg": "#35243F", "ink": "#F6EAFB", "accent": "#E7B55C", "card": "#4A3456"},
]

TOPICS = [
    {
        "topic": "Verify Before Billing",
        "subtitle": "Make eligibility checks part of your routine",
        "steps": [("Check Details", "Confirm patient and plan"), ("Review Benefits", "Check relevant coverage"), ("Document", "Save verification notes"), ("Recheck", "Confirm before the visit")],
        "left": ("Good Verification", ["Correct member details", "Plan-specific benefit review", "Clear documentation"]),
        "right": ("Common Gaps", ["Wrong subscriber data", "Assuming coverage", "Missing verification notes"]),
        "tip": "Record the date, source and key details of each verification.",
        "caption": "Insurance verification is more than checking whether a plan is active.\n\nA reliable workflow also confirms patient and subscriber details, reviews benefits relevant to the planned service, documents what was checked, and communicates limitations or uncertainties clearly.\n\nCoverage information can change, so follow your practice's process for rechecking when needed.\n\nWhat is the most important item in your verification checklist?\n\n#MedicalBilling #DentalBilling #RCM #InsuranceVerification"
    },
    {
        "topic": "Build Cleaner Claims",
        "subtitle": "Small checks can prevent avoidable claim issues",
        "steps": [("Review", "Confirm claim information"), ("Validate", "Check required fields"), ("Attach", "Add needed documents"), ("Submit", "Follow payer workflow")],
        "left": ("Before Submit", ["Accurate demographics", "Correct billing details", "Required attachments"]),
        "right": ("Watch For", ["Missing fields", "Mismatch in details", "Unclear documentation"]),
        "tip": "Use a consistent pre-submission checklist across the team.",
        "caption": "A clean-claim routine helps billing teams catch preventable errors before submission.\n\nReview patient information, confirm the billing details, check whether supporting documents are needed, and make sure the claim is ready for the payer's process.\n\nA checklist does not guarantee payment, but it can make the workflow more consistent and easier to audit.\n\nDoes your team use a pre-submission checklist?\n\n#MedicalBilling #DentalBilling #CleanClaims #RevenueCycle"
    },
    {
        "topic": "Understand Claim Denials",
        "subtitle": "Turn denial data into workflow improvements",
        "steps": [("Identify", "Read denial explanation"), ("Categorize", "Group by root cause"), ("Correct", "Resolve supported issues"), ("Track", "Monitor recurring patterns")],
        "left": ("Useful Review", ["Root cause", "Corrective action", "Follow-up owner"]),
        "right": ("Avoid", ["Blind resubmission", "Missing documentation", "No trend tracking"]),
        "tip": "Track denial reasons by category to identify repeat problems.",
        "caption": "Denial management should be more than reacting to individual claim problems.\n\nIdentify the reason, categorize the issue, determine the appropriate correction or appeal path, and track whether the same problem keeps occurring.\n\nPatterns can help a team improve eligibility checks, documentation, claim preparation, or follow-up processes.\n\nWhich denial category takes the most time in your workflow?\n\n#DenialManagement #MedicalBilling #DentalBilling #RCM"
    },
    {
        "topic": "Follow Up on AR",
        "subtitle": "Organize follow-up around clear priorities",
        "steps": [("Sort", "Review aging buckets"), ("Prioritize", "Choose actionable claims"), ("Contact", "Follow payer process"), ("Record", "Update notes and next step")],
        "left": ("Strong Notes", ["Contact details", "Reference information", "Next action"]),
        "right": ("Weak Follow-Up", ["Vague notes", "No next date", "Repeated idle checks"]),
        "tip": "Every follow-up note should include a clear next action.",
        "caption": "Effective AR follow-up needs structure and clear documentation.\n\nOrganize claims by aging and status, prioritize actionable accounts, follow the payer's appropriate contact or portal process, and record what happened along with the next step.\n\nConsistent notes help prevent duplicated work and make handoffs easier.\n\nHow does your team organize its AR follow-up queue?\n\n#AccountsReceivable #MedicalBilling #DentalBilling #RCM"
    },
    {
        "topic": "Payment Posting Accuracy",
        "subtitle": "Match remittance details before closing the account",
        "steps": [("Review ERA", "Read payment details"), ("Match", "Link to correct claim"), ("Post", "Record payment and adjustments"), ("Reconcile", "Check totals and balance")],
        "left": ("Accurate Posting", ["Correct claim match", "Supported adjustments", "Balanced totals"]),
        "right": ("Posting Risks", ["Wrong claim", "Unverified adjustment", "Unbalanced batch"]),
        "tip": "Reconcile payment batches and investigate differences promptly.",
        "caption": "Payment posting accuracy supports reliable patient balances and reporting.\n\nReview the remittance, match it to the correct claim, post payments and adjustments according to the documentation, and reconcile the batch.\n\nWhen totals do not match, investigate rather than simply forcing the balance to close.\n\nWhat is your team's payment-posting quality check?\n\n#PaymentPosting #MedicalBilling #DentalBilling #RCM"
    },
    {
        "topic": "Prior Authorization Basics",
        "subtitle": "Track requests, responses and supporting information",
        "steps": [("Check", "Confirm requirement"), ("Prepare", "Gather support"), ("Submit", "Use payer channel"), ("Track", "Record status and response")],
        "left": ("Organized Request", ["Complete information", "Supporting records", "Reference number"]),
        "right": ("Common Oversights", ["Missing records", "No status tracking", "Assuming approval"]),
        "tip": "Track authorization status and limitations; it is not a payment guarantee.",
        "caption": "Prior authorization workflows benefit from careful tracking.\n\nConfirm whether a request is needed, gather supporting information, submit through the appropriate channel, and record the response and any limitations.\n\nAuthorization is not necessarily a guarantee of payment; always follow applicable payer and practice procedures.\n\nHow do you track authorization requests?\n\n#PriorAuthorization #MedicalBilling #DentalBilling #RCM"
    },
    {
        "topic": "Coordinate Benefits",
        "subtitle": "Keep payer order and patient details organized",
        "steps": [("Gather", "Collect plan information"), ("Confirm", "Check payer order"), ("Submit", "Follow coordination rules"), ("Review", "Check remaining balance")],
        "left": ("Helpful Records", ["Both plan details", "Payer responses", "Submission history"]),
        "right": ("Common Issues", ["Incorrect payer order", "Missing response", "Duplicate submission"]),
        "tip": "Follow payer coordination instructions and document the sequence.",
        "caption": "Coordination of benefits requires careful attention to payer order and supporting records.\n\nCollect the relevant plan information, confirm the order according to applicable instructions, submit claims appropriately, and review the responses before determining the remaining balance.\n\nClear documentation helps make coordination easier to follow.\n\nWhat is your team's process for tracking multiple plans?\n\n#CoordinationOfBenefits #MedicalBilling #DentalBilling #RCM"
    },
    {
        "topic": "Document Every Contact",
        "subtitle": "Make billing notes clear and useful",
        "steps": [("Who", "Record contact or portal"), ("When", "Document date"), ("What", "Summarize response"), ("Next", "Set follow-up action")],
        "left": ("Useful Notes", ["Specific outcome", "Reference number", "Next action"]),
        "right": ("Missing Details", ["No date", "No outcome", "No follow-up plan"]),
        "tip": "Write notes so another teammate can continue without guessing.",
        "caption": "Good billing documentation makes work easier to hand off.\n\nRecord who or what you contacted, the date, the response or outcome, any reference details, and the next action needed.\n\nClear notes reduce repeated work and help your team understand the history of an account.\n\nWhat information do you always include in your billing notes?\n\n#BillingWorkflow #MedicalBilling #DentalBilling #RCM"
    },
]

def choose_topic():
    # Use the date to rotate predictably across the topic library.
    day_index = datetime.datetime.now(datetime.timezone.utc).date().toordinal()
    return TOPICS[day_index % len(TOPICS)]

def get_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def wrap_draw(draw, text, font, max_width):
    words = text.split()
    lines, current = [], ""
    for word in words:
        candidate = (current + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines

def draw_text_block(draw, text, x, y, font, fill, max_width, line_gap=8):
    lines = wrap_draw(draw, text, font, max_width)
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += font.size + line_gap
    return y

def create_infographic(data, output_path="billing_diagram.png"):
    theme_index = int(datetime.datetime.now(datetime.timezone.utc).timestamp() // 86400) % len(THEMES)
    theme = THEMES[theme_index]
    img = Image.new("RGB", (WIDTH, HEIGHT), theme["bg"])
    draw = ImageDraw.Draw(img)
    title_font = get_font(64, True)
    subtitle_font = get_font(30)
    section_font = get_font(30, True)
    body_font = get_font(25)
    step_font = get_font(28, True)
    small_font = get_font(22)

    margin = 70
    draw.rounded_rectangle((margin, 45, WIDTH-margin, 195), radius=35, fill=theme["card"])
    draw.text((margin+35, 70), data["topic"], font=title_font, fill=theme["ink"])
    draw.text((margin+38, 150), data["subtitle"], font=subtitle_font, fill=theme["ink"])

    # Four process cards
    gap = 22
    card_w = (WIDTH - 2*margin - 3*gap) // 4
    y1, y2 = 235, 500
    for i, (label, note) in enumerate(data["steps"]):
        x1 = margin + i*(card_w+gap)
        x2 = x1+card_w
        draw.rounded_rectangle((x1, y1, x2, y2), radius=28, fill=theme["card"])
        draw.rounded_rectangle((x1+25, y1+25, x1+95, y1+95), radius=22, fill=theme["accent"])
        draw.text((x1+45, y1+35), str(i+1), font=get_font(36, True), fill=theme["bg"])
        draw_text_block(draw, label, x1+25, y1+125, step_font, theme["ink"], card_w-50)
        draw_text_block(draw, note, x1+25, y1+185, body_font, theme["ink"], card_w-50)
        if i < 3:
            mid_y = (y1+y2)//2
            draw.polygon([(x2+4,mid_y-12),(x2+gap-6,mid_y),(x2+4,mid_y+12)], fill=theme["accent"])

    # comparison panels
    panel_y, panel_h = 540, 300
    panel_gap = 30
    panel_w = (WIDTH-2*margin-panel_gap)//2
    panels = [data["left"], data["right"]]
    for j, (heading, points) in enumerate(panels):
        x1 = margin + j*(panel_w+panel_gap)
        draw.rounded_rectangle((x1, panel_y, x1+panel_w, panel_y+panel_h), radius=28, fill=theme["card"])
        draw.text((x1+30, panel_y+25), heading, font=section_font, fill=theme["ink"])
        yy = panel_y+90
        for point in points:
            draw.rounded_rectangle((x1+30, yy+4, x1+48, yy+22), radius=6, fill=theme["accent"])
            yy = draw_text_block(draw, point, x1+70, yy, body_font, theme["ink"], panel_w-100, 5)+15

    # takeaway and brand footer
    draw.rounded_rectangle((margin, 865, WIDTH-margin, 945), radius=25, fill=theme["accent"])
    draw_text_block(draw, "TAKEAWAY: " + data["tip"], margin+25, 885, small_font, theme["bg"], WIDTH-2*margin-50, 4)
    draw.text((margin, 970), "MUHAMMAD ASIF  |  Medical & Dental Billing Made Simple",
              font=get_font(22, True), fill=theme["ink"])
    img.save(output_path, quality=95)
    print(f"Saved infographic: {output_path}")
    return output_path

def get_person_urn():
    if not LINKEDIN_ACCESS_TOKEN:
        raise RuntimeError("LINKEDIN_ACCESS_TOKEN is missing.")
    response = requests.get(
        "https://api.linkedin.com/v2/userinfo",
        headers={"Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}"},
        timeout=30,
    )
    response.raise_for_status()
    sub = response.json().get("sub")
    if not sub:
        raise ValueError("LinkedIn userinfo response did not contain a subject ID.")
    return f"urn:li:person:{sub}"

def publish_to_linkedin(image_path, post_text):
    person_urn = get_person_urn()
    headers = {
        "Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
        "Linkedin-Version": os.environ.get("LINKEDIN_VERSION") or "202601",
    }
    init_response = requests.post(
        "https://api.linkedin.com/rest/images?action=initializeUpload",
        headers=headers,
        json={"initializeUploadRequest": {"owner": person_urn}},
        timeout=30,
    )
    init_response.raise_for_status()
    init_data = init_response.json().get("value", {})
    upload_url, image_urn = init_data.get("uploadUrl"), init_data.get("image")
    if not upload_url or not image_urn:
        raise ValueError("LinkedIn image upload initialization failed.")

    with open(image_path, "rb") as image_file:
        upload_response = requests.put(
            upload_url,
            headers={"Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}", "Content-Type": "image/png"},
            data=image_file,
            timeout=60,
        )
    upload_response.raise_for_status()

    payload = {
        "author": person_urn,
        "commentary": post_text,
        "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
        "content": {"media": {"title": "Medical and Dental Billing Infographic", "id": image_urn}},
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    post_response = requests.post(
        "https://api.linkedin.com/rest/posts", headers=headers, json=payload, timeout=30
    )
    post_response.raise_for_status()
    print("Successfully published post to LinkedIn.")

def run():
    data = choose_topic()
    print(f"Selected topic: {data['topic']}")
    image_path = create_infographic(data)
    print("\n--- LinkedIn caption ---\n")
    print(data["caption"])
    if DRY_RUN:
        print("\nDRY_RUN=true. Publishing skipped.")
        return
    publish_to_linkedin(image_path, data["caption"])

if __name__ == "__main__":
    run()
