import streamlit as st
import pandas as pd
import plotly.express as px
import json

# Internal modules
import database as db
import ai_services as ai

# --- Initialization and Privacy Constraint ---
st.set_page_config(
    page_title="Citizen Feedback Dashboard",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Run background deletion logic (Uganda Data Protection Act compliance)
ai.cleanup_old_audio()

# Ensure DB is initialized
db.init_db()

# --- GovTech Theme Specific CSS ---
st.markdown("""
<style>
    /* Dark Slate Background for App */
    .stApp {
        background-color: #0f172a;
        color: #f8fafc;
    }
    h1, h2, h3 { color: #f59e0b !important; font-family: 'Segoe UI', sans-serif; }
    div[data-testid="stMetricValue"] { color: #f59e0b; }
    hr { border-color: #334155 !important; }
    
    /* High contrast Alert Box styling */
    .urgent-alert {
        background-color: #7f1d1d; /* Deep Red */
        border-left: 5px solid #ef4444; /* Bright Red */
        padding: 15px;
        margin-bottom: 10px;
        border-radius: 4px;
    }
</style>
""", unsafe_allow_html=True)

st.title("🏛️ Citizen Feedback & Sentiment Dashboard")
st.markdown("Capture local voice notes, analyze sentiment, and visualize citizen priorities with strict privacy controls.")

st.divider()

col_input, col_metrics1, col_metrics2 = st.columns([2, 1, 1])

# --- 1. Audio Capture & Processing ---
with col_input:
    st.subheader("🎙️ Capture Voice Feedback")
    audio_value = st.audio_input("Record citizen feedback (Luganda/Runyankole/English)")
    
    if audio_value is not None:
        with st.spinner("Processing audio & analyzing sentiment..."):
            proc_result = ai.process_audio(audio_value)
            
            if "error" in proc_result:
                st.error(f"❌ {proc_result['error']}")
            else:
                audio_path = proc_result["path"]
                audio_hash = proc_result["hash"]
                
                # Transcribe with Tenacity Retries
                stt_result = ai.transcribe_audio(audio_path)
                if "error" in stt_result:
                    st.error(stt_result["error"])
                elif not stt_result.get("text"):
                    st.warning("⚠️ No speech detected or transcription is empty.")
                else:
                    original_text = stt_result["text"]
                    st.info(f"**Transcription:** {original_text}")
                    
                    # Analyze via Sunflower with Pydantic JSON enforcement
                    analysis_result = ai.analyze_feedback(original_text)
                    if "error" in analysis_result:
                        st.error(f"Failed to analyze: {analysis_result['error']}")
                    else:
                        english_translation = analysis_result.get("english_translation", original_text)
                        sentiment_score = analysis_result.get("sentiment_score", 0.0)
                        category = analysis_result.get("category", "Uncategorized")
                        urgency = analysis_result.get("urgency", "Medium")
                        key_entities = json.dumps(analysis_result.get("key_entities", []))
                        
                        # Store decoupled hash instead of physical file
                        db.insert_report(
                            original_text=original_text, 
                            translation=english_translation, 
                            sentiment_score=sentiment_score, 
                            category=category, 
                            urgency=urgency,
                            audio_hash=audio_hash,
                            key_entities=key_entities
                        )
                        st.success("✅ Feedback successfully logged and analyzed!")
                        st.write(f"**Category:** {category} | **Urgency:** {urgency} | **Sentiment:** {sentiment_score}")

# Fetch data for Dashboard
df_reports = db.fetch_reports()
total_feedback = len(df_reports)
avg_sentiment = round(df_reports['sentiment_score'].mean(), 2) if total_feedback > 0 else 0.0

with col_metrics1:
    st.metric("Total Feedback", total_feedback)
with col_metrics2:
    sentiment_delta = "Positive" if avg_sentiment >= 0 else "Negative"
    st.metric("Average Sentiment", avg_sentiment, delta=sentiment_delta)

st.divider()

# --- 2. High-Contrast Alert System ---
unacked_urgent = db.fetch_high_urgency_reports(limit=5, unacknowledged_only=True)
if not unacked_urgent.empty:
    st.subheader("🚨 Unacknowledged High-Urgency Feedback")
    for _, row in unacked_urgent.iterrows():
        st.markdown(f"""
        <div class="urgent-alert">
            <strong>[{row['category']}]</strong> {row['english_translation']} <br>
            <small>Logged: {row['timestamp']}</small>
        </div>
        """, unsafe_allow_html=True)
        if st.button(f"Acknowledge Report #{row['id']}", key=f"ack_{row['id']}"):
            db.acknowledge_report(row['id'])
            st.rerun()
    st.divider()

# --- 3. Analytics Dashboard Layer ---
if total_feedback > 0:
    st.subheader("📊 Analytics Overview")
    chart_col1, chart_col2 = st.columns(2)
    
    with chart_col1:
        cat_counts = df_reports['category'].value_counts().reset_index()
        cat_counts.columns = ['category', 'count']
        fig_pie = px.pie(cat_counts, values='count', names='category', title="Feedback by Category", hole=0.4, color_discrete_sequence=px.colors.sequential.YlOrBr)
        fig_pie.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font=dict(color='#f8fafc'))
        st.plotly_chart(fig_pie, use_container_width=True)
        
    with chart_col2:
        # Moving Average 7-day Line Chart
        df_daily = df_reports.groupby(df_reports['timestamp'].dt.date)['sentiment_score'].mean().reset_index()
        if len(df_daily) >= 7:
            df_daily['7D_MA'] = df_daily['sentiment_score'].rolling(window=7).mean()
        else:
            # Fallback if less than 7 days
            df_daily['7D_MA'] = df_daily['sentiment_score'].rolling(window=len(df_daily), min_periods=1).mean()
            
        fig_line = px.line(df_daily, x='timestamp', y=['sentiment_score', '7D_MA'], title="Sentiment Trend (7-Day Moving Average)")
        fig_line.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font=dict(color='#f8fafc'))
        st.plotly_chart(fig_line, use_container_width=True)
    
    st.divider()
    
    # --- 4. Data Filter & Professional Features ---
    st.subheader("📋 Privacy-First Registry")
    
    # Hide sensitive raw fields like original text
    display_cols = ['timestamp', 'english_translation', 'sentiment_score', 'category', 'urgency', 'key_entities', 'audio_hash', 'acknowledged']
    
    filter_col1, filter_col2 = st.columns(2)
    with filter_col1:
        cat_filter = st.selectbox("Category", ["All"] + list(df_reports['category'].unique()))
    with filter_col2:
        urg_filter = st.selectbox("Urgency", ["All"] + list(df_reports['urgency'].unique()))
        
    filtered = df_reports.copy()
    if cat_filter != "All": filtered = filtered[filtered['category'] == cat_filter]
    if urg_filter != "All": filtered = filtered[filtered['urgency'] == urg_filter]
    
    st.dataframe(filtered[display_cols], use_container_width=True, hide_index=True)

    st.divider()

    st.subheader("📝 Policy Brief Generator")
    if st.button("Generate Executive Summary 🚀"):
        with st.spinner("Generating summary via Sunflower LLM..."):
            high_urgency_df = db.fetch_high_urgency_reports(limit=10, unacknowledged_only=False)
            if high_urgency_df.empty:
                st.warning("No high urgency reports found yet.")
            else:
                summary = ai.generate_policy_brief(high_urgency_df)
                st.success("Executive Summary Generated!")
                st.info(summary)
else:
    st.info("No feedback data available yet. Start recording!")
