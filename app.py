# V-Search: The Shazam for Video Content
# This application allows users to upload a video and perform a natural language search
# to find the exact moment a specific phrase or concept is mentioned.
# Built with Streamlit and powered by Google's Gemini 1.5 Flash.

import streamlit as st
import google.generativeai as genai
import tempfile
import os
import time
from dotenv import load_dotenv

# Load environment variables from a .env file if it exists.
load_dotenv()

# --- Configuration and Setup ---

st.set_page_config(
    page_title="V-Search",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Set up the Google Gemini API Key
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
try:
    if not GOOGLE_API_KEY:
        GOOGLE_API_KEY = st.secrets["GOOGLE_API_KEY"]
except (FileNotFoundError, KeyError):
    pass

if GOOGLE_API_KEY:
    genai.configure(api_key=GOOGLE_API_KEY)
else:
    st.error("Google API Key not found!")
    st.warning("Please add your GOOGLE_API_KEY to a `.env` file or Streamlit's `secrets.toml` file.")
    st.stop()

# --- Core AI and Video Processing Functions ---

def get_video_summary_and_search_prompt(video_file, query):
    """
    Analyzes a video file with a user query to find a specific timestamp.
    This function uses a single, efficient call to Gemini 1.5 Flash, leveraging its
    multimodal and large context window capabilities.

    Args:
        video_file: The video file object uploaded by the user.
        query: The natural language search query from the user.

    Returns:
        A string containing the summary and the precise search result.
    """
    model = genai.GenerativeModel('models/gemini-1.5-flash-latest')
    
    prompt = f"""
        You are an expert video analysis assistant. Your task is to analyze the provided video and perform two actions based on the user's query.

        1.  **Generate a Concise Summary:** Create a brief, one-paragraph summary of the video's content.
        2.  **Find the Exact Moment:** Analyze the video's audio and visual content to locate the exact moment that best matches the user's search query. Return the precise timestamp in the format HH:MM:SS.

        **User Search Query:** "{query}"

        **Instructions for your response:**
        -   First, provide the summary under a "### Video Summary" heading.
        -   Second, on a new line, provide the exact timestamp found under a "### Search Result" heading.
        -   The timestamp MUST be the start time of the relevant moment.
        -   Do not add any extra explanations or conversational text.
    """
    
    st.info("Uploading video to the AI... this may take a moment. ⏳")
    video_file.seek(0)
    uploaded_file = genai.upload_file(
        path=video_file.name,
        display_name="User Uploaded Video"
    )

    # *** FIX: Wait for the file to be processed before using it ***
    st.info("AI is preparing the video for analysis...")
    while uploaded_file.state.name == "PROCESSING":
        time.sleep(5)  # Wait for 5 seconds before checking again
        uploaded_file = genai.get_file(uploaded_file.name)
    
    if uploaded_file.state.name == "FAILED":
        raise ValueError("AI processing of the video failed.")
    
    st.info("AI analysis in progress...")
    # Make the API call to the generative model
    response = model.generate_content([prompt, uploaded_file], request_options={"timeout": 600})
    
    # Clean up the uploaded file from the server after processing
    genai.delete_file(uploaded_file.name)
    
    return response.text

def hms_to_seconds(t):
    """Converts a timestamp string in HH:MM:SS format to total seconds."""
    try:
        h, m, s = map(int, t.split(':'))
        return h * 3600 + m * 60 + s
    except (ValueError, IndexError):
        return 0

# --- Streamlit User Interface ---

# Header Section
st.title("🎬 V-Search: The Shazam for Video")
st.markdown("Upload a video and ask a question to find the exact moment something is said or shown. Powered by **Gemini 1.5 Flash**.")
st.markdown("---")

# Main Layout
col1, col2 = st.columns([0.4, 0.6])

with col1:
    st.header("1. Upload Your Video")
    uploaded_video = st.file_uploader(
        "Choose a video file (MP4, MOV, AVI, MKV)", 
        type=["mp4", "mov", "avi", "mkv"]
    )

    if uploaded_video:
        st.header("2. Search Inside the Video")
        query = st.text_input(
            "What are you looking for?", 
            placeholder="e.g., 'when do they talk about the project deadline?'"
        )
        
        search_button = st.button("Find Moment", type="primary", use_container_width=True)

        if "summary" not in st.session_state:
            st.session_state.summary = ""
        if "timestamp" not in st.session_state:
            st.session_state.timestamp = "00:00:00"

        if search_button and query:
            with st.spinner("Processing your request..."):
                with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_video.name)[1]) as tmpfile:
                    tmpfile.write(uploaded_video.getvalue())
                    tmpfile_path = tmpfile.name

                try:
                    with open(tmpfile_path, "rb") as video_for_ai:
                        result_text = get_video_summary_and_search_prompt(video_for_ai, query)
                    
                    parts = result_text.split("### Search Result")
                    if len(parts) == 2:
                        summary_part = parts[0].replace("### Video Summary", "").strip()
                        timestamp_part = parts[1].strip()
                        st.session_state.summary = summary_part
                        st.session_state.timestamp = timestamp_part
                    else:
                        st.session_state.summary = "Could not parse the AI's response."
                        st.session_state.timestamp = "00:00:00"
                except Exception as e:
                    st.error(f"An error occurred: {e}")
                finally:
                    os.unlink(tmpfile_path)

        if st.session_state.summary:
            st.markdown("---")
            st.markdown(st.session_state.summary, unsafe_allow_html=True)
            st.markdown(f"**Found at:** `{st.session_state.timestamp}`")

with col2:
    if uploaded_video:
        st.header("Video Player")
        start_seconds = hms_to_seconds(st.session_state.timestamp)
        st.video(uploaded_video, start_time=start_seconds)
    else:
        st.info("Upload a video on the left to get started.")