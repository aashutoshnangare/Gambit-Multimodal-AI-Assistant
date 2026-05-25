# =========================================================
#              audio_engine.py / Voice Engine
# =========================================================
# Description  :
# Handles microphone capture via sounddevice, speech-to-text
# via Google Speech API, wake word detection ("gambit"), and
# TTS playback via ElevenLabs and Windows MediaPlayer.
# =========================================================

import os
import io
import time
import wave
import json
import tempfile
import threading
import subprocess

import numpy as np
import sounddevice as sd
import requests as http_requests
import speech_recognition as sr

import pyttsx3

from ai_brain import elevenlabs_tts


# =========================================================
# Function Name : record_microphone_audio
# Description   : Records audio from microphone and returns WAV bytes.
# Input         : duration_seconds, sample_rate
# Output        : WAV audio bytes or None
# =========================================================
def record_microphone_audio(duration_seconds=5, sample_rate=16000):
    try:
        # Record audio from microphone
        total_frames = int(duration_seconds * sample_rate)
        recorded_audio = sd.rec(total_frames, samplerate=sample_rate,
                                channels=1, dtype='int16', blocking=True)
        sd.wait()

        # Convert to WAV format
        audio_buffer = io.BytesIO()
        with wave.open(audio_buffer, 'wb') as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(recorded_audio.tobytes())
        audio_buffer.seek(0)
        return audio_buffer.read()
    except Exception:
        return None


# =========================================================
# Function Name : transcribe_with_google_api
# Description   : Sends audio to Google Speech API for transcription.
# Input         : wav_audio_bytes
# Output        : Transcribed text string
# =========================================================
def transcribe_with_google_api(wav_audio_bytes):
    if not wav_audio_bytes:
        return ""
    try:
        api_url = "http://www.google.com/speech-api/v2/recognize"
        api_params = {
            "client": "chromium",
            "lang": "en-US",
            "key": "AIzaSyBOti4mM-6x9WDnZIjIeyEU21OpBXqWBgw",
        }
        api_headers = {"Content-Type": "audio/l16; rate=16000;"}

        # Extract raw PCM audio data from WAV
        audio_buffer = io.BytesIO(wav_audio_bytes)
        with wave.open(audio_buffer, 'rb') as wav_file:
            pcm_audio_data = wav_file.readframes(wav_file.getnframes())

        # Send to Google API
        response = http_requests.post(api_url, params=api_params,
                                      headers=api_headers,
                                      data=pcm_audio_data, timeout=10)

        if response.status_code != 200:
            return ""

        # Parse the response to find the transcript
        response_lines = response.text.strip().split("\n")
        for line in response_lines:
            try:
                parsed_data = json.loads(line)
                results_list = parsed_data.get("result", [])
                for single_result in results_list:
                    alternatives = single_result.get("alternative", [])
                    if alternatives:
                        transcript = alternatives[0].get("transcript", "")
                        return transcript
            except Exception:
                continue
        return ""
    except Exception:
        return ""


# =========================================================
# Function Name : transcribe_with_speech_recognition
# Description   : Uses the speech_recognition library to transcribe.
# Input         : wav_audio_bytes
# Output        : Transcribed text string
# =========================================================
def transcribe_with_speech_recognition(wav_audio_bytes):
    try:
        recognizer = sr.Recognizer()

        audio_buffer = io.BytesIO(wav_audio_bytes)
        with sr.AudioFile(audio_buffer) as audio_source:
            audio_data = recognizer.record(audio_source)

        transcribed_text = recognizer.recognize_google(audio_data)
        return transcribed_text
    except Exception:
        return ""


# =========================================================
# Class Name  : AudioEngine
# Description : Handles all voice input and output for the app.
# =========================================================
class AudioEngine:

    WAKE_WORDS = ["gambit", "hey gambit", "hey gamber", "hey gambet", "hey combat"]

    # =========================================================
    # Function Name : __init__
    # Description   : Sets up the offline TTS engine and tracking flags.
    # Input         : None
    # Output        : None
    # =========================================================
    def __init__(self):
        # Set up the offline text-to-speech engine
        self.tts_engine = pyttsx3.init()
        available_voices = self.tts_engine.getProperty('voices')
        for voice in available_voices:
            if 'female' in voice.name.lower() or 'zira' in voice.name.lower():
                self.tts_engine.setProperty('voice', voice.id)
                break
        self.tts_engine.setProperty('rate', 175)
        self.tts_engine.setProperty('volume', 0.9)

        # Tracking flags
        self.is_listening_for_wake_word = False
        self.is_recording = False
        self.is_speaking = False

        # Wake word listener thread
        self.wake_word_thread = None
        self.stop_wake_listener_flag = threading.Event()
        self.on_wake_word_detected = None

    # =========================================================
    # Function Name : start_wake_word_listener
    # Description   : Starts listening for the wake word in background.
    # Input         : callback_function (called when wake word heard)
    # Output        : None
    # =========================================================
    def start_wake_word_listener(self, callback_function):
        self.on_wake_word_detected = callback_function
        self.stop_wake_listener_flag.clear()
        self.is_listening_for_wake_word = True
        self.wake_word_thread = threading.Thread(target=self.wake_word_loop, daemon=True)
        self.wake_word_thread.start()

    # =========================================================
    # Function Name : stop_wake_word_listener
    # Description   : Stops the wake word listener thread.
    # Input         : None
    # Output        : None
    # =========================================================
    def stop_wake_word_listener(self):
        self.stop_wake_listener_flag.set()
        self.is_listening_for_wake_word = False

    # =========================================================
    # Function Name : wake_word_loop
    # Description   : Keeps listening for the wake word until stopped.
    # Input         : None
    # Output        : None
    # =========================================================
    def wake_word_loop(self):
        while not self.stop_wake_listener_flag.is_set():
            try:
                # Record a short audio clip
                audio_clip = record_microphone_audio(duration_seconds=3, sample_rate=16000)
                if not audio_clip:
                    time.sleep(0.5)
                    continue

                # Check if there's enough sound (skip silence)
                audio_buffer = io.BytesIO(audio_clip)
                with wave.open(audio_buffer, 'rb') as wav_file:
                    raw_frames = wav_file.readframes(wav_file.getnframes())
                    audio_samples = np.frombuffer(raw_frames, dtype=np.int16)
                    sound_energy = np.abs(audio_samples).mean()

                if sound_energy < 200:
                    continue

                # Try to transcribe what was said
                spoken_text = transcribe_with_speech_recognition(audio_clip)
                if not spoken_text:
                    continue

                # Check if any wake word was spoken
                spoken_text_lower = spoken_text.lower()
                wake_word_found = False
                for wake_word in self.WAKE_WORDS:
                    if wake_word in spoken_text_lower:
                        wake_word_found = True
                        break

                if wake_word_found:
                    if self.on_wake_word_detected:
                        self.on_wake_word_detected()
                    self.stop_wake_listener_flag.wait(timeout=30)

            except Exception:
                time.sleep(1)

    # =========================================================
    # Function Name : record_speech
    # Description   : Records the user speaking and returns the text.
    # Input         : timeout_seconds, phrase_time_limit
    # Output        : Transcribed text string
    # =========================================================
    def record_speech(self, timeout=10, phrase_limit=30):
        self.is_recording = True
        try:
            # Record audio
            record_duration = min(timeout, phrase_limit)
            audio_data = record_microphone_audio(duration_seconds=record_duration, sample_rate=16000)
            if not audio_data:
                return ""

            # Convert speech to text
            transcribed_text = transcribe_with_speech_recognition(audio_data)
            if transcribed_text:
                return transcribed_text
            else:
                return ""
        except Exception:
            return ""
        finally:
            self.is_recording = False

    # =========================================================
    # Function Name : speak
    # Description   : Speaks the text out loud using ElevenLabs or offline.
    # Input         : text_to_speak string, callback_when_done function
    # Output        : None
    # =========================================================
    def speak(self, text_to_speak, callback=None):

        def speaking_thread():
            self.is_speaking = True
            try:
                # Try ElevenLabs first (online, high quality)
                mp3_audio = elevenlabs_tts(text_to_speak)
                if mp3_audio:
                    self.play_mp3_audio(mp3_audio, text_to_speak)
                else:
                    self.speak_offline(text_to_speak)
            except Exception:
                self.speak_offline(text_to_speak)
            finally:
                self.is_speaking = False
                if callback:
                    callback()

        voice_thread = threading.Thread(target=speaking_thread, daemon=True)
        voice_thread.start()

    # =========================================================
    # Function Name : play_mp3_audio
    # Description   : Plays MP3 audio bytes using PowerShell.
    # Input         : mp3_bytes, fallback_text
    # Output        : None
    # =========================================================
    def play_mp3_audio(self, mp3_bytes, fallback_text=""):
        try:
            # Save MP3 to a temporary file
            temp_file = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
            temp_file.write(mp3_bytes)
            temp_file.close()

            # Set up PowerShell to run hidden (no window popup)
            startup_info = subprocess.STARTUPINFO()
            startup_info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup_info.wShowWindow = 0

            # Play the audio using PowerShell MediaPlayer
            powershell_command = (
                f'Add-Type -AssemblyName presentationCore; '
                f'$m = New-Object System.Windows.Media.MediaPlayer; '
                f'$m.Open([uri]"{temp_file.name}"); '
                f'Start-Sleep -Milliseconds 500; '
                f'$m.Play(); '
                f'while($m.Position -lt $m.NaturalDuration.TimeSpan) {{ Start-Sleep -Milliseconds 200 }}; '
                f'Start-Sleep -Milliseconds 500; '
                f'$m.Close()'
            )

            process = subprocess.Popen(
                ['powershell', '-c', powershell_command],
                startupinfo=startup_info,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            process.wait(timeout=120)

            # Clean up the temporary file
            try:
                os.unlink(temp_file.name)
            except Exception:
                pass
        except Exception:
            self.speak_offline(fallback_text)

    # =========================================================
    # Function Name : speak_offline
    # Description   : Uses the offline pyttsx3 engine as fallback.
    # Input         : text_to_speak string
    # Output        : None
    # =========================================================
    def speak_offline(self, text_to_speak):
        try:
            self.tts_engine.say(text_to_speak)
            self.tts_engine.runAndWait()
        except Exception:
            pass

    # =========================================================
    # Function Name : stop_speaking
    # Description   : Stops any audio that is currently playing.
    # Input         : None
    # Output        : None
    # =========================================================
    def stop_speaking(self):
        try:
            self.is_speaking = False
            self.tts_engine.stop()
        except Exception:
            pass
