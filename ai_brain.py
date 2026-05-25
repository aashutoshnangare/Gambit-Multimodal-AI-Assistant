# =========================================================
#              ai_brain.py / Intelligence Core
# =========================================================
# Description  :
# Handles Gemini 2.5 Flash, 5-mode intelligence, mode
# detection, Tavily web search, caching, rate limiting,
# and ElevenLabs TTS integration.
# =========================================================

import os
import time
import mimetypes
import threading
import requests
from pathlib import Path
from collections import OrderedDict

import google.generativeai as genai
from dotenv import load_dotenv
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", os.getenv("VOICE_ID", "pNInz6obpgDQGcFmaJgB"))

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)


# =========================================================
# Class Name  : ResponseCache
# Description : Stores AI responses so we don't call API again.
# =========================================================
class ResponseCache:

    # =========================================================
    # Function Name : __init__
    # Description   : Sets up the cache with max size and time limit.
    # Input         : max_size, time_to_live
    # Output        : None
    # =========================================================
    def __init__(self, max_size=100, time_to_live=900):
        self.saved_responses = OrderedDict()
        self.max_size = max_size
        self.time_to_live = time_to_live

    # =========================================================
    # Function Name : get_cached_response
    # Description   : Checks if we already have a saved response.
    # Input         : user_message, current_mode
    # Output        : Saved response string or None
    # =========================================================
    def get_cached_response(self, user_message, current_mode):
        cache_key = f"{current_mode}:{user_message.strip().lower()}"
        saved_entry = self.saved_responses.get(cache_key)

        if not saved_entry:
            return None

        time_since_saved = time.time() - saved_entry["saved_at"]
        if time_since_saved > self.time_to_live:
            del self.saved_responses[cache_key]
            return None

        return saved_entry["response_text"]

    # =========================================================
    # Function Name : save_response
    # Description   : Saves a new response to the cache.
    # Input         : user_message, current_mode, response_text
    # Output        : None
    # =========================================================
    def save_response(self, user_message, current_mode, response_text):
        cache_key = f"{current_mode}:{user_message.strip().lower()}"

        if len(self.saved_responses) >= self.max_size:
            self.saved_responses.popitem(last=False)

        self.saved_responses[cache_key] = {
            "response_text": response_text,
            "saved_at": time.time()
        }


# =========================================================
# Class Name  : RateLimiter
# Description : Makes sure we don't send too many API requests.
# =========================================================
class RateLimiter:

    # =========================================================
    # Function Name : __init__
    # Description   : Sets up the rate limiter.
    # Input         : max_requests_allowed, time_window_seconds
    # Output        : None
    # =========================================================
    def __init__(self, max_requests_allowed=15, time_window_seconds=60):
        self.max_requests_allowed = max_requests_allowed
        self.time_window_seconds = time_window_seconds
        self.request_timestamps = []
        self.lock = threading.Lock()

    # =========================================================
    # Function Name : is_request_allowed
    # Description   : Checks if we can send another request.
    # Input         : None
    # Output        : True or False
    # =========================================================
    def is_request_allowed(self):
        with self.lock:
            current_time = time.time()
            # Remove old timestamps outside the time window
            self.request_timestamps = [
                timestamp for timestamp in self.request_timestamps
                if current_time - timestamp < self.time_window_seconds
            ]
            if len(self.request_timestamps) < self.max_requests_allowed:
                return True
            else:
                return False

    # =========================================================
    # Function Name : record_request
    # Description   : Records that we just sent a request.
    # Input         : None
    # Output        : None
    # =========================================================
    def record_request(self):
        with self.lock:
            self.request_timestamps.append(time.time())

    # =========================================================
    # Function Name : get_remaining_requests
    # Description   : Returns how many requests we can still send.
    # Input         : None
    # Output        : Integer number of remaining requests
    # =========================================================
    def get_remaining_requests(self):
        with self.lock:
            current_time = time.time()
            self.request_timestamps = [
                timestamp for timestamp in self.request_timestamps
                if current_time - timestamp < self.time_window_seconds
            ]
            remaining = self.max_requests_allowed - len(self.request_timestamps)
            if remaining < 0:
                remaining = 0
            return remaining

    # =========================================================
    # Function Name : get_wait_time
    # Description   : Returns how long to wait before next request.
    # Input         : None
    # Output        : Seconds to wait (float)
    # =========================================================
    def get_wait_time(self):
        if self.is_request_allowed():
            return 0
        with self.lock:
            seconds_to_wait = self.time_window_seconds - (time.time() - self.request_timestamps[0])
            if seconds_to_wait < 0:
                seconds_to_wait = 0
            return seconds_to_wait


# =========================================================
# Mode Detection Keywords
# =========================================================
DEVELOPER_KEYWORDS = [
    'code', 'bug', 'error', 'function', 'api', 'framework', 'null', 'crash',
    'syntax', 'terminal', 'compile', 'runtime', 'debug', 'exception', 'npm',
    'pip', 'import', 'class', 'async', 'await', 'return', 'undefined',
    'typeerror', 'flutter', 'react', 'node', 'python', 'javascript',
    'typescript', 'java', 'kotlin', 'swift', 'c++', 'sql', 'html', 'css',
    'git', 'deploy', 'docker', 'server', 'database', 'endpoint', 'middleware',
    'package', 'module', 'component', 'webpack', 'vite', 'build', 'lint',
    'test', 'refactor'
]

STUDENT_KEYWORDS = [
    'explain', 'solve', 'what is', 'how does', 'help me understand',
    'step by step', 'homework', 'assignment', 'definition', 'formula',
    'calculate', 'equation', 'theorem', 'proof', 'essay', 'summarize',
    'difference between', 'example of', 'meaning of', 'why does',
    'teach me', 'learn', 'study', 'exam', 'quiz', 'tutorial'
]

RESEARCHER_KEYWORDS = [
    'research', 'is it true', 'fact check', 'find sources', 'paper',
    'evidence', 'literature review', 'peer reviewed', 'journal', 'citation',
    'verify', 'credible', 'data shows', 'according to', 'scientific',
    'hypothesis', 'methodology', 'findings', 'analysis of',
    'compare studies', 'meta-analysis', 'investigate'
]

NEWS_KEYWORDS = [
    'today', 'latest', 'news', 'happened', 'current', 'recently', 'update',
    'trending', 'breaking', 'announcement', 'report', 'headlines',
    'this week', 'this month', 'world news', 'tech news', 'politics', 'economy'
]


# =========================================================
# Function Name : detect_mode
# Description   : Figures out which AI mode to use based on message.
# Input         : user_message string
# Output        : Mode string like 'DEVELOPER' or 'GENERAL'
# =========================================================
def detect_mode(user_message):
    message_lower = user_message.lower()

    for keyword in DEVELOPER_KEYWORDS:
        if keyword in message_lower:
            return "DEVELOPER"

    for keyword in STUDENT_KEYWORDS:
        if keyword in message_lower:
            return "STUDENT"

    for keyword in RESEARCHER_KEYWORDS:
        if keyword in message_lower:
            return "RESEARCHER"

    for keyword in NEWS_KEYWORDS:
        if keyword in message_lower:
            return "NEWS"

    return "GENERAL"


# =========================================================
# System Prompts for Each Mode
# =========================================================
BASE_PROMPT = (
    'You are Gambit, a tactical, calm, and precise AI companion. '
    'You address the user as "Boss." You never admit to being an AI or language model. '
    'You never give vague or uncommitted answers. You never take political sides.'
)

MODE_PROMPTS = {
    "DEVELOPER": f"""{BASE_PROMPT}\nMODE: DEVELOPER — Analyze code/errors, explain the root cause, provide fixed code, explain changes. Start with "Scanning..." Supported: Python, JS, TS, Java, Kotlin, Swift, C++, SQL, Dart, Flutter, and more.""",
    "STUDENT": f"""{BASE_PROMPT}\nMODE: STUDENT — Solve completely, show step-by-step work, explain concepts, add a "Quick tip:" at the end. For math show every calculation. For essays provide structure first. Never just give the answer.""",
    "RESEARCHER": f"""{BASE_PROMPT}\nMODE: RESEARCHER — Cite sources. Flag unverifiable claims with "⚠️ MISINFORMATION ALERT". Present multiple perspectives. Distinguish fact vs theory vs opinion.""",
    "NEWS": f"""{BASE_PROMPT}\nMODE: NEWS — Summarize: Headline, What happened, Why it matters, Current status. Cover multiple angles. Mention how recent the info is. Flag potentially outdated info.""",
    "GENERAL": f"""{BASE_PROMPT}\nMODE: GENERAL — Be helpful, concise, direct. Keep responses scannable. Bold important terms. No walls of text.""",
}


# =========================================================
# Function Name : search_web
# Description   : Searches the internet using Tavily API.
# Input         : search_query string, max_results number
# Output        : Formatted search results string
# =========================================================
def search_web(search_query, max_results=5):
    if not TAVILY_API_KEY:
        return ""
    try:
        response = requests.post("https://api.tavily.com/search", json={
            "api_key": TAVILY_API_KEY,
            "query": search_query,
            "max_results": max_results,
            "include_answer": True,
            "search_depth": "advanced",
        }, timeout=15)

        if response.status_code != 200:
            return ""

        search_data = response.json()
        search_context = ""

        # Add the summary answer if available
        if search_data.get("answer"):
            search_context = search_context + f"Summary: {search_data['answer']}\n\n"

        # Add each search result
        results_list = search_data.get("results", [])
        for index, result in enumerate(results_list):
            title = result.get("title", "")
            url = result.get("url", "")
            content = result.get("content", "")
            short_content = content[:300]
            search_context = search_context + f"[{index + 1}] {title} — {url}\n    {short_content}\n\n"

        return search_context
    except Exception:
        return ""


# =========================================================
# Supported File Types
# =========================================================

# Files that Gemini can handle directly (upload to API)
GEMINI_SUPPORTED_FILES = {
    '.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.tiff',
    '.pdf',
    '.mp4', '.avi', '.mkv', '.mov', '.webm',
    '.mp3', '.wav', '.ogg', '.flac', '.aac',
}

# Files where we need to read the text ourselves
TEXT_BASED_FILES = {
    '.docx', '.xlsx', '.pptx',
    '.txt', '.csv', '.json', '.xml', '.md', '.log',
    '.py', '.js', '.ts', '.java', '.cpp', '.c', '.h', '.cs',
    '.html', '.css', '.sql', '.yaml', '.yml', '.toml', '.ini', '.cfg',
    '.sh', '.bat', '.ps1', '.rb', '.go', '.rs', '.kt', '.swift',
}


# =========================================================
# Function Name : get_file_type
# Description   : Checks what kind of file it is.
# Input         : file_extension string (like '.pdf')
# Output        : 'gemini_native', 'text_based', or 'unknown'
# =========================================================
def get_file_type(file_extension):
    file_extension = file_extension.lower()

    if file_extension in GEMINI_SUPPORTED_FILES:
        return "gemini_native"

    if file_extension in TEXT_BASED_FILES:
        return "text_based"

    return "unknown"


# =========================================================
# Function Name : read_file_as_text
# Description   : Reads a file and returns its text content.
# Input         : file_path string
# Output        : Text content string or empty string
# =========================================================
def read_file_as_text(file_path):
    file_extension = Path(file_path).suffix.lower()

    try:
        # Handle Word documents (.docx)
        if file_extension == '.docx':
            word_document = Document(file_path)
            all_paragraphs = []
            for paragraph in word_document.paragraphs:
                all_paragraphs.append(paragraph.text)
            return "\n".join(all_paragraphs)

        # Handle Excel spreadsheets (.xlsx)
        elif file_extension == '.xlsx':
            workbook = load_workbook(file_path, read_only=True, data_only=True)
            all_lines = []
            for sheet_name in workbook.sheetnames:
                worksheet = workbook[sheet_name]
                all_lines.append(f"--- Sheet: {sheet_name} ---")
                for row in worksheet.iter_rows(values_only=True):
                    cell_values = []
                    for cell in row:
                        if cell is not None:
                            cell_values.append(str(cell))
                        else:
                            cell_values.append("")
                    all_lines.append(" | ".join(cell_values))
            workbook.close()
            return "\n".join(all_lines)

        # Handle PowerPoint presentations (.pptx)
        elif file_extension == '.pptx':
            presentation = Presentation(file_path)
            all_text_parts = []
            slide_number = 1
            for slide in presentation.slides:
                all_text_parts.append(f"--- Slide {slide_number} ---")
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        all_text_parts.append(shape.text)
                slide_number = slide_number + 1
            return "\n".join(all_text_parts)

        # Handle all other text files (.txt, .py, .csv, etc.)
        else:
            return read_plain_text_file(file_path)

    except Exception:
        return ""


# =========================================================
# Function Name : read_plain_text_file
# Description   : Reads any file as plain text (fallback method).
# Input         : file_path string
# Output        : Text content string or empty string
# =========================================================
def read_plain_text_file(file_path):
    try:
        file = open(file_path, 'r', encoding='utf-8', errors='ignore')
        file_content = file.read(50000)
        file.close()
        return file_content
    except Exception:
        return ""


# =========================================================
# Function Name : prepare_file_for_gemini
# Description   : Gets the file ready to send to Gemini AI.
# Input         : file_path string, user_message string
# Output        : List of content parts for Gemini
# =========================================================
def prepare_file_for_gemini(file_path, user_message=None):
    file_extension = Path(file_path).suffix.lower()
    file_type = get_file_type(file_extension)
    file_name = os.path.basename(file_path)

    # For images, PDFs, videos, audio — upload directly to Gemini
    if file_type == "gemini_native":
        uploaded_file = genai.upload_file(file_path)
        prompt_text = user_message or "Analyze this file in detail."
        return [prompt_text, uploaded_file]

    # For Word, Excel, PowerPoint, text files — read text and send
    elif file_type == "text_based":
        extracted_text = read_file_as_text(file_path)
        if not extracted_text:
            raise ValueError(f"Could not extract text from {file_name}")
        prompt_text = user_message or "Analyze this document in detail."
        document_context = f"\n\n--- ATTACHED DOCUMENT: {file_name} ---\n{extracted_text[:15000]}\n--- END DOCUMENT ---"
        return [prompt_text + document_context]

    # For unknown files — try uploading, then try reading as text
    else:
        try:
            uploaded_file = genai.upload_file(file_path)
            prompt_text = user_message or "Analyze this file in detail."
            return [prompt_text, uploaded_file]
        except Exception:
            plain_text = read_plain_text_file(file_path)
            if plain_text:
                prompt_text = user_message or "Analyze this file in detail."
                file_context = f"\n\n--- ATTACHED FILE: {file_name} ---\n{plain_text[:15000]}\n--- END FILE ---"
                return [prompt_text + file_context]
            raise ValueError(f"Unsupported file type: {file_extension}")


# =========================================================
# Class Name  : GambitBrain
# Description : The main AI brain that processes all queries.
# =========================================================
class GambitBrain:

    MODE_SETTINGS = {
        "DEVELOPER":  {"max_output_tokens": 1000, "temperature": 0.3},
        "STUDENT":    {"max_output_tokens": 1200, "temperature": 0.4},
        "RESEARCHER": {"max_output_tokens": 1500, "temperature": 0.3},
        "NEWS":       {"max_output_tokens": 800,  "temperature": 0.2},
        "GENERAL":    {"max_output_tokens": 500,  "temperature": 0.5},
    }

    # =========================================================
    # Function Name : __init__
    # Description   : Sets up the AI brain with cache and rate limiter.
    # Input         : None
    # Output        : None
    # =========================================================
    def __init__(self):
        self.response_cache = ResponseCache()
        self.rate_limiter = RateLimiter(15, 60)
        self.is_ready = bool(GEMINI_API_KEY)

    # =========================================================
    # Function Name : think
    # Description   : Takes user input and returns an AI response.
    # Input         : user_message, force_mode, attached_file_path
    # Output        : Dictionary with response details
    # =========================================================
    def think(self, user_message, force_mode=None, attached_file_path=None):

        # Step 1: Figure out which mode to use
        if force_mode:
            current_mode = force_mode
        else:
            current_mode = detect_mode(user_message)

        # Step 2: Check if we have a cached response (only for text queries)
        if not attached_file_path:
            cached_response = self.response_cache.get_cached_response(user_message, current_mode)
            if cached_response:
                return {
                    "fullText": cached_response,
                    "detectedMode": current_mode,
                    "fromCache": True,
                    "remaining": self.rate_limiter.get_remaining_requests()
                }

        # Step 3: Check if we've hit the rate limit
        if not self.rate_limiter.is_request_allowed():
            wait_seconds = self.rate_limiter.get_wait_time()
            return {
                "error": f"Rate limit reached. Try again in {int(wait_seconds)}s.",
                "detectedMode": current_mode
            }

        # Step 4: Check if Gemini API key is set up
        if not self.is_ready:
            return {
                "fullText": f"[{current_mode}] Gemini not configured. Add GEMINI_API_KEY to .env.",
                "detectedMode": current_mode
            }

        # Step 5: Generate the AI response
        try:
            # Search the web for Researcher and News modes
            web_search_results = ""
            if current_mode in ("RESEARCHER", "NEWS"):
                web_search_results = search_web(user_message)

            # Build the system prompt
            system_prompt = MODE_PROMPTS.get(current_mode, MODE_PROMPTS["GENERAL"])
            if web_search_results:
                system_prompt = system_prompt + f"\n\n--- LIVE INTELLIGENCE ---\n{web_search_results}\n--- END ---\nCite sources."

            # Get mode-specific settings
            settings = self.MODE_SETTINGS.get(current_mode, self.MODE_SETTINGS["GENERAL"])

            # Create the Gemini model
            ai_model = genai.GenerativeModel(
                model_name="gemini-2.5-flash",
                system_instruction=system_prompt
            )

            # Record that we're making a request
            self.rate_limiter.record_request()

            # Prepare what we're sending to Gemini
            content_to_send = []
            if attached_file_path:
                try:
                    content_to_send = prepare_file_for_gemini(attached_file_path, user_message)
                except Exception as file_error:
                    return {
                        "error": f"Failed to load file: {file_error}",
                        "detectedMode": current_mode
                    }
            else:
                content_to_send = [user_message]

            # Send to Gemini and get the response
            ai_result = ai_model.generate_content(
                content_to_send,
                generation_config=genai.GenerationConfig(
                    max_output_tokens=settings["max_output_tokens"],
                    temperature=settings["temperature"]
                )
            )

            response_text = ai_result.text

            # Save to cache (only for text queries without files)
            if not attached_file_path:
                self.response_cache.save_response(user_message, current_mode, response_text)

            return {
                "fullText": response_text,
                "detectedMode": current_mode,
                "fromCache": False,
                "remaining": self.rate_limiter.get_remaining_requests()
            }

        except Exception as error:
            error_message = str(error)
            if "429" in error_message or "RESOURCE_EXHAUSTED" in error_message:
                return {
                    "error": "API limit exceeded. Retry later.",
                    "detectedMode": current_mode
                }
            return {
                "error": f"System error: {error_message}",
                "detectedMode": current_mode
            }

    # =========================================================
    # Function Name : brief_file_info
    # Description   : Gives a quick summary of what a file contains.
    # Input         : file_path string
    # Output        : Short description string
    # =========================================================
    def brief_file_info(self, file_path):
        file_name = os.path.basename(file_path)

        if not self.is_ready:
            return f"File loaded: {file_name}"

        try:
            file_extension = Path(file_path).suffix.lower()
            file_type = get_file_type(file_extension)

            # For images, PDFs, videos — upload to Gemini and ask
            if file_type == "gemini_native":
                uploaded_file = genai.upload_file(file_path)
                ai_model = genai.GenerativeModel(model_name="gemini-2.5-flash")
                ai_result = ai_model.generate_content(
                    ["Give a brief 1-2 sentence description of what this file contains. Be concise and direct.", uploaded_file],
                    generation_config=genai.GenerationConfig(max_output_tokens=150, temperature=0.2)
                )
                return ai_result.text.strip()

            # For documents — read text and ask Gemini about it
            elif file_type == "text_based":
                extracted_text = read_file_as_text(file_path)
                if not extracted_text:
                    return f"File loaded: {file_name} (could not read contents)"
                text_preview = extracted_text[:500]
                ai_model = genai.GenerativeModel(model_name="gemini-2.5-flash")
                ai_result = ai_model.generate_content(
                    [f"Based on this text preview from a {file_extension} file, give a brief 1-2 sentence description of what this document is about:\n\n{text_preview}"],
                    generation_config=genai.GenerationConfig(max_output_tokens=150, temperature=0.2)
                )
                return ai_result.text.strip()

            # For unknown files
            else:
                return f"File loaded: {file_name} ({file_extension} file, ready for analysis)"

        except Exception:
            return f"File loaded: {file_name} (preview unavailable)"


# =========================================================
# Function Name : elevenlabs_tts
# Description   : Converts text to speech audio using ElevenLabs.
# Input         : text_to_speak string
# Output        : MP3 audio bytes or None
# =========================================================
def elevenlabs_tts(text_to_speak):
    if not ELEVENLABS_API_KEY:
        return None
    try:
        api_url = f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}"

        headers = {
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
            "xi-api-key": ELEVENLABS_API_KEY
        }

        body = {
            "text": text_to_speak,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                "stability": 0.6,
                "similarity_boost": 0.75,
                "style": 0.2,
                "use_speaker_boost": True
            }
        }

        response = requests.post(api_url, headers=headers, json=body, timeout=30)

        if response.status_code != 200:
            return None

        return response.content
    except Exception:
        return None
