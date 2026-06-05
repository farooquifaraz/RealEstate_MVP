"""
Real Estate GenAI Marketing Hub — v3.0
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Key fixes in v3:
  - Professional marketing copy with structured frameworks
  - Flyer renders via st.components.v1.html() (not st.markdown)
  - WhatsApp: Hook → Features → Urgency → CTA format
  - Instagram: Scroll-stopping hook, storytelling body, strategic hashtags
  - Email: Full HTML formatted with subject line
  - Downloadable flyer as standalone HTML
"""

import streamlit as st
import streamlit.components.v1 as components
import google.generativeai as genai
import os
import json
import re
import base64
import urllib.parse
from dotenv import load_dotenv

# ──────────────────────────────────────────────
# CONFIG
# ──────────────────────────────────────────────

load_dotenv()

APP_TITLE = "Real Estate GenAI Marketing Hub"
APP_ICON = "🏢"
MODEL_PREFERENCE = ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-flash-latest", "gemini-pro"]
IMAGE_MODEL = "models/gemini-2.5-flash-image"
MAX_INPUT_LENGTH = 10_000
MIN_INPUT_LENGTH = 30
IMAGE_WIDTH = 800
IMAGE_HEIGHT = 1200

FALLBACK_FLYER = {
    "headline": "Exclusive Luxury Property",
    "subheadline": "Where Elegance Meets Modern Living",
    "price": "Price on Request",
    "features": [
        {"icon": "🛏️", "text": "Premium Bedrooms with En-suite"},
        {"icon": "📍", "text": "Prime Location"},
        {"icon": "✨", "text": "Luxury Lifestyle Amenities"},
    ],
    "cta_primary": "Book Your Private Viewing",
    "cta_phone": "+971 XX XXX XXXX",
    "agent_name": "Your Luxury Property Advisor",
    "company": "Premium Realty",
}


# ──────────────────────────────────────────────
# PAGE SETUP & CSS
# ──────────────────────────────────────────────

st.set_page_config(page_title=APP_TITLE, page_icon=APP_ICON, layout="wide")

st.markdown(
    """
    <style>
    .stApp { background: linear-gradient(180deg, #0e1117 0%, #1a1d24 100%); }
    .hero-header { text-align: center; padding: 1.5rem 0 0.5rem; }
    .hero-header h1 {
        font-size: 2.4rem;
        background: linear-gradient(90deg, #D4AF37, #FFD700, #D4AF37);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    }
    .hero-header p { color: #888; font-size: 1.05rem; }
    .copy-block {
        background: #1e222a; border: 1px solid #2a2f3a; border-radius: 12px;
        padding: 20px 24px; margin: 10px 0; font-size: 15px; line-height: 1.7;
        color: #e0e0e0; white-space: pre-wrap;
    }
    .copy-label {
        display: inline-block; padding: 3px 12px; border-radius: 20px;
        font-size: 11px; font-weight: 700; letter-spacing: 0.5px; margin-bottom: 10px;
    }
    .label-wa { background: #25D366; color: #000; }
    .label-ig { background: linear-gradient(45deg, #f09433, #e6683c, #dc2743, #cc2366, #bc1888); color: #fff; }
    .label-email { background: #4285F4; color: #fff; }
    .stTabs [data-baseweb="tab-panel"] { padding-top: 1rem; }
    div[data-testid="stAlert"] { border-radius: 10px; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Header ──
st.markdown(
    f"""
    <div class="hero-header">
        <h1>{APP_ICON} {APP_TITLE}</h1>
        <p>Paste any property brief → get <b>professional campaigns + digital flyer</b> in one click.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.divider()


# ──────────────────────────────────────────────
# HELPER FUNCTIONS
# ──────────────────────────────────────────────


def select_best_model() -> str:
    available = {
        m.name for m in genai.list_models()
        if "generateContent" in m.supported_generation_methods
    }
    for preferred in MODEL_PREFERENCE:
        for name in available:
            if preferred in name:
                return name
    return next(iter(available), "")


def generate_flyer_image(image_prompt: str) -> str | None:
    """
    Generate a real property image via Gemini's image model.
    Returns a base64 data URI (embeddable in HTML) or None on failure.
    """
    try:
        img_model = genai.GenerativeModel(IMAGE_MODEL)
        resp = img_model.generate_content(
            "Generate a photorealistic real estate marketing photograph, "
            "vertical composition, no text, no watermark, no logo. "
            f"Scene: {image_prompt}"
        )
        for cand in resp.candidates:
            for part in cand.content.parts:
                inline = getattr(part, "inline_data", None)
                if inline and inline.data:
                    b64 = base64.b64encode(inline.data).decode("ascii")
                    return f"data:{inline.mime_type};base64,{b64}"
    except Exception:
        return None
    return None


def build_prompt(raw_data: str) -> str:
    """
    Professional marketing prompt with strict formatting rules.
    Each channel gets a specific framework and structure.
    """
    return f"""You are a senior luxury real estate marketing director in Dubai with 15+ years of experience.
You create campaigns that SELL properties — not just describe them.

Given the property data below, return ONLY a valid JSON object (no markdown fences, no commentary) with these keys:

{{
  "whatsapp": {{
    "broadcast": "The full WhatsApp broadcast message (see rules below)",
    "status_text": "A 1-line WhatsApp status/story text with 1-2 emojis (max 140 chars)"
  }},

  "instagram": {{
    "caption": "The full Instagram caption (see rules below)",
    "reels_hook": "A 1-line scroll-stopping hook for a Reels video (max 80 chars)",
    "story_cta": "A 1-line Instagram Story poll/CTA text (max 100 chars)"
  }},

  "email": {{
    "subject": "Email subject line — create urgency, max 60 chars",
    "preview": "Email preview text shown in inbox, max 90 chars",
    "body": "Full HTML email body (see rules below)"
  }},

  "flyer": {{
    "headline": "4-6 word luxury property title (power words only)",
    "subheadline": "1-line elegant descriptor, max 50 chars",
    "price": "Exact price from data, formatted (e.g., AED 16,500,000) or 'Price on Request'",
    "features": [
      {{"icon": "emoji", "text": "Feature 1 — max 30 chars"}},
      {{"icon": "emoji", "text": "Feature 2 — max 30 chars"}},
      {{"icon": "emoji", "text": "Feature 3 — max 30 chars"}},
      {{"icon": "emoji", "text": "Feature 4 — max 30 chars"}}
    ],
    "cta_primary": "Main call-to-action button text, max 25 chars",
    "cta_phone": "Phone number from data or +971 XX XXX XXXX",
    "agent_name": "Agent name if in data, else 'Your Property Advisor'",
    "company": "Company name if in data, else 'Premium Realty'"
  }},

  "image_prompt": "1-sentence ultra-detailed photorealistic prompt for property exterior. Include: architecture style, materials, lighting (golden hour), landscaping, sky, camera angle."
}}

═══ WHATSAPP RULES (broadcast field) ═══
Structure it EXACTLY like this:
Line 1: 🏆 EXCLUSIVE | [Property Type] | [Location] (attention-grabbing header)
Line 2: (empty line)
Line 3-4: 2-line emotional hook — make them FEEL the lifestyle
Line 5: (empty line)
Line 6: 💰 [Price]
Line 7: (empty line)
Line 8-11: Key specs with emojis (🛏️ Beds | 📐 Size | 📍 Location | 🏗️ Developer)
Line 12: (empty line)
Line 13-15: 3 bullet highlights with ✅ emoji
Line 16: (empty line)
Line 17: ⚡ Urgency line (e.g., "Only 3 units left" or "Pre-launch pricing ends soon")
Line 18: (empty line)
Line 19: 📞 CTA with phone/action
Line 20: 🔗 "Reply YES for full brochure"
- Total: 400-500 characters max
- Use line breaks (\\n) between sections for clean formatting
- Every emoji must serve a purpose — no random decoration

═══ INSTAGRAM RULES (caption field) ═══
Structure it EXACTLY like this:
Line 1: Scroll-stopping first line in CAPS or with ✨ emoji (this shows before "...more")
Line 2: (empty line)  
Line 3-5: 3-line storytelling paragraph — paint the lifestyle picture
Line 6: (empty line)
Line 7-10: Property highlights as clean lines with emojis:
  📍 Location
  🏠 Type & Size  
  💎 Standout feature
  💰 Starting price
Line 11: (empty line)
Line 12: Strong CTA (e.g., "DM 'INFO' for exclusive details 📩")
Line 13: (empty line)
Line 14: 8-12 strategic hashtags in this order:
  - 2 location hashtags (#DubaiRealEstate #PalmJumeirah)
  - 2 property type (#LuxuryVilla #Penthouse)
  - 2 lifestyle (#DubaiLuxury #DreamHome)
  - 2 market hashtags (#PropertyInvestment #OffPlan)
  - 2 trending (#DubaiLife #UAE2025)

═══ EMAIL RULES (body field) ═══
Use proper HTML with inline styles. Structure:
1. Personal greeting: "Dear Discerning Investor,"
2. Opening hook paragraph (2-3 lines, create desire)
3. Property highlights section with clean formatting:
   - Use <br> for line breaks
   - Use <b> for key details
   - Use a subtle divider between sections
4. 3-4 key features as formatted lines (not bullet points, use — dash style)
5. Urgency paragraph (limited availability, market timing)
6. Clear CTA: "Schedule Your Private Viewing" with contact details
7. Professional signature block
- Tone: authoritative yet warm, exclusive yet inviting
- Length: 200-300 words

═══ PROPERTY DATA ═══
{raw_data}
"""


def parse_ai_response(text: str) -> dict | None:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
    return None


def build_flyer_html(flyer: dict, image_url: str, standalone: bool = False) -> str:
    """
    Generate a premium HTML flyer.
    standalone=True wraps it in a full HTML page for download.
    """
    features = flyer.get("features", FALLBACK_FLYER["features"])
    headline = flyer.get("headline", FALLBACK_FLYER["headline"])
    subheadline = flyer.get("subheadline", FALLBACK_FLYER["subheadline"])
    price = flyer.get("price", FALLBACK_FLYER["price"])
    cta_primary = flyer.get("cta_primary", FALLBACK_FLYER["cta_primary"])
    cta_phone = flyer.get("cta_phone", FALLBACK_FLYER["cta_phone"])
    agent_name = flyer.get("agent_name", FALLBACK_FLYER["agent_name"])
    company = flyer.get("company", FALLBACK_FLYER["company"])

    # Build feature rows
    features_html = ""
    for f in features[:4]:
        icon = f.get("icon", "✦") if isinstance(f, dict) else "✦"
        text = f.get("text", str(f)) if isinstance(f, dict) else str(f)
        features_html += f"""
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px;">
            <span style="font-size:18px;width:28px;text-align:center;">{icon}</span>
            <span style="font-size:13px;color:#fff;letter-spacing:0.3px;">{text}</span>
        </div>"""

    card_html = f"""
    <div id="flyer-card" style="
        position:relative; width:420px; height:680px; margin:0 auto;
        font-family:'Helvetica Neue',Arial,sans-serif;
        border-radius:16px; overflow:hidden;
        box-shadow:0 16px 48px rgba(0,0,0,0.5);
        background:#0a0a0a;">

        <!-- Background Image -->
        <img src="{image_url}"
             onerror="this.style.display='none'; document.getElementById('fallback-bg').style.display='block';"
             style="position:absolute;top:0;left:0;width:100%;height:100%;object-fit:cover;opacity:0.45;"
             alt="" loading="lazy">
        <div id="fallback-bg" style="display:none;position:absolute;top:0;left:0;width:100%;height:100%;
             background:linear-gradient(135deg,#1a1a2e 0%,#16213e 50%,#0f3460 100%);"></div>

        <!-- Dark Gradient Overlays -->
        <div style="position:absolute;top:0;left:0;right:0;height:50%;
                    background:linear-gradient(to bottom,rgba(0,0,0,0.7),transparent);"></div>
        <div style="position:absolute;bottom:0;left:0;right:0;height:60%;
                    background:linear-gradient(to top,rgba(0,0,0,0.95),transparent);"></div>

        <!-- Top: Badge + Headline -->
        <div style="position:absolute;top:0;left:0;right:0;padding:24px 28px;z-index:2;">
            <!-- Badge -->
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:16px;">
                <div style="background:#D4AF37;color:#000;padding:4px 14px;border-radius:20px;
                            font-size:10px;font-weight:800;letter-spacing:1.5px;">EXCLUSIVE LISTING</div>
                <div style="background:rgba(255,255,255,0.15);color:#fff;padding:4px 12px;border-radius:20px;
                            font-size:10px;font-weight:600;letter-spacing:0.5px;backdrop-filter:blur(4px);">
                    {company}</div>
            </div>
            <!-- Headline -->
            <h1 style="margin:0;font-size:28px;font-weight:800;color:#fff;line-height:1.15;
                       text-shadow:0 2px 8px rgba(0,0,0,0.6);letter-spacing:-0.5px;">
                {headline}</h1>
            <p style="margin:8px 0 0;font-size:14px;color:rgba(255,255,255,0.75);
                      font-weight:400;letter-spacing:0.3px;">{subheadline}</p>
            <!-- Price -->
            <div style="margin-top:16px;display:inline-block;
                        background:rgba(212,175,55,0.15);border:1px solid rgba(212,175,55,0.4);
                        border-radius:8px;padding:8px 18px;">
                <span style="font-size:22px;font-weight:800;color:#D4AF37;
                             letter-spacing:-0.3px;">{price}</span>
            </div>
        </div>

        <!-- Middle: Features -->
        <div style="position:absolute;top:340px;left:28px;right:28px;z-index:2;">
            <div style="font-size:10px;color:rgba(255,255,255,0.5);font-weight:700;
                        letter-spacing:2px;margin-bottom:12px;">KEY HIGHLIGHTS</div>
            {features_html}
        </div>

        <!-- Bottom: CTA -->
        <div style="position:absolute;bottom:0;left:0;right:0;padding:20px 28px 24px;z-index:2;
                    background:linear-gradient(to top,rgba(0,0,0,0.95) 60%,transparent);">
            <!-- CTA Button -->
            <div style="background:linear-gradient(135deg,#D4AF37,#F5D060);color:#000;
                        padding:14px 20px;border-radius:10px;text-align:center;
                        font-size:14px;font-weight:800;letter-spacing:0.5px;
                        cursor:pointer;margin-bottom:12px;
                        box-shadow:0 4px 16px rgba(212,175,55,0.3);">
                {cta_primary}
            </div>
            <!-- Contact Row -->
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <div>
                    <div style="font-size:12px;color:#fff;font-weight:600;">{agent_name}</div>
                    <div style="font-size:11px;color:rgba(255,255,255,0.6);">{cta_phone}</div>
                </div>
                <div style="font-size:9px;color:rgba(255,255,255,0.35);text-align:right;
                            letter-spacing:0.5px;">
                    SCAN FOR<br>BROCHURE
                </div>
            </div>
        </div>
    </div>
    """

    if standalone:
        return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{headline} — Property Flyer</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{ display:flex; justify-content:center; align-items:center;
         min-height:100vh; background:#0a0a0a; padding:20px; }}
</style></head>
<body>{card_html}</body></html>"""
    else:
        # For Streamlit iframe: center the card and set bg
        return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{ display:flex; justify-content:center; background:transparent; padding:8px 0; }}
</style></head>
<body>{card_html}</body></html>"""


# ──────────────────────────────────────────────
# INPUT SECTION
# ──────────────────────────────────────────────

with st.container():
    raw_data = st.text_area(
        "📋 Paste the raw project / property brief:",
        height=180,
        max_chars=MAX_INPUT_LENGTH,
        placeholder=(
            "Example: 5BR Villa at The Oasis by Emaar, Dubailand. "
            "AED 16,500,000. 8,500 sqft BUA on 12,000 sqft plot. "
            "Private pool, rooftop terrace, smart home, Italian marble, "
            "Miele kitchen, landscaped garden. 5 min to Global Village. "
            "Handover Q4 2026. Agent: Ahmed, +971 50 123 4567, Luxe Properties."
        ),
    )

    col_btn, col_info = st.columns([1, 3])
    with col_btn:
        generate = st.button("🚀 Generate Campaign", type="primary", use_container_width=True)
    with col_info:
        st.caption(f"Min {MIN_INPUT_LENGTH} chars · Max {MAX_INPUT_LENGTH:,} chars · Powered by Google Gemini")


# ──────────────────────────────────────────────
# GENERATION
# ──────────────────────────────────────────────

if generate:
    gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not gemini_api_key:
        st.error("🔑 **Missing API key.** Add `GEMINI_API_KEY` to your `.env` file and restart.")
        st.stop()
    if not raw_data or len(raw_data.strip()) < MIN_INPUT_LENGTH:
        st.warning(f"Please provide at least {MIN_INPUT_LENGTH} characters of property information.")
        st.stop()

    with st.spinner("🧠 Crafting your campaign + generating a real AI image — this takes ~30 seconds…"):
        try:
            genai.configure(api_key=gemini_api_key)
            model_name = select_best_model()
            if not model_name:
                st.error("No compatible Gemini models found.")
                st.stop()

            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                build_prompt(raw_data.strip()),
                generation_config=genai.GenerationConfig(temperature=0.7),
            )

            data = parse_ai_response(response.text)
            if data is None:
                st.error("AI returned an unexpected format. Try again.")
                with st.expander("Debug: Raw AI output"):
                    st.code(response.text[:2000], language="text")
                st.stop()

            st.session_state["result"] = data
            st.session_state["model_used"] = model_name

            # ── Generate a REAL property image via Gemini ──
            img_prompt = data.get(
                "image_prompt",
                "Luxurious modern villa in Dubai at golden hour, photorealistic",
            )
            st.session_state["image_uri"] = generate_flyer_image(img_prompt)

        except Exception as exc:
            st.error(f"**API Error:** {exc}")
            st.stop()


# ──────────────────────────────────────────────
# DISPLAY RESULTS
# ──────────────────────────────────────────────

if "result" in st.session_state:
    data = st.session_state["result"]
    flyer = data.get("flyer", FALLBACK_FLYER)
    wa_data = data.get("whatsapp", {})
    ig_data = data.get("instagram", {})
    email_data = data.get("email", {})

    st.success(f"✅ Campaign ready — generated with `{st.session_state.get('model_used', 'Gemini')}`")

    col_copy, col_flyer = st.columns([2, 1.5], gap="large")

    # ══════════════════════════════════════════
    # LEFT COLUMN: Marketing Copy
    # ══════════════════════════════════════════
    with col_copy:
        st.markdown("### 📝 Professional Marketing Copy")

        tab_wa, tab_ig, tab_email = st.tabs(["📱 WhatsApp", "📸 Instagram", "📧 Email"])

        # ── WhatsApp Tab ──
        with tab_wa:
            wa_broadcast = wa_data.get("broadcast", wa_data) if isinstance(wa_data, dict) else str(wa_data)
            wa_status = wa_data.get("status_text", "") if isinstance(wa_data, dict) else ""

            st.markdown('<span class="copy-label label-wa">WHATSAPP BROADCAST</span>', unsafe_allow_html=True)
            st.markdown(f'<div class="copy-block">{wa_broadcast}</div>', unsafe_allow_html=True)

            # Copy + Share buttons
            c1, c2 = st.columns(2)
            with c1:
                encoded_wa = urllib.parse.quote(wa_broadcast if isinstance(wa_broadcast, str) else "")
                st.markdown(f"[📤 Open in WhatsApp Web](https://wa.me/?text={encoded_wa})")
            with c2:
                st.code(wa_broadcast, language="text")

            if wa_status:
                st.markdown("---")
                st.markdown('<span class="copy-label label-wa">WHATSAPP STATUS</span>', unsafe_allow_html=True)
                st.markdown(f'<div class="copy-block">{wa_status}</div>', unsafe_allow_html=True)

        # ── Instagram Tab ──
        with tab_ig:
            ig_caption = ig_data.get("caption", ig_data) if isinstance(ig_data, dict) else str(ig_data)
            ig_reels = ig_data.get("reels_hook", "") if isinstance(ig_data, dict) else ""
            ig_story = ig_data.get("story_cta", "") if isinstance(ig_data, dict) else ""

            st.markdown('<span class="copy-label label-ig">INSTAGRAM CAPTION</span>', unsafe_allow_html=True)
            st.markdown(f'<div class="copy-block">{ig_caption}</div>', unsafe_allow_html=True)
            st.code(ig_caption, language="text")

            if ig_reels or ig_story:
                st.markdown("---")
                r1, r2 = st.columns(2)
                with r1:
                    if ig_reels:
                        st.markdown("**🎬 Reels Hook:**")
                        st.info(ig_reels)
                with r2:
                    if ig_story:
                        st.markdown("**📊 Story CTA:**")
                        st.info(ig_story)

        # ── Email Tab ──
        with tab_email:
            email_subject = email_data.get("subject", "Luxury Property Opportunity") if isinstance(email_data, dict) else "Luxury Property"
            email_preview = email_data.get("preview", "") if isinstance(email_data, dict) else ""
            email_body = email_data.get("body", email_data) if isinstance(email_data, dict) else str(email_data)

            st.markdown('<span class="copy-label label-email">EMAIL CAMPAIGN</span>', unsafe_allow_html=True)

            st.markdown(f"**Subject:** `{email_subject}`")
            if email_preview:
                st.markdown(f"**Preview text:** _{email_preview}_")
            st.markdown("---")

            # Render HTML email body in iframe for proper formatting
            email_html_page = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
            <style>body{{font-family:Georgia,serif;font-size:15px;line-height:1.8;color:#222;
            padding:24px;max-width:600px;margin:0 auto;background:#fafafa;border-radius:8px;}}</style>
            </head><body>{email_body}</body></html>"""
            components.html(email_html_page, height=500, scrolling=True)

    # ══════════════════════════════════════════
    # RIGHT COLUMN: Flyer
    # ══════════════════════════════════════════
    with col_flyer:
        st.markdown("### 🎨 Digital Flyer")

        image_prompt = data.get("image_prompt", "Luxurious modern villa Dubai, golden hour, photorealistic")
        # Real AI image generated by Gemini (base64 data URI). Empty string -> flyer's
        # onerror handler falls back to the gradient background.
        image_url = st.session_state.get("image_uri") or ""
        if not image_url:
            st.caption("⚠️ Image generation unavailable — showing gradient background.")

        # ── RENDER FLYER IN IFRAME (this is the fix!) ──
        flyer_html = build_flyer_html(flyer, image_url, standalone=False)
        components.html(flyer_html, height=710, scrolling=False)

        # ── Download Button ──
        downloadable = build_flyer_html(flyer, image_url, standalone=True)
        st.download_button(
            label="⬇️  Download Flyer (HTML)",
            data=downloadable,
            file_name="property_flyer.html",
            mime="text/html",
            use_container_width=True,
        )

        # ── Flyer Details ──
        with st.expander("🖼️ Flyer Details"):
            st.markdown(f"**Headline:** {flyer.get('headline', '—')}")
            st.markdown(f"**Price:** {flyer.get('price', '—')}")
            st.markdown(f"**Agent:** {flyer.get('agent_name', '—')}")
            st.markdown(f"**Company:** {flyer.get('company', '—')}")
            st.caption(f"Image prompt: _{image_prompt}_")

    # ── Raw JSON (debug) ──
    with st.expander("🔍 View raw AI response (JSON)"):
        st.json(data)