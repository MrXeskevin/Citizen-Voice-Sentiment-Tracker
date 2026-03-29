"""
Main Streamlit Application

This one file serves two completely different personas:
1. The Citizen Persona: Submits voice feedback.
2. The District Officer Persona: Reviews the dashboard data.

We separate these views using a sidebar radio button.
"""

import streamlit as st
import pandas as pd
import datetime
from dotenv import load_dotenv

# Import our custom modules
from database.db import init_db, get_all_feedback, get_high_urgency_unreviewed, mark_as_reviewed
from pipeline.pipeline_runner import run_pipeline
from pipeline.transcriber import get_supported_languages
from dashboard.charts import render_sentiment_trend, render_category_pie, render_urgency_bar, render_high_urgency_table

# -------------------------------------------------------------
# App Initialization & CSS
# -------------------------------------------------------------

# Load environment variables (API keys)
load_dotenv()

# Initialize the database (creates tables if they don't exist)
init_db()

# Apply custom CSS to match the dark theme requirement and style buttons
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=Source+Serif+4:ital,wght@0,300;0,400;0,600;1,300;1,400&display=swap');

:root {
    --cvst-black:       #0A0F0D;
    --cvst-deep:        #111A14;
    --cvst-forest:      #1B4332;
    --cvst-green:       #2D6A4F;
    --cvst-leaf:        #40916C;
    --cvst-mint:        #74C69D;
    --cvst-gold:        #D4A017;
    --cvst-amber:       #F4A261;
    --cvst-cream:       #FFF8E7;
    --cvst-muted:       #94A3B8;
    --cvst-red:         #E63946;
    --cvst-glass:       rgba(45, 106, 79, 0.12);
}

/* Global Fonts */
html, body, [class*="css"]  {
    font-family: 'Source Serif 4', serif;
    font-size: 15px;
    line-height: 1.7;
}

h1, h2, h3, h4, h5, h6, [class*="stTabs"], .st-radio, .sidebar-content {
    font-family: 'Outfit', sans-serif !important;
}

/* Background & Body Texture */
.stApp {
    background-color: var(--cvst-black) !important;
    background-image: 
        radial-gradient(at 0% 0%, rgba(27,67,50,0.4) 0%, #0A0F0D 60%),
        linear-gradient(45deg, rgba(255,255,255,0.015) 1px, transparent 1px) !important;
    background-size: 100% 100%, 40px 40px !important;
    background-repeat: no-repeat, repeat !important;
    background-attachment: fixed !important;
    color: var(--cvst-cream) !important;
}

/* Sidebar styling */
[data-testid="stSidebar"] {
    background-color: var(--cvst-deep) !important;
    border-right: none !important; /* Remove Streamlit's default border */
    border-left: 3px solid var(--cvst-gold) !important;
    min-width: 310px !important;
    max-width: 310px !important;
}
[data-testid="stSidebar"] * {
    color: var(--cvst-cream) !important;
}

/* Buttons */
.stButton > button {
    background: linear-gradient(135deg, var(--cvst-green), var(--cvst-leaf)) !important;
    color: white !important;
    font-family: 'Outfit', sans-serif !important;
    font-weight: 700 !important;
    letter-spacing: 0.04em !important;
    border: none !important;
    border-radius: 8px !important;
    padding: 14px 28px !important;
    box-shadow: 0 4px 20px rgba(45,106,79,0.4) !important;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
    position: relative;
    overflow: hidden;
}
.stButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 24px rgba(45,106,79,0.6) !important;
    background: linear-gradient(135deg, var(--cvst-leaf), #52B788) !important;
    color: white !important;
}

/* .cvst-card (Reusable Class for metrics/boxes) */
.cvst-card {
    background: var(--cvst-glass) !important;
    backdrop-filter: blur(12px) !important;
    -webkit-backdrop-filter: blur(12px) !important;
    border: 1px solid rgba(116,198,157,0.2) !important;
    border-radius: 16px !important;
    padding: 24px !important;
    box-shadow: 0 8px 32px rgba(0,0,0,0.3), inset 0 1px 0 rgba(255,255,255,0.05) !important;
    transition: transform 0.3s ease, box-shadow 0.3s ease !important;
}
.cvst-card:hover {
    transform: translateY(-4px) !important;
    box-shadow: 0 12px 40px rgba(0,0,0,0.4), inset 0 1px 0 rgba(255,255,255,0.05) !important;
}

/* Tabs */
[data-testid="stTabs"] button[role="tab"] {
    background-color: transparent !important;
    color: var(--cvst-muted) !important;
    border-bottom: 2px solid transparent !important;
    font-family: 'Outfit', sans-serif !important;
    padding-bottom: 8px !important;
    transition: all 0.2s ease !important;
}
[data-testid="stTabs"] button[role="tab"]:hover {
    color: var(--cvst-mint) !important;
    border-bottom-color: var(--cvst-leaf) !important;
}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
    background-color: var(--cvst-green) !important;
    color: white !important;
    font-weight: 700 !important;
    border-radius: 6px 6px 0 0 !important;
    border-bottom: 2px solid var(--cvst-gold) !important;
}

/* Input Fields */
.stTextInput > div > div > input, 
.stSelectbox > div > div > div {
    background-color: rgba(27,67,50,0.3) !important;
    border: 1px solid rgba(116,198,157,0.3) !important;
    color: var(--cvst-cream) !important;
    border-radius: 8px !important;
    transition: all 0.2s ease;
}
.stTextInput > div > div > input:focus,
.stSelectbox > div > div > div:focus-within {
    border-color: var(--cvst-gold) !important;
    box-shadow: 0 0 0 3px rgba(212,160,23,0.15) !important;
}

/* Radio Buttons */
.stRadio label {
    font-family: 'Outfit', sans-serif !important;
}
.stRadio div[role="radiogroup"] > label > div:first-child {
    background-color: transparent !important;
    border-color: rgba(116,198,157,0.4) !important;
}
.stRadio div[role="radiogroup"] > label[data-checked="true"] > div:first-child {
    background-color: var(--cvst-green) !important;
    border-color: var(--cvst-gold) !important;
}

/* Metrics - Wrapping existing st.metric */
[data-testid="stMetricValue"] {
    font-size: 2rem !important;
    font-weight: 800 !important;
    color: var(--cvst-gold) !important;
    font-family: 'Outfit', sans-serif !important;
}
[data-testid="stMetricLabel"] {
    font-size: 0.75rem !important;
    letter-spacing: 0.1em !important;
    text-transform: uppercase !important;
    color: var(--cvst-muted) !important;
    font-family: 'Outfit', sans-serif !important;
}

/* Scrollbar */
::-webkit-scrollbar {
    width: 6px;
    background: transparent;
}
::-webkit-scrollbar-track {
    background: transparent;
}
::-webkit-scrollbar-thumb {
    background: var(--cvst-leaf);
    border-radius: 3px;
}
::-webkit-scrollbar-thumb:hover {
    background: var(--cvst-mint);
}

/* ANIMATIONS */
@keyframes fadeSlideUp {
    from { opacity: 0; transform: translateY(20px); }
    to   { opacity: 1; transform: translateY(0); }
}
@-webkit-keyframes fadeSlideUp {
    from { opacity: 0; transform: translateY(20px); }
    to   { opacity: 1; transform: translateY(0); }
}

@keyframes fadeIn {
    from { opacity: 0; }
    to   { opacity: 1; }
}
@-webkit-keyframes fadeIn {
    from { opacity: 0; }
    to   { opacity: 1; }
}

@keyframes pulseGlow {
    0%, 100% { box-shadow: 0 0 0 0 rgba(212,160,23,0.4); }
    50%      { box-shadow: 0 0 0 12px rgba(212,160,23,0); }
}
@-webkit-keyframes pulseGlow {
    0%, 100% { box-shadow: 0 0 0 0 rgba(212,160,23,0.4); }
    50%      { box-shadow: 0 0 0 12px rgba(212,160,23,0); }
}

@keyframes shimmer {
    0%   { background-position: -200% center; }
    100% { background-position: 200% center; }
}
@-webkit-keyframes shimmer {
    0%   { background-position: -200% center; }
    100% { background-position: 200% center; }
}

@keyframes waveBar {
    0%, 100% { transform: scaleY(0.3); }
    50%      { transform: scaleY(1.0); }
}
@-webkit-keyframes waveBar {
    0%, 100% { transform: scaleY(0.3); }
    50%      { transform: scaleY(1.0); }
}

@keyframes rotateSlow {
    from { transform: rotate(0deg); }
    to   { transform: rotate(360deg); }
}
@-webkit-keyframes rotateSlow {
    from { transform: rotate(0deg); }
    to   { transform: rotate(360deg); }
}

@keyframes alertPulse {
    0%, 100% { background-color: rgba(230,57,70,0.08); }
    50%      { background-color: rgba(230,57,70,0.18); }
}
@-webkit-keyframes alertPulse {
    0%, 100% { background-color: rgba(230,57,70,0.08); }
    50%      { background-color: rgba(230,57,70,0.18); }
}

/* Apply staggered fade slide up */
.main-content-area {
    animation: fadeSlideUp 0.6s ease forwards;
}

[data-testid="metric-container"]:nth-child(1) { animation-delay: 0.1s; }
[data-testid="metric-container"]:nth-child(2) { animation-delay: 0.2s; }
[data-testid="metric-container"]:nth-child(3) { animation-delay: 0.3s; }
[data-testid="metric-container"] {
    animation: fadeSlideUp 0.6s ease forwards;
    opacity: 0;
    /* Wrap st.metric in cvst-card styling */
    background: var(--cvst-glass) !important;
    backdrop-filter: blur(12px) !important;
    -webkit-backdrop-filter: blur(12px) !important;
    border: 1px solid rgba(116,198,157,0.2) !important;
    border-radius: 16px !important;
    padding: 24px !important;
}
</style>
""", unsafe_allow_html=True)

# -------------------------------------------------------------
# Sidebar Navigation
# -------------------------------------------------------------
# -------------------------------------------------------------
with st.sidebar:
    st.markdown("## CVST")
    st.markdown("**Citizen Voice Sentiment Tracker — Uganda**")
    
    # This radio button dictates what the entire rest of the screen shows!
    page = st.radio('View:', ['Submit Feedback', 'Policy Dashboard'])
    
    st.divider()
    
    # Global input settings for the user
    st.markdown("### Submission Settings")
    supported_languages = get_supported_languages()
    lang_names = list(supported_languages.keys())
    
    selected_lang_name = st.selectbox("Select your language", lang_names, label_visibility="hidden")
    selected_lang_code = supported_languages[selected_lang_name]

    # Inject the HTML language flag grid above the selectbox (visually)
    # Note: Streamlit executes top-to-bottom, so to make it appear above,
    # we render the HTML first. The currently selected language is known from `selected_lang_name`.
    # Let's map languages to their colors and abbreviation
    
    st.markdown(f"""
<div style="display: grid; grid-template-columns: repeat(7, 1fr); gap: 6px; margin-bottom: 16px;">
    <div style="width: 38px; height: 38px; border-radius: 8px; background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.15); display: flex; flex-direction: column; align-items: center; justify-content: center; transition: all 0.2s ease; cursor: pointer;">
        <span style="font-family: 'Outfit', sans-serif; font-size: 14px; font-weight: 600; color: var(--cvst-cream); line-height: 1;">LG</span>
        <div style="width: 4px; height: 4px; border-radius: 50%; background: #2D6A4F; margin-top: 4px;"></div>
    </div>
    <div style="width: 38px; height: 38px; border-radius: 8px; background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.15); display: flex; flex-direction: column; align-items: center; justify-content: center; transition: all 0.2s ease; cursor: pointer;">
        <span style="font-family: 'Outfit', sans-serif; font-size: 14px; font-weight: 600; color: var(--cvst-cream); line-height: 1;">NY</span>
        <div style="width: 4px; height: 4px; border-radius: 50%; background: #8B5CF6; margin-top: 4px;"></div>
    </div>
    <div style="width: 38px; height: 38px; border-radius: 8px; background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.15); display: flex; flex-direction: column; align-items: center; justify-content: center; transition: all 0.2s ease; cursor: pointer;">
        <span style="font-family: 'Outfit', sans-serif; font-size: 14px; font-weight: 600; color: var(--cvst-cream); line-height: 1;">AC</span>
        <div style="width: 4px; height: 4px; border-radius: 50%; background: #F59E0B; margin-top: 4px;"></div>
    </div>
    <div style="width: 38px; height: 38px; border-radius: 8px; background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.15); display: flex; flex-direction: column; align-items: center; justify-content: center; transition: all 0.2s ease; cursor: pointer;">
        <span style="font-family: 'Outfit', sans-serif; font-size: 14px; font-weight: 600; color: var(--cvst-cream); line-height: 1;">TE</span>
        <div style="width: 4px; height: 4px; border-radius: 50%; background: #10B981; margin-top: 4px;"></div>
    </div>
    <div style="width: 38px; height: 38px; border-radius: 8px; background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.15); display: flex; flex-direction: column; align-items: center; justify-content: center; transition: all 0.2s ease; cursor: pointer;">
        <span style="font-family: 'Outfit', sans-serif; font-size: 14px; font-weight: 600; color: var(--cvst-cream); line-height: 1;">LB</span>
        <div style="width: 4px; height: 4px; border-radius: 50%; background: #3B82F6; margin-top: 4px;"></div>
    </div>
    <div style="width: 38px; height: 38px; border-radius: 8px; background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.15); display: flex; flex-direction: column; align-items: center; justify-content: center; transition: all 0.2s ease; cursor: pointer;">
        <span style="font-family: 'Outfit', sans-serif; font-size: 14px; font-weight: 600; color: var(--cvst-cream); line-height: 1;">LS</span>
        <div style="width: 4px; height: 4px; border-radius: 50%; background: #EC4899; margin-top: 4px;"></div>
    </div>
    <div style="width: 38px; height: 38px; border-radius: 8px; background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.15); display: flex; flex-direction: column; align-items: center; justify-content: center; transition: all 0.2s ease; cursor: pointer;">
        <span style="font-family: 'Outfit', sans-serif; font-size: 14px; font-weight: 600; color: var(--cvst-cream); line-height: 1;">EN</span>
        <div style="width: 4px; height: 4px; border-radius: 50%; background: #6B7280; margin-top: 4px;"></div>
    </div>
</div>
<div style="text-align: center; font-family: 'Outfit', sans-serif; font-size: 13px; color: var(--cvst-muted); margin-bottom: 16px;">
    Speaking in {selected_lang_name}
</div>
""", unsafe_allow_html=True)
    
    st.markdown("""
<div style="display: flex; align-items: center; gap: 8px; margin-bottom: -24px; z-index: 10; position: relative; padding-left: 12px; pointer-events: none;">
<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--cvst-muted)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle></svg>
""", unsafe_allow_html=True)
    location_input = st.text_input("Location", label_visibility="hidden", placeholder="e.g. Wakiso, Mbarara, Gulu...")


# -------------------------------------------------------------
# Persona 1: The Citizen (Submit Feedback View)
# -------------------------------------------------------------






if page == 'Submit Feedback':
    st.markdown("""
<div style="background: linear-gradient(to right, #1B4332, transparent), url('data:image/svg+xml;utf8,%3Csvg width=%2220%22 height=%2220%22 xmlns=%22http://www.w3.org/2000/svg%22%3E%3Ccircle cx=%222%22 cy=%222%22 r=%221%22 fill=%22%23D4A017%22 opacity=%220.2%22/%3E%3C/svg%3E'); min-height: 180px; padding: 40px 48px; display: flex; align-items: center; gap: 24px; flex-wrap: wrap; box-sizing: border-box; border-radius: 16px; margin-bottom: 24px;">
<div style="flex-shrink: 0; width: 64px; height: 64px; border-radius: 50%; display: flex; justify-content: center; align-items: center; background: linear-gradient(135deg, var(--cvst-gold), var(--cvst-amber)); animation: pulseGlow 2s infinite;">
<svg width="32" height="32" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
<path d="M12 2C10.3431 2 9 3.34315 9 5V11C9 12.6569 10.3431 14 12 14C13.6569 14 15 12.6569 15 11V5C15 3.34315 13.6569 2 12 2Z" fill="#111A14"/>
<path d="M19 10V11C19 14.866 15.866 18 12 18C8.13401 18 5 14.866 5 11V10" stroke="#111A14" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M12 18V22M8 22H16" stroke="#111A14" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
</div>
<div>
<div style="font-family: 'Outfit', sans-serif; font-size: 2.8rem; font-weight: 800; color: var(--cvst-cream); text-shadow: 0 2px 20px rgba(0,0,0,0.5); line-height: 1.2;">Speak Your Experience</div>
<div style="font-family: 'Source Serif 4', serif; font-size: 1rem; font-style: italic; color: var(--cvst-mint); margin-top: 4px;">Your voice reaches district officials — in your language, in your words.</div>
<div style="display: flex; gap: 2px; margin-top: 16px;">
<div style="width: 4px; height: 16px; background: linear-gradient(to top, var(--cvst-green), var(--cvst-gold)); animation: waveBar 0.8s infinite ease-in-out; animation-delay: 0s;"></div>
<div style="width: 4px; height: 16px; background: linear-gradient(to top, var(--cvst-green), var(--cvst-gold)); animation: waveBar 1.1s infinite ease-in-out; animation-delay: 0.1s;"></div>
<div style="width: 4px; height: 16px; background: linear-gradient(to top, var(--cvst-green), var(--cvst-gold)); animation: waveBar 0.8s infinite ease-in-out; animation-delay: 0.2s;"></div>
<div style="width: 4px; height: 16px; background: linear-gradient(to top, var(--cvst-green), var(--cvst-gold)); animation: waveBar 1.1s infinite ease-in-out; animation-delay: 0.15s;"></div>
<div style="width: 4px; height: 16px; background: linear-gradient(to top, var(--cvst-green), var(--cvst-gold)); animation: waveBar 0.8s infinite ease-in-out; animation-delay: 0.05s;"></div>
<div style="width: 4px; height: 16px; background: linear-gradient(to top, var(--cvst-green), var(--cvst-gold)); animation: waveBar 1.1s infinite ease-in-out; animation-delay: 0.25s;"></div>
<div style="width: 4px; height: 16px; background: linear-gradient(to top, var(--cvst-green), var(--cvst-gold)); animation: waveBar 0.8s infinite ease-in-out; animation-delay: 0.1s;"></div>
<div style="width: 4px; height: 16px; background: linear-gradient(to top, var(--cvst-green), var(--cvst-gold)); animation: waveBar 1.1s infinite ease-in-out; animation-delay: 0.2s;"></div>
</div>
</div>
</div>
""", unsafe_allow_html=True)

    # Using Tabs keeps the UI clean
    tab1, tab2 = st.tabs(["Record Voice Note", "Upload Audio File"])

    # ---------------- TAB 1: Live Recording ----------------
    with tab1:
        has_audio = st.session_state.get("live_audio_input") is not None
        status_color = "var(--cvst-mint)" if has_audio else "var(--cvst-muted)"
        status_text = "✓ Recording captured" if has_audio else "Ready to Record"
        status_icon = "none" if has_audio else "pulseGlow 2s infinite"
        status_bg = "transparent" if has_audio else "var(--cvst-red)"

        # 1 & 2: Recording Status & Decorative Background
        st.markdown(f"""
<div style="position: relative; margin-bottom: 12px; z-index: 1;">
<div style="display: flex; align-items: center; gap: 12px; margin-bottom: 24px;">
<div style="width: 16px; height: 16px; border-radius: 50%; background: {status_bg}; animation: {status_icon};"></div>
<div style="font-family: 'Outfit', sans-serif; font-size: 14px; color: {status_color}; font-weight: 600;">{status_text}</div>
<div style="position: absolute; top: 40px; left: 0; width: 100%; height: 80px; z-index: -1; opacity: 0.3; pointer-events: none; overflow: hidden;">
<svg width="100%" height="80" xmlns="http://www.w3.org/2000/svg">
<line x1="0" y1="40" x2="1000" y2="40" stroke="var(--cvst-leaf)" stroke-width="1"/>
<path d="M10,20 v40 M25,10 v60 M40,30 v20 M55,5 v70 M70,25 v30 M85,15 v50 M100,35 v10 M115,10 v60 M130,20 v40 M145,30 v20 M160,5 v70 M175,25 v30 M190,10 v60 M205,35 v10 M220,15 v50 M235,20 v40 M250,5 v70 M265,30 v20 M280,10 v60 M295,25 v30 M310,15 v50 M325,35 v10 M340,5 v70 M355,20 v40 M370,10 v60 M385,30 v20 M400,25 v30" stroke="var(--cvst-leaf)" stroke-width="3" stroke-linecap="round"/>
</svg>
""", unsafe_allow_html=True)

        audio_value = st.audio_input("Record Audio", key="live_audio_input", label_visibility="hidden")
        
        if st.button("Submit Recording", type="primary", key="btn_record"):
            if audio_value is not None:
                with st.spinner("Processing your voice note... this may take 15-20 seconds."):
                    result = run_pipeline(
                        audio_input=audio_value, 
                        language_code=selected_lang_code,
                        location=location_input
                    )
                
                if result['success']:
                    category = result['record'].get('category', 'Unknown')
                    urgency = result['record'].get('urgency', 'Unknown')
                    score = result['record'].get('sentiment_score', 0)
                    summary = result['summary']
                    
                    urgency_color = "var(--cvst-red)" if urgency.lower() == "high" else "var(--cvst-amber)" if urgency.lower() == "medium" else "var(--cvst-leaf)"
                    
                    # 4. Success card
                    st.markdown(f"""
<div style="background: linear-gradient(135deg, rgba(45,106,79,0.3), rgba(64,145,108,0.1)); border-left: 4px solid var(--cvst-gold); border-radius: 12px; padding: 24px; margin-top: 16px; animation: 0.6s fadeIn ease;">
<style>
        @keyframes drawCheck {{
            to {{ stroke-dashoffset: 0; }}
        }}
</style>
<div style="display: flex; align-items: flex-start; gap: 16px;">
<svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--cvst-gold)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" style="stroke-dasharray: 100; stroke-dashoffset: 100; animation: drawCheck 0.6s ease forwards;">
<polyline points="20 6 9 17 4 12"></polyline>
</svg>
<div style="font-family: 'Source Serif 4', serif; font-size: 1.1rem; color: var(--cvst-cream); line-height: 1.6;">
            {summary}
<div style="display: flex; gap: 12px; margin-top: 20px; align-items: center; flex-wrap: wrap;">
<span style="background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.2); padding: 4px 12px; border-radius: 999px; font-family: 'Outfit', sans-serif; font-size: 12px; font-weight: 600; color: var(--cvst-mint);">Cat: {category}</span>
<span style="background: {urgency_color}; padding: 4px 12px; border-radius: 999px; font-family: 'Outfit', sans-serif; font-size: 12px; font-weight: 800; color: white; text-transform: uppercase;">{urgency} URGENCY</span>
<span style="background: var(--cvst-deep); border: 1px solid rgba(116,198,157,0.2); padding: 4px 12px; border-radius: 999px; font-family: 'Outfit', sans-serif; font-size: 12px; font-weight: 600; color: var(--cvst-gold);">Score: {round(score, 2)}</span>
""", unsafe_allow_html=True)
                else:
                    st.markdown(f'''
<div style="position: fixed; bottom: 24px; right: 24px; background: rgba(230,57,70,0.95); border-left: 4px solid var(--cvst-gold); border-radius: 12px; padding: 16px 20px; max-width: 360px; z-index: 9999; box-shadow: 0 8px 32px rgba(0,0,0,0.5); backdrop-filter: blur(8px); animation: slideInRight 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards, fadeOutAfter 0.5s ease 4s forwards;">
    <div style="display: flex; align-items: flex-start; gap: 12px;">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="var(--cvst-cream)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg" style="flex-shrink: 0;"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
        <div>
            <div style="font-family: 'Outfit', sans-serif; font-size: 14px; font-weight: 600; color: var(--cvst-cream); margin-bottom: 4px;">Error</div>
            <div style="font-family: 'Source Serif 4', serif; font-size: 13px; color: rgba(255,255,255,0.8); line-height: 1.4;">{result['error']}</div>
''', unsafe_allow_html=True)
            else:
                st.warning("Please record some audio first.")
                
        # 3. Step badges (always show at the bottom of the tab)
        st.markdown("""
<div style="display: flex; align-items: center; gap: 16px; margin-top: 32px; flex-wrap: wrap;">
<div style="background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.2); border-radius: 999px; padding: 8px 16px; font-family: 'Outfit', sans-serif; font-size: 13px; color: var(--cvst-muted); display: flex; align-items: center; gap: 8px; animation: fadeSlideUp 0.6s ease forwards; animation-delay: 0.2s; opacity: 0;">
<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"></path><path d="M19 10v2a7 7 0 0 1-14 0v-2"></path><line x1="12" y1="19" x2="12" y2="23"></line><line x1="8" y1="23" x2="16" y2="23"></line></svg>
        1. Speak
<div style="background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.2); border-radius: 999px; padding: 8px 16px; font-family: 'Outfit', sans-serif; font-size: 13px; color: var(--cvst-muted); display: flex; align-items: center; gap: 8px; animation: fadeSlideUp 0.6s ease forwards; animation-delay: 0.4s; opacity: 0;">
<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 8 6 6"></path><path d="m4 14 6-6 2-3"></path><path d="M2 5h12"></path><path d="M7 2h1"></path><path d="m22 22-5-10-5 10"></path><path d="M14 18h6"></path></svg>
        2. Translate
<div style="background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.2); border-radius: 999px; padding: 8px 16px; font-family: 'Outfit', sans-serif; font-size: 13px; color: var(--cvst-muted); display: flex; align-items: center; gap: 8px; animation: fadeSlideUp 0.6s ease forwards; animation-delay: 0.6s; opacity: 0;">
<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path></svg>
        3. Protect & Send
""", unsafe_allow_html=True)
    # ---------------- TAB 2: File Upload ----------------
    with tab2:
        st.write("Or, upload an existing voice note file:")
        uploaded_file = st.file_uploader("Upload Audio", type=['mp3', 'wav', 'ogg', 'm4a', 'webm'])
        
        if st.button("Submit Upload", type="primary", key="btn_upload"):
            if uploaded_file is not None:
                with st.spinner("Processing your voice note... this may take 15-20 seconds."):
                    result = run_pipeline(
                        audio_input=uploaded_file, 
                        language_code=selected_lang_code,
                        location=location_input
                    )
                
                if result['success']:
                    st.markdown(f'''
<div style="position: fixed; bottom: 24px; right: 24px; background: rgba(45,106,79,0.95); border-left: 4px solid var(--cvst-gold); border-radius: 12px; padding: 16px 20px; max-width: 360px; z-index: 9999; box-shadow: 0 8px 32px rgba(0,0,0,0.5); backdrop-filter: blur(8px); animation: slideInRight 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards, fadeOutAfter 0.5s ease 4s forwards;">
    <div style="display: flex; align-items: flex-start; gap: 12px;">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="var(--cvst-gold)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg" style="flex-shrink: 0;"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg>
        <div>
            <div style="font-family: 'Outfit', sans-serif; font-size: 14px; font-weight: 600; color: var(--cvst-cream); margin-bottom: 4px;">Success</div>
            <div style="font-family: 'Source Serif 4', serif; font-size: 13px; color: var(--cvst-muted); line-height: 1.4;">Successfully processed! Summary: {result['summary']}</div>
''', unsafe_allow_html=True)
                    col1, col2, col3 = st.columns(3)
                    col1.metric("Sentiment Score", round(result['record']['sentiment_score'], 2))
                    col2.metric("Category", result['record']['category'])
                    col3.metric("Urgency", result['record']['urgency'])
                else:
                    st.markdown(f'''
<div style="position: fixed; bottom: 24px; right: 24px; background: rgba(230,57,70,0.95); border-left: 4px solid var(--cvst-gold); border-radius: 12px; padding: 16px 20px; max-width: 360px; z-index: 9999; box-shadow: 0 8px 32px rgba(0,0,0,0.5); backdrop-filter: blur(8px); animation: slideInRight 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards, fadeOutAfter 0.5s ease 4s forwards;">
    <div style="display: flex; align-items: flex-start; gap: 12px;">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="var(--cvst-cream)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg" style="flex-shrink: 0;"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
        <div>
            <div style="font-family: 'Outfit', sans-serif; font-size: 14px; font-weight: 600; color: var(--cvst-cream); margin-bottom: 4px;">Error</div>
            <div style="font-family: 'Source Serif 4', serif; font-size: 13px; color: rgba(255,255,255,0.8); line-height: 1.4;">{result['error']}</div>
''', unsafe_allow_html=True)
            else:
                st.warning("Please upload a file first.")

# -------------------------------------------------------------
# Persona 2: The District Officer (Policy Dashboard View)
# -------------------------------------------------------------
elif page == 'Policy Dashboard':
    current_date = datetime.datetime.now().strftime("%d %b %Y, %H:%M")
    st.markdown(
        f"""
<div style="background: linear-gradient(135deg, #0A0F0D, #1B4332); padding: 40px 48px; display: flex; align-items: center; justify-content: space-between; box-sizing: border-box; border-radius: 16px; margin-bottom: 24px; box-shadow: 0 8px 32px rgba(0,0,0,0.3);">
<div style="display: flex; align-items: center; gap: 24px; flex-wrap: wrap;">
<svg width="64" height="64" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
<rect x="8" y="32" width="12" height="24" fill="var(--cvst-gold)" style="transform-origin: bottom; animation: waveBar 1.5s ease-out forwards;"/>
<rect x="26" y="16" width="12" height="40" fill="var(--cvst-gold)" style="transform-origin: bottom; animation: waveBar 1.5s ease-out 0.2s forwards;"/>
<rect x="44" y="24" width="12" height="32" fill="var(--cvst-gold)" style="transform-origin: bottom; animation: waveBar 1.5s ease-out 0.4s forwards;"/>
</svg>
<div>
<div style="font-family: 'Outfit', sans-serif; font-size: 2.4rem; font-weight: 800; color: var(--cvst-cream); line-height: 1.2;">Policy Intelligence Dashboard</div>
<div style="font-family: 'Source Serif 4', serif; font-size: 1rem; font-style: italic; color: var(--cvst-muted); margin-top: 4px;">Evidence-based governance for district officials</div>
<div style="border: 2px solid var(--cvst-gold); border-radius: 4px; padding: 8px 16px; font-family: 'Outfit', monospace; font-weight: 600; color: var(--cvst-gold); font-size: 0.9rem; text-transform: uppercase; margin-top: 16px; display: inline-block;">
                {current_date}
</div>
</div>
</div>
</div>
        """,
        unsafe_allow_html=True
    )
    
    # 1. Fetch raw data from SQLite
    all_records = get_all_feedback()
    high_urgency_open = get_high_urgency_unreviewed()
    
    # Convert records to Pandas DataFrame for easier metric math
    df = pd.DataFrame(all_records)
    


    # 2. Calculate Top-Level KPI Metrics
    total_submissions = len(df) if not df.empty else 0
    average_sentiment = df['sentiment_score'].mean() if not df.empty else 0.0
    num_high_urgency = len(high_urgency_open)
    most_common_cat = df['category'].mode()[0] if not df.empty else "N/A"

    pulse_anim = "pulseGlow 2s infinite" if num_high_urgency > 0 else "none"

    st.markdown(f"""
<div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 32px;">
<div class="cvst-metric-card" style="background: linear-gradient(145deg, rgba(27,67,50,0.6), rgba(10,15,13,0.8)); border: 1px solid rgba(116,198,157,0.2); border-radius: 20px; padding: 28px 24px; position: relative; overflow: hidden; box-shadow: 0 8px 32px rgba(0,0,0,0.4); animation: fadeSlideUp 0.6s ease forwards; animation-delay: 0s; opacity: 0;">
<svg class="metric-icon" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--cvst-gold)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="margin-bottom: 12px;"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path></svg>
<div class="metric-value" style="font-family: 'Outfit', sans-serif; font-size: 2.5rem; font-weight: 800; color: var(--cvst-cream); line-height: 1; margin-bottom: 8px; background-image: linear-gradient(90deg, transparent, rgba(212,160,23,0.3), transparent); background-size: 200% auto; animation: shimmer 1.5s ease 0.5s 1 forwards;">{total_submissions}</div>
<div class="metric-label" style="font-family: 'Outfit', sans-serif; font-size: 0.8rem; letter-spacing: 0.05em; text-transform: uppercase; color: var(--cvst-muted);">Total Submissions</div>
</div>
<div class="cvst-metric-card" style="background: linear-gradient(145deg, rgba(27,67,50,0.6), rgba(10,15,13,0.8)); border: 1px solid rgba(116,198,157,0.2); border-radius: 20px; padding: 28px 24px; position: relative; overflow: hidden; box-shadow: 0 8px 32px rgba(0,0,0,0.4); animation: fadeSlideUp 0.6s ease forwards; animation-delay: 0.12s; opacity: 0;">
<svg class="metric-icon" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--cvst-gold)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="margin-bottom: 12px;"><path d="M12 22A10 10 0 1 1 22 12c0 2.21-.71 4.25-1.92 5.92L12 22Z"></path><path d="M12 12 8 8"></path></svg>
<div class="metric-value" style="font-family: 'Outfit', sans-serif; font-size: 2.5rem; font-weight: 800; color: var(--cvst-cream); line-height: 1; margin-bottom: 8px; background-image: linear-gradient(90deg, transparent, rgba(212,160,23,0.3), transparent); background-size: 200% auto; animation: shimmer 1.5s ease 0.62s 1 forwards;">{average_sentiment:.2f}</div>
<div class="metric-label" style="font-family: 'Outfit', sans-serif; font-size: 0.8rem; letter-spacing: 0.05em; text-transform: uppercase; color: var(--cvst-muted);">Average Sentiment</div>
</div>
<div class="cvst-metric-card" style="background: linear-gradient(145deg, rgba(27,67,50,0.6), rgba(10,15,13,0.8)); border: 1px solid rgba(116,198,157,0.2); border-radius: 20px; padding: 28px 24px; position: relative; overflow: hidden; box-shadow: 0 8px 32px rgba(0,0,0,0.4); animation: fadeSlideUp 0.6s ease forwards; animation-delay: 0.24s; opacity: 0;">
<svg class="metric-icon" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--cvst-gold)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="margin-bottom: 12px; animation: {pulse_anim}; border-radius: 50%;"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"></path><path d="M12 9v4"></path><path d="M12 17h.01"></path></svg>
<div class="metric-value" style="font-family: 'Outfit', sans-serif; font-size: 2.5rem; font-weight: 800; color: var(--cvst-red); line-height: 1; margin-bottom: 8px; background-image: linear-gradient(90deg, transparent, rgba(212,160,23,0.3), transparent); background-size: 200% auto; animation: shimmer 1.5s ease 0.74s 1 forwards;">{num_high_urgency}</div>
<div class="metric-label" style="font-family: 'Outfit', sans-serif; font-size: 0.8rem; letter-spacing: 0.05em; text-transform: uppercase; color: var(--cvst-muted);">High Urgency Open</div>
</div>
<div class="cvst-metric-card" style="background: linear-gradient(145deg, rgba(27,67,50,0.6), rgba(10,15,13,0.8)); border: 1px solid rgba(116,198,157,0.2); border-radius: 20px; padding: 28px 24px; position: relative; overflow: hidden; box-shadow: 0 8px 32px rgba(0,0,0,0.4); animation: fadeSlideUp 0.6s ease forwards; animation-delay: 0.36s; opacity: 0;">
<svg class="metric-icon" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--cvst-gold)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="margin-bottom: 12px;"><line x1="18" y1="20" x2="18" y2="10"></line><line x1="12" y1="20" x2="12" y2="4"></line><line x1="6" y1="20" x2="6" y2="14"></line></svg>
<div class="metric-value" style="font-family: 'Outfit', sans-serif; font-size: 2.1rem; font-weight: 800; color: var(--cvst-cream); line-height: 1; margin-bottom: 8px; margin-top: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; background-image: linear-gradient(90deg, transparent, rgba(212,160,23,0.3), transparent); background-size: 200% auto; animation: shimmer 1.5s ease 0.86s 1 forwards;">{most_common_cat}</div>
<div class="metric-label" style="font-family: 'Outfit', sans-serif; font-size: 0.8rem; letter-spacing: 0.05em; text-transform: uppercase; color: var(--cvst-muted);">Most Common Category</div>
</div>
</div>
""", unsafe_allow_html=True)

    # 3. High-Urgency Alert Panel (The "Inbox")
    st.markdown("""
<div style="display: flex; align-items: center; gap: 12px; margin-bottom: 16px;">
<div style="width: 8px; height: 8px; border-radius: 50%; background: var(--cvst-red); animation: pulseGlow 2s infinite;"></div>
<div style="font-family: 'Outfit', sans-serif; font-size: 13px; font-weight: 800; letter-spacing: 0.1em; color: var(--cvst-red);">OPEN ALERTS</div>
</div>
""", unsafe_allow_html=True)

    if not high_urgency_open:
        st.markdown("""
<div style="background: rgba(116,198,157,0.1); border: 1px solid rgba(116,198,157,0.2); border-radius: 12px; padding: 24px; text-align: center; color: var(--cvst-mint); font-family: 'Source Serif 4', serif;">
<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="margin-bottom: 8px;"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg>
<div>No unreviewed high-urgency issues! Great job.</div>
</div>
""", unsafe_allow_html=True)
        st.write("")
    else:
        for record in high_urgency_open:
            cat_color = "#10B981" if record['category'].lower() == "health" else "#3B82F6" if record['category'].lower() == "water" else "#E63946" if record['category'].lower() == "security" else "#F59E0B"
            st.markdown(f"""
<div style="background: rgba(230,57,70,0.08); border-left: 4px solid var(--cvst-red); border-radius: 0 12px 12px 0; padding: 16px 20px; margin-bottom: 8px; animation: alertPulse 2s infinite ease-in-out;">
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
<div style="font-family: 'Outfit', monospace; font-size: 12px; color: var(--cvst-muted);">{record['timestamp']}</div>
<div style="background: var(--cvst-red); color: white; font-family: 'Outfit', sans-serif; font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 4px; letter-spacing: 0.05em;">HIGH</div>
<div style="font-family: 'Source Serif 4', serif; font-size: 15px; color: var(--cvst-cream); line-height: 1.5; margin-bottom: 16px;">
        "{record['summary_en']}"
<div style="display: flex; gap: 8px;">
<span style="background: var(--cvst-glass); border: 1px solid rgba(116,198,157,0.15); padding: 4px 12px; border-radius: 999px; font-family: 'Outfit', sans-serif; font-size: 11px; color: var(--cvst-muted);"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="display:inline-block; vertical-align:middle; margin-right:4px; margin-top:-2px;"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle></svg>{record['location'] or 'Unknown Area'}</span>
<span style="background: {cat_color}22; border: 1px solid {cat_color}44; padding: 4px 12px; border-radius: 999px; font-family: 'Outfit', sans-serif; font-size: 11px; color: {cat_color}; font-weight: 600;">{record['category']}</span>
</div>
</div>
</div>
</div>
""", unsafe_allow_html=True)

            col_spacer, col_btn = st.columns([4, 1])
            with col_btn:
                if st.button(f"Acknowledge", key=f"ack_{record['id']}", use_container_width=True):
                    mark_as_reviewed(record['id'])
                    st.rerun()

    # 4. Generate Plotly Visualizations using our charts.py module
    st.markdown("""
<div style="margin-top: 48px; margin-bottom: 24px;">
<h3 style="font-family: 'Outfit', sans-serif; font-size: 1.8rem; color: var(--cvst-cream); margin-bottom: 4px;">Trends & Analysis</h3>
<p style="font-family: 'Source Serif 4', serif; color: var(--cvst-muted); font-style: italic;">Dive deeper into citizen sentiment distributions.</p>
</div>
""", unsafe_allow_html=True)

    # Graph 1: Sentiment Trend
    st.markdown("""
<div class="chart-container" style="background: rgba(17,26,20,0.8); border: 1px solid rgba(116,198,157,0.15); border-radius: 20px; padding: 24px; box-shadow: 0 4px 24px rgba(0,0,0,0.3); margin-bottom: 24px;">
<div class="chart-header" style="margin-bottom: 16px;">
<div class="chart-title" style="font-family: 'Outfit', sans-serif; font-size: 1.2rem; font-weight: 600; color: var(--cvst-cream);">Sentiment Timelines</div>
<div class="chart-subtitle" style="font-family: 'Source Serif 4', serif; font-size: 0.9rem; color: var(--cvst-muted);">Tracking emotional average over time</div>
</div>
""", unsafe_allow_html=True)
    sentiment_fig = render_sentiment_trend(all_records)
    sentiment_fig.update_layout(
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font=dict(family='Outfit', color='#94A3B8'),
        title_font=dict(family='Outfit', size=16, color='#FFF8E7'),
        legend=dict(bgcolor='rgba(27,67,50,0.4)', bordercolor='rgba(116,198,157,0.2)'),
        xaxis=dict(gridcolor='rgba(116,198,157,0.08)', zerolinecolor='rgba(116,198,157,0.15)'),
        yaxis=dict(gridcolor='rgba(116,198,157,0.08)', zerolinecolor='rgba(116,198,157,0.15)'),
        margin=dict(l=16, r=16, t=20, b=16)
    )
    sentiment_fig.layout.title = None
    st.plotly_chart(sentiment_fig, use_container_width=True, config={'responsive': True})
    st.markdown("</div>", unsafe_allow_html=True)

    # Graph 2 & 3: Pie and Bar charts (Side by Side)
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("""
<div class="chart-container" style="background: rgba(17,26,20,0.8); border: 1px solid rgba(116,198,157,0.15); border-radius: 20px; padding: 24px; box-shadow: 0 4px 24px rgba(0,0,0,0.3); height: 100%;">
<div class="chart-header" style="margin-bottom: 16px;">
<div class="chart-title" style="font-family: 'Outfit', sans-serif; font-size: 1.2rem; font-weight: 600; color: var(--cvst-cream);">Category Distribution</div>
</div>
""", unsafe_allow_html=True)
        pie_fig = render_category_pie(all_records)
        pie_fig.update_layout(
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(family='Outfit', color='#94A3B8'),
            margin=dict(l=16, r=16, t=20, b=16)
        )
        pie_fig.layout.title = None
        st.plotly_chart(pie_fig, use_container_width=True, config={'responsive': True})
        st.markdown("</div>", unsafe_allow_html=True)

    with col2:
        st.markdown("""
<div class="chart-container" style="background: rgba(17,26,20,0.8); border: 1px solid rgba(116,198,157,0.15); border-radius: 20px; padding: 24px; box-shadow: 0 4px 24px rgba(0,0,0,0.3); height: 100%;">
<div class="chart-header" style="margin-bottom: 16px;">
<div class="chart-title" style="font-family: 'Outfit', sans-serif; font-size: 1.2rem; font-weight: 600; color: var(--cvst-cream);">Urgency Breakdown</div>
</div>
""", unsafe_allow_html=True)
        bar_fig = render_urgency_bar(all_records)
        bar_fig.update_layout(
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(family='Outfit', color='#94A3B8'),
            xaxis=dict(gridcolor='rgba(116,198,157,0.08)', zerolinecolor='rgba(116,198,157,0.15)'),
            yaxis=dict(gridcolor='rgba(116,198,157,0.08)', zerolinecolor='rgba(116,198,157,0.15)'),
            margin=dict(l=16, r=16, t=20, b=16)
        )
        bar_fig.layout.title = None
        st.plotly_chart(bar_fig, use_container_width=True, config={'responsive': True})
        st.markdown("</div>", unsafe_allow_html=True)
    # 5. CSV Download capability
    st.markdown("---")
    if not df.empty:
        # Convert DataFrame to raw CSV bytes
        csv_data = df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="Download All Records (CSV)",
            data=csv_data,
            file_name="cvst_full_records.csv",
            mime="text/csv"
        )





