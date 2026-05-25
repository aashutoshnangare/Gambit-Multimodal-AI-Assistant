# =========================================================
#              Gambit AI / Application Orchestrator
# =========================================================
# Description  :
# This script wires together the desktop HUD interface,
# the AI intelligence engine, and the audio recording/playback
# systems into a single seamless application.
# =========================================================

import threading
import sys
import re

from ui_engine import GambitHUD
from ai_brain import GambitBrain
from audio_engine import AudioEngine


# =========================================================
# Class Name  : GambitApp
# Description : Main application that connects UI, AI, and Audio.
# =========================================================
class GambitApp:

    # =========================================================
    # Function Name : __init__
    # Description   : Sets up the AI brain, audio engine, and user interface.
    # Input         : None
    # Output        : None
    # =========================================================
    def __init__(self):
        self.ai_brain = GambitBrain()
        self.audio_engine = AudioEngine()
        self.user_interface = GambitHUD()

        # Connect UI actions to the functions in this app
        self.user_interface.on_send_message = self.process_text_message
        self.user_interface.on_mic_toggle = self.process_microphone_toggle
        self.user_interface.on_mode_change = self.process_mode_change
        self.user_interface.on_file_attach = self.process_file_attachment

        # Keep track of what the app is doing right now
        self.is_currently_recording = False
        self.currently_attached_file_path = None

        # Wait 3 seconds, then start listening for "Gambit"
        self.user_interface.after(3000, self.start_listening_for_wake_word)

    # =========================================================
    # Function Name : start_listening_for_wake_word
    # Description   : Tells the audio engine to listen for the wake word.
    # Input         : None
    # Output        : None
    # =========================================================
    def start_listening_for_wake_word(self):
        self.audio_engine.start_wake_word_listener(self.on_wake_word_detected)

    # =========================================================
    # Function Name : on_wake_word_detected
    # Description   : What to do when the user says "Gambit".
    # Input         : None
    # Output        : None
    # =========================================================
    def on_wake_word_detected(self):
        print("[System] Wake word detected")

        # Update the UI status safely from the background thread
        def update_ui_status():
            self.user_interface.set_status("listening")
        self.user_interface.after(0, update_ui_status)

        # If sound is on, say hello before recording
        if not self.user_interface.is_muted:
            self.audio_engine.speak(
                "Greetings Boss. Gambit online. All modes standing by.",
                callback=self.start_recording_user_voice
            )
        else:
            self.start_recording_user_voice()

    # =========================================================
    # Function Name : process_microphone_toggle
    # Description   : Triggered when the user clicks the microphone button.
    # Input         : None
    # Output        : None
    # =========================================================
    def process_microphone_toggle(self):
        if self.is_currently_recording:
            return

        if self.user_interface.current_status == "idle":
            # Safely update the UI to show we are listening
            def update_ui_to_listening():
                self.user_interface.set_status("listening")
            self.user_interface.after(0, update_ui_to_listening)

            self.start_recording_user_voice()

    # =========================================================
    # Function Name : start_recording_user_voice
    # Description   : Records user's voice and sends it to the AI.
    # Input         : None
    # Output        : None
    # =========================================================
    def start_recording_user_voice(self):
        self.is_currently_recording = True

        # Stop the background wake word listener while recording
        self.audio_engine.stop_wake_word_listener()

        # Record speech up to 10 seconds (or 30 seconds phrase limit)
        transcribed_text = self.audio_engine.record_speech(timeout=10, phrase_limit=30)
        self.is_currently_recording = False

        if transcribed_text.strip():
            # If we heard words, show them on screen and send to AI
            def update_text_box():
                self.user_interface.set_live_transcript(transcribed_text)
            self.user_interface.after(0, update_text_box)

            self.process_text_message(transcribed_text)
        else:
            # If we heard nothing, just go back to idle
            def reset_ui():
                self.user_interface.set_status("idle")
                self.user_interface.set_live_transcript("")
            self.user_interface.after(0, reset_ui)

        # Start listening for the wake word again
        self.audio_engine.start_wake_word_listener(self.on_wake_word_detected)

    # =========================================================
    # Function Name : process_file_attachment
    # Description   : Triggered when the user picks a file to attach.
    # Input         : file_path_string
    # Output        : None
    # =========================================================
    def process_file_attachment(self, file_path_string):
        self.currently_attached_file_path = file_path_string
        file_name = file_path_string.split("\\")[-1].split("/")[-1]

        def update_ui_scanning():
            self.user_interface.add_message("assistant", f"📎 Scanning file: {file_name}...")
            self.user_interface.set_status("thinking")
        self.user_interface.after(0, update_ui_scanning)

        # Analyze the file in the background so the app doesn't freeze
        def analyze_file_in_background():
            brief_description = self.ai_brain.brief_file_info(file_path_string)

            def show_results():
                self.user_interface.add_message("assistant", f"📎 {file_name}\n{brief_description}\n\nFile ready — send a message to analyze it.")
                self.user_interface.set_status("idle")
            self.user_interface.after(0, show_results)

        analysis_thread = threading.Thread(target=analyze_file_in_background, daemon=True)
        analysis_thread.start()

    # =========================================================
    # Function Name : process_text_message
    # Description   : Sends user's text and attached file to the AI brain.
    # Input         : user_text_string
    # Output        : None
    # =========================================================
    def process_text_message(self, user_text_string):
        def set_thinking_status():
            self.user_interface.set_status("thinking")
        self.user_interface.after(0, set_thinking_status)

        current_forced_mode = self.user_interface.forced_mode
        file_to_analyze = self.currently_attached_file_path

        # Clear the attached file now that we are using it
        self.currently_attached_file_path = None

        # Ask the AI brain to think about the message and file
        ai_result = self.ai_brain.think(user_text_string, force_mode=current_forced_mode, attached_file_path=file_to_analyze)

        if ai_result.get("error"):
            def show_error():
                self.user_interface.show_error(ai_result["error"])
            self.user_interface.after(0, show_error)
            return

        ai_response_text = ai_result.get("fullText", "No response from core.")
        detected_ai_mode = ai_result.get("detectedMode", "GENERAL")

        # Update the UI with the AI's response and mode
        def show_response():
            self.user_interface.set_mode(detected_ai_mode)
            self.user_interface.add_message("assistant", ai_response_text, mode=detected_ai_mode)
            self.user_interface.set_status("speaking")
        self.user_interface.after(0, show_response)

        # Speak the response if not muted
        if not self.user_interface.is_muted:
            # Clean up weird characters before speaking (like *, #, _, etc)
            clean_text_for_speaking = re.sub(r'[*#_~`>\[\]()]', '', ai_response_text)

            def when_done_speaking():
                self.user_interface.after(0, self.cleanup_after_speaking)

            self.audio_engine.speak(clean_text_for_speaking, callback=when_done_speaking)
        else:
            # If muted, just pretend we spoke for 2 seconds then clean up
            self.user_interface.after(2000, self.cleanup_after_speaking)

    # =========================================================
    # Function Name : cleanup_after_speaking
    # Description   : Resets the UI back to idle after AI is done talking.
    # Input         : None
    # Output        : None
    # =========================================================
    def cleanup_after_speaking(self):
        self.user_interface.set_status("idle")
        self.user_interface.set_live_transcript("")

    # =========================================================
    # Function Name : process_mode_change
    # Description   : Triggered if the user clicks a different mode button.
    # Input         : new_mode_string
    # Output        : None
    # =========================================================
    def process_mode_change(self, new_mode_string):
        pass

    # =========================================================
    # Function Name : start_application
    # Description   : The main loop that keeps the app running.
    # Input         : None
    # Output        : None
    # =========================================================
    def start_application(self):
        print("\n-------------------------------------------")
        print("  GAMBIT v4.0.0 - Stealth Desktop Edition")
        print("-------------------------------------------")

        if self.ai_brain.is_ready:
            print("  Gemini AI:   ENABLED")
        else:
            print("  Gemini AI:   DISABLED")

        if self.audio_engine:
            print("  ElevenLabs:  ENABLED")
        else:
            print("  ElevenLabs:  DISABLED")

        print("  Modes:       DEVELOPER | STUDENT | RESEARCHER | NEWS | GENERAL")
        print("-------------------------------------------\n")

        try:
            self.user_interface.mainloop()
        except KeyboardInterrupt:
            # Handle Ctrl+C gracefully
            pass
        finally:
            # Clean up the audio threads when the app closes
            self.audio_engine.stop_wake_word_listener()
            self.audio_engine.stop_speaking()


# =========================================================
# Application Entry Point
# =========================================================
if __name__ == "__main__":
    app = GambitApp()
    app.start_application()
