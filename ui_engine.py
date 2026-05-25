# =========================================================
#              ui_engine.py / Desktop HUD Interface
# =========================================================
# Description  :
# A premium, dark, futuristic dashboard interface matching
# the user's provided UI design.
# =========================================================

import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog
from datetime import datetime
import threading
import math
import random
import psutil
import re

# =========================================================
# UI Color Palette & Dictionaries
# =========================================================
COLOR_THEME = {
    "background_darkest":  "#0f121a",
    "background_panel":    "#161a25",
    "background_sidebar":  "#11141e",
    "background_input":    "#0a0d14",
    "border_cyan":         "#00d2ff",
    "border_dim":          "#2a3b4c",
    "border_purple":       "#7a22ff",
    "text_cyan":           "#00d2ff",
    "text_white":          "#ffffff",
    "text_dim":            "#7a8a9a",
    "text_green":          "#00ff88",
    "accent_cyan":         "#00d2ff",
    "accent_purple":       "#7a22ff",
}

AI_MODE_COLORS = {
    "DEVELOPER":  {"primary": "#00d2ff", "secondary": "#7a22ff"},
    "STUDENT":    {"primary": "#00ff88", "secondary": "#00d2ff"},
    "RESEARCHER": {"primary": "#7a22ff", "secondary": "#ff007f"},
    "NEWS":       {"primary": "#ff9100", "secondary": "#ff007f"},
    "GENERAL":    {"primary": "#00d2ff", "secondary": "#7a22ff"},
}

STATUS_MESSAGES = {
    "idle":      "Awaiting command, Sir",
    "listening": "Listening to voice input...",
    "thinking":  "Processing query...",
    "speaking":  "Transmitting response...",
    "error":     "System Error",
}


# =========================================================
# Class Name  : NeuralVisualizer
# Description : Audio Waveform Visualizer in the center
# =========================================================
class NeuralVisualizer(tk.Canvas):
    def __init__(self, parent_widget, width=500, height=350, **kwargs):
        super().__init__(parent_widget, width=width, height=height, bg=COLOR_THEME["background_panel"], highlightthickness=0, **kwargs)
        self.canvas_width = width
        self.canvas_height = height
        self.is_active = False
        self.current_mode = "idle"
        self.animation_phase = 0.0
        
        self.primary_color = COLOR_THEME["accent_cyan"]
        self.secondary_color = COLOR_THEME["border_dim"]
        
        self.number_of_bars = 45
        self.bar_thickness = 3
        self.space_between_bars = 7
        
        self.bind("<Configure>", self.handle_resize)
        self.animate_loop()
        
    def handle_resize(self, event):
        if event.width > 10 and event.height > 10:
            self.canvas_width = event.width
            self.canvas_height = event.height

    def set_mode(self, mode_string):
        self.current_mode = mode_string
        if mode_string == "speaking" or mode_string == "listening" or mode_string == "thinking":
            self.is_active = True
        else:
            self.is_active = False

    def animate_loop(self):
        # Stop animating if the window is closed
        if not self.winfo_exists():
            return
            
        if self.is_active:
            self.animation_phase = self.animation_phase + 0.25
        else:
            self.animation_phase = self.animation_phase + 0.02

        # Clear the canvas for the next frame
        self.delete("all")
        
        center_x = self.canvas_width / 2
        center_y = self.canvas_height / 2
        
        # Draw the big background circle
        circle_radius = min(self.canvas_width, self.canvas_height) * 0.4
        self.create_oval(
            center_x - circle_radius, center_y - circle_radius,
            center_x + circle_radius, center_y + circle_radius,
            outline=self.secondary_color, width=2
        )
        
        total_width_of_all_bars = self.number_of_bars * self.space_between_bars
        start_x_position = center_x - (total_width_of_all_bars / 2)
        
        # Draw each bar
        for index in range(self.number_of_bars):
            normalized_x = (index / (self.number_of_bars - 1)) * 2 - 1
            
            # Math to make a double diamond shape
            distance_from_center1 = abs(normalized_x + 0.35)
            distance_from_center2 = abs(normalized_x - 0.35)
            
            height_multiplier1 = max(0, 1 - (distance_from_center1 * 3))
            height_multiplier2 = max(0, 1 - (distance_from_center2 * 3))
            final_height_multiplier = max(height_multiplier1, height_multiplier2)
            
            # Make it bounce if active
            if self.is_active:
                noise_value = math.sin(self.animation_phase * 1.5 + index * 0.5) * math.cos(self.animation_phase * 0.8 + index * 0.2)
                amplitude = final_height_multiplier * (0.6 + (noise_value * 0.4))
            else:
                amplitude = 0
                
            bar_height = amplitude * circle_radius * 0.8
            if bar_height < 2:
                bar_height = 2
            
            x_position = start_x_position + (index * self.space_between_bars)
            
            if final_height_multiplier > 0.05:
                bar_color = self.primary_color
            else:
                bar_color = self.secondary_color
            
            self.create_line(
                x_position, center_y - (bar_height / 2),
                x_position, center_y + (bar_height / 2),
                fill=bar_color, width=self.bar_thickness, capstyle=tk.ROUND
            )

        # Call this function again after 30 milliseconds
        self.after(30, self.animate_loop)


# =========================================================
# Class Name  : MicVisualizer
# Description : Concentric circles for mic status on the left
# =========================================================
class MicVisualizer(tk.Canvas):
    def __init__(self, parent_widget, width=150, height=150, **kwargs):
        super().__init__(parent_widget, width=width, height=height, bg=COLOR_THEME["background_panel"], highlightthickness=0, **kwargs)
        self.canvas_width = width
        self.canvas_height = height
        self.animation_phase = 0
        self.is_active = False
        self.primary_color = COLOR_THEME["accent_cyan"]
        self.animate_loop()
        
    def set_active(self, active_boolean):
        self.is_active = active_boolean
        
    def animate_loop(self):
        if not self.winfo_exists():
            return
            
        self.delete("all")
        self.animation_phase = self.animation_phase + 0.1
        
        center_x = self.canvas_width / 2
        center_y = self.canvas_height / 2
        
        # Calculate circle sizes
        radius1 = 40
        radius2 = 55
        
        if self.is_active:
            radius1 = radius1 + (math.sin(self.animation_phase * 2) * 5)
            radius2 = radius2 + (math.cos(self.animation_phase * 2.5) * 8)
        
        # Draw the two circles
        self.create_oval(
            center_x - radius1, center_y - radius1,
            center_x + radius1, center_y + radius1,
            outline=self.primary_color, width=2
        )
        self.create_oval(
            center_x - radius2, center_y - radius2,
            center_x + radius2, center_y + radius2,
            outline=COLOR_THEME["border_dim"], width=4, dash=(10, 10)
        )
        
        # Draw a Fake Mic Icon in the middle
        self.create_rectangle(
            center_x - 6, center_y - 15,
            center_x + 6, center_y + 5,
            fill=self.primary_color, outline=self.primary_color, width=2
        )
        self.create_arc(
            center_x - 15, center_y - 10,
            center_x + 15, center_y + 20,
            start=180, extent=180, outline=self.primary_color, width=2, style=tk.ARC
        )
        self.create_line(center_x, center_y + 20, center_x, center_y + 30, fill=self.primary_color, width=2)
        self.create_line(center_x - 10, center_y + 30, center_x + 10, center_y + 30, fill=self.primary_color, width=2)
        
        # Call this function again after 50 milliseconds
        self.after(50, self.animate_loop)


# =========================================================
# Class Name  : GambitHUD
# Description : The main Gambit Dashboard window.
# =========================================================
class GambitHUD(ctk.CTk):

    def __init__(self):
        super().__init__()

        # Setup the main window properties
        ctk.set_appearance_mode("dark")
        self.title("GAMBIT - AI DESKTOP SYSTEM v1.2")
        self.geometry("1200x800")
        self.minsize(1000, 650)
        self.configure(fg_color=COLOR_THEME["background_darkest"])

        # Default values
        self.current_mode = "GENERAL"
        self.current_status = "idle"
        self.is_muted = False
        self.forced_mode = None

        # These will hold functions that we want to call when buttons are clicked
        self.on_send_message = None
        self.on_mic_toggle = None
        self.on_mode_change = None
        self.on_file_attach = None

        # Build all the buttons and panels on the screen
        self.build_user_interface()

        # Center the window on the screen
        self.update_idletasks()
        window_width = self.winfo_width()
        window_height = self.winfo_height()
        screen_x = (self.winfo_screenwidth() // 2) - (window_width // 2)
        screen_y = (self.winfo_screenheight() // 2) - (window_height // 2)
        self.geometry(f"{window_width}x{window_height}+{screen_x}+{screen_y}")

    def build_user_interface(self):
        # ---------------------------------------------------------
        # 1. Header Area (Top Bar)
        # ---------------------------------------------------------
        self.header_panel = ctk.CTkFrame(self, height=40, fg_color=COLOR_THEME["background_panel"], corner_radius=0)
        self.header_panel.pack(fill="x", side="top")
        self.header_panel.pack_propagate(False)

        self.title_label = ctk.CTkLabel(
            self.header_panel, 
            text="  \u2b22 GAMBIT - AI DESKTOP SYSTEM v1.2", 
            font=ctk.CTkFont(family="Consolas", size=14, weight="bold"),
            text_color=COLOR_THEME["text_cyan"]
        )
        self.title_label.pack(side="left", padx=10)

        # ---------------------------------------------------------
        # 2. Sidebar Area (Left edge)
        # ---------------------------------------------------------
        self.sidebar_panel = ctk.CTkFrame(self, width=80, fg_color=COLOR_THEME["background_sidebar"], corner_radius=0)
        self.sidebar_panel.pack(fill="y", side="left")
        self.sidebar_panel.pack_propagate(False)
        
        self.sidebar_buttons_dict = {}
        sidebar_button_names = ["Core", "Modules", "Activity", "Settings", "Profile"]
        
        for button_name in sidebar_button_names:
            new_button = ctk.CTkButton(
                self.sidebar_panel, 
                text=f"\n{button_name}", 
                width=70, 
                height=70,
                fg_color=COLOR_THEME["background_sidebar"],
                hover_color="#1a2533",
                text_color=COLOR_THEME["text_dim"],
                font=ctk.CTkFont(size=11), 
                corner_radius=0,
                border_color=COLOR_THEME["background_sidebar"],
                border_width=0,
                command=lambda name=button_name: self.handle_sidebar_button_click(name)
            )
            new_button.pack(pady=5, padx=5)
            self.sidebar_buttons_dict[button_name] = new_button

        # ---------------------------------------------------------
        # 3. Main Content Area (Rest of the window)
        # ---------------------------------------------------------
        self.main_content_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_content_area.pack(fill="both", expand=True, side="left", padx=15, pady=15)
        
        # Split into 3 columns (left, center, right)
        self.main_content_area.grid_columnconfigure(0, weight=1, uniform="col")
        self.main_content_area.grid_columnconfigure(1, weight=3, uniform="col")
        self.main_content_area.grid_columnconfigure(2, weight=1, uniform="col")
        self.main_content_area.grid_rowconfigure(0, weight=1)
        
        # ==================== LEFT COLUMN ====================
        left_column = ctk.CTkFrame(self.main_content_area, fg_color="transparent")
        left_column.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        
        # Mic Box
        mic_box_panel = self.create_rounded_panel(left_column, height=180)
        mic_box_panel.pack(fill="x", pady=(0, 10))
        self.microphone_visualizer = MicVisualizer(mic_box_panel, width=200, height=150)
        self.microphone_visualizer.pack(expand=True)
        
        # Stats Boxes (CPU, RAM, Temp)
        self.temp_panel, self.temp_label, self.temp_progress = self.create_statistic_box(left_column, "CORE TEMP: 42°C", 0.6)
        self.temp_panel.pack(fill="x", pady=(0, 10))
        
        self.cpu_panel, self.cpu_label, self.cpu_progress = self.create_statistic_box(left_column, "CPU: 18%", 0.18)
        self.cpu_panel.pack(fill="x", pady=(0, 10))
        
        self.ram_panel, self.ram_label, self.ram_progress = self.create_statistic_box(left_column, "MEM: 4.1GB/16GB", 0.25)
        self.ram_panel.pack(fill="x", pady=(0, 10))
        
        # AI Output Box
        ai_output_panel = self.create_rounded_panel(left_column)
        ai_output_panel.pack(fill="both", expand=True)
        
        self.ai_output_header = ctk.CTkLabel(
            ai_output_panel, 
            text="AI Output", 
            text_color=COLOR_THEME["accent_cyan"], 
            anchor="w", 
            font=ctk.CTkFont(weight="bold")
        )
        self.ai_output_header.pack(fill="x", padx=10, pady=(5,0))
        
        self.ai_output_textbox = ctk.CTkTextbox(
            ai_output_panel, 
            fg_color="transparent", 
            text_color=COLOR_THEME["text_white"], 
            font=ctk.CTkFont(family="Segoe UI", size=13), 
            wrap="word"
        )
        self.ai_output_textbox.pack(expand=True, fill="both", padx=5, pady=(0,5))
        self.ai_output_textbox.insert("end", "Awaiting query...\n")
        self.ai_output_textbox.configure(state="disabled")

        # ==================== CENTER COLUMN ====================
        center_column = ctk.CTkFrame(self.main_content_area, fg_color="transparent")
        center_column.grid(row=0, column=1, sticky="nsew", padx=10)
        
        # Log Terminal (Top)
        self.log_terminal_panel = ctk.CTkFrame(
            center_column, 
            fg_color=COLOR_THEME["background_panel"], 
            border_color=COLOR_THEME["border_cyan"], 
            border_width=2, 
            corner_radius=10
        )
        self.log_terminal_panel.pack(fill="x", pady=(0, 15), ipady=5)
        
        self.system_status_label = ctk.CTkLabel(
            self.log_terminal_panel, 
            text="G.A.M.B.I.T. System Status: ACTIVE // Waiting for input...", 
            font=ctk.CTkFont(family="Consolas", size=14, weight="bold"),
            text_color=COLOR_THEME["text_cyan"], 
            anchor="w"
        )
        self.system_status_label.pack(fill="x", padx=15, pady=(10, 5))
        
        self.log_textbox = ctk.CTkTextbox(
            self.log_terminal_panel, 
            height=100, 
            fg_color="transparent", 
            text_color=COLOR_THEME["text_dim"], 
            font=ctk.CTkFont(family="Consolas", size=12)
        )
        self.log_textbox.pack(fill="x", padx=10, pady=5)
        
        current_time = datetime.now().strftime('%H:%M:%S')
        self.log_textbox.insert("end", f"[{current_time}] System initialized.\n")
        self.log_textbox.configure(state="disabled")
        
        # Neural Waveform Visualizer (Middle)
        center_animation_panel = ctk.CTkFrame(
            center_column, 
            fg_color=COLOR_THEME["background_panel"], 
            border_color=COLOR_THEME["border_dim"], 
            border_width=1, 
            corner_radius=10
        )
        center_animation_panel.pack(fill="both", expand=True, pady=(0, 15))
        
        self.main_neural_visualizer = NeuralVisualizer(center_animation_panel, width=500, height=350)
        self.main_neural_visualizer.pack(expand=True, fill="both", padx=20, pady=20)
        
        self.state_label = ctk.CTkLabel(
            center_animation_panel, 
            text="Awaiting command, Sir", 
            font=ctk.CTkFont(family="Segoe UI", size=18),
            text_color=COLOR_THEME["text_cyan"]
        )
        self.state_label.pack(pady=15)
        
        # User Input Area (Bottom)
        input_container = ctk.CTkFrame(center_column, height=60, fg_color="transparent")
        input_container.pack(fill="x")
        
        self.user_text_input = ctk.CTkEntry(
            input_container, 
            height=45, 
            fg_color=COLOR_THEME["background_panel"],
            border_color=COLOR_THEME["border_cyan"], 
            border_width=2,
            text_color=COLOR_THEME["text_white"], 
            placeholder_text="Type query or activate voice...",
            font=ctk.CTkFont(size=14), 
            corner_radius=8
        )
        self.user_text_input.pack(side="left", fill="x", expand=True, padx=(0, 10))
        # Pressing Enter also sends the message
        self.user_text_input.bind("<Return>", lambda event: self.handle_send_button_click())
        
        self.send_button = ctk.CTkButton(
            input_container, 
            text="SEND", 
            width=80, 
            height=45,
            fg_color=COLOR_THEME["accent_cyan"], 
            hover_color="#00a8cc",
            text_color=COLOR_THEME["background_darkest"], 
            font=ctk.CTkFont(weight="bold"),
            corner_radius=8, 
            command=self.handle_send_button_click
        )
        self.send_button.pack(side="left", padx=(0, 10))
        
        self.mic_button = ctk.CTkButton(
            input_container, 
            text="\U0001F3A4", # Microphone emoji
            width=45, 
            height=45,
            fg_color="transparent", 
            hover_color=COLOR_THEME["background_panel"],
            border_color=COLOR_THEME["border_cyan"], 
            border_width=2,
            text_color=COLOR_THEME["text_cyan"], 
            font=ctk.CTkFont(size=18),
            corner_radius=8, 
            command=self.handle_microphone_button_click
        )
        self.mic_button.pack(side="left")
        
        self.attach_file_button = ctk.CTkButton(
            input_container, 
            text="\U0001F4CE", # Paperclip emoji
            width=45, 
            height=45,
            fg_color="transparent", 
            hover_color=COLOR_THEME["background_panel"],
            border_color=COLOR_THEME["border_cyan"], 
            border_width=2,
            text_color=COLOR_THEME["text_cyan"], 
            font=ctk.CTkFont(size=18),
            corner_radius=8, 
            command=self.handle_attach_file_button_click
        )
        self.attach_file_button.pack(side="left", padx=(10, 0))


        # ==================== RIGHT COLUMN ====================
        right_column = ctk.CTkFrame(self.main_content_area, fg_color="transparent")
        right_column.grid(row=0, column=2, sticky="nsew", padx=(10, 0))
        
        # Active Processes Box
        active_processes_panel = self.create_rounded_panel(right_column)
        active_processes_panel.pack(fill="both", expand=True, pady=(0, 10))
        
        ctk.CTkLabel(
            active_processes_panel, 
            text="Active Processes", 
            text_color=COLOR_THEME["text_white"], 
            anchor="w"
        ).pack(fill="x", padx=10, pady=(10, 5))
        
        self.active_processes_labels = []
        for _ in range(7):
            label = ctk.CTkLabel(
                active_processes_panel, 
                text="", 
                text_color=COLOR_THEME["text_dim"], 
                anchor="w"
            )
            label.pack(fill="x", padx=15, pady=2)
            self.active_processes_labels.append(label)
            
        # Notifications Box
        notifications_panel = self.create_rounded_panel(right_column, height=150)
        notifications_panel.pack(fill="x")
        
        ctk.CTkLabel(
            notifications_panel, 
            text="Notifications", 
            text_color=COLOR_THEME["text_white"], 
            anchor="w"
        ).pack(fill="x", padx=10, pady=(10, 5))
        
        ctk.CTkLabel(
            notifications_panel, 
            text="System operating normally.\nAll modules online.", 
            text_color=COLOR_THEME["text_dim"], 
            anchor="w", 
            justify="left"
        ).pack(fill="x", padx=15, pady=2)
                     
        # Select "Core" by default
        self.handle_sidebar_button_click("Core")
        
        # Start reading computer stats
        self.update_computer_statistics_loop()

    # ---------------------------------------------------------
    # Helper Functions to create UI panels
    # ---------------------------------------------------------
    def update_computer_statistics_loop(self):
        try:
            # CPU
            cpu_percentage = psutil.cpu_percent()
            self.cpu_label.configure(text=f"CPU: {cpu_percentage:.1f}%")
            self.cpu_progress.set(cpu_percentage / 100.0)
            
            # RAM
            ram_info = psutil.virtual_memory()
            ram_used_gb = ram_info.used / (1024**3)
            ram_total_gb = ram_info.total / (1024**3)
            self.ram_label.configure(text=f"MEM: {ram_used_gb:.1f}GB/{ram_total_gb:.1f}GB")
            self.ram_progress.set(ram_info.percent / 100.0)
            
            # Fake Temp (simulated because reading real temp on Windows needs admin rights)
            fake_temp = 42 + random.randint(-2, 2)
            self.temp_label.configure(text=f"CORE TEMP: {fake_temp}°C")
            self.temp_progress.set(min(1.0, fake_temp / 100.0))
            
            # Active Processes
            process_list = []
            for proc in psutil.process_iter(['name', 'cpu_percent']):
                try:
                    process_list.append((proc.info['name'], proc.info['cpu_percent'] or 0.0))
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    pass
                    
            process_list.sort(key=lambda x: x[1], reverse=True)
            top_processes = process_list[:7]
            
            for i in range(7):
                if i < len(top_processes):
                    name, cpu = top_processes[i]
                    self.active_processes_labels[i].configure(text=f"[{name}] - {cpu:.1f}%")
                else:
                    self.active_processes_labels[i].configure(text="")
            
        except Exception:
            pass
            
        # Call this function again after 2 seconds (2000 milliseconds)
        self.after(2000, self.update_computer_statistics_loop)


    def create_rounded_panel(self, parent_widget, height=None):
        new_panel = ctk.CTkFrame(
            parent_widget, 
            fg_color=COLOR_THEME["background_panel"], 
            border_color=COLOR_THEME["border_dim"], 
            border_width=1, 
            corner_radius=10
        )
        if height:
            new_panel.configure(height=height)
            new_panel.pack_propagate(False)
        return new_panel

    def create_statistic_box(self, parent_widget, initial_text, initial_progress):
        stat_panel = ctk.CTkFrame(
            parent_widget, 
            height=50, 
            fg_color=COLOR_THEME["background_panel"], 
            border_color=COLOR_THEME["border_dim"], 
            border_width=1, 
            corner_radius=8
        )
        stat_panel.pack_propagate(False)
        
        stat_label = ctk.CTkLabel(
            stat_panel, 
            text=initial_text, 
            text_color=COLOR_THEME["text_dim"], 
            font=ctk.CTkFont(size=11)
        )
        stat_label.pack(anchor="w", padx=10, pady=(5,0))
        
        progress_bar = ctk.CTkProgressBar(
            stat_panel, 
            height=4, 
            fg_color=COLOR_THEME["background_darkest"], 
            progress_color=COLOR_THEME["accent_cyan"]
        )
        progress_bar.pack(fill="x", padx=10, pady=(5,0))
        progress_bar.set(initial_progress)
        
        return stat_panel, stat_label, progress_bar


    # =========================================================
    # User Interaction Handlers
    # =========================================================

    def write_to_log(self, text_to_log):
        self.log_textbox.configure(state="normal")
        current_time = datetime.now().strftime("%H:%M:%S")
        self.log_textbox.insert("end", f"[{current_time}] {text_to_log}\n")
        
        # Scroll to the bottom
        self.log_textbox.see("end")
        self.log_textbox.configure(state="disabled")

    def handle_sidebar_button_click(self, clicked_button_name):
        colors = AI_MODE_COLORS.get(self.current_mode, AI_MODE_COLORS["GENERAL"])
        primary_color = colors["primary"]
        
        # Make the clicked button light up, and dim the others
        for name, button in self.sidebar_buttons_dict.items():
            if name == clicked_button_name:
                button.configure(fg_color="#1a2533", text_color=primary_color, border_color=primary_color, border_width=2)
            else:
                button.configure(fg_color=COLOR_THEME["background_sidebar"], text_color=COLOR_THEME["text_dim"], border_color=COLOR_THEME["background_sidebar"], border_width=0)
                
        self.write_to_log(f"Sidebar navigated to: {clicked_button_name}")

    def handle_mode_selection(self, selected_mode):
        if selected_mode == "AUTO":
            self.forced_mode = None
        else:
            self.forced_mode = selected_mode
            self.set_mode(selected_mode)
            
        if self.on_mode_change:
            self.on_mode_change(selected_mode)

    def handle_send_button_click(self):
        user_input = self.user_text_input.get().strip()
        if not user_input:
            return
            
        self.user_text_input.delete(0, "end")
        self.add_message("user", user_input)
        
        if self.on_send_message:
            # Run sending in background so UI doesn't freeze
            background_thread = threading.Thread(target=self.on_send_message, args=(user_input,), daemon=True)
            background_thread.start()

    def handle_microphone_button_click(self):
        if self.on_mic_toggle:
            background_thread = threading.Thread(target=self.on_mic_toggle, daemon=True)
            background_thread.start()

    def handle_attach_file_button_click(self):
        chosen_file_path = filedialog.askopenfilename(
            title="Select File", 
            filetypes=[
                ("Image Files", "*.png *.jpg *.jpeg *.gif *.webp *.bmp *.tiff"), 
                ("PDF Files", "*.pdf"),
                ("Word Documents", "*.docx"),
                ("Excel Spreadsheets", "*.xlsx"),
                ("PowerPoint", "*.pptx"),
                ("Text & Code", "*.txt *.csv *.json *.xml *.md *.log *.py *.js *.ts *.java *.cpp *.c *.html *.css *.sql *.yaml *.yml"),
                ("Video Files", "*.mp4 *.avi *.mkv *.mov *.webm"), 
                ("Audio Files", "*.mp3 *.wav *.ogg *.flac *.aac"),
                ("All Files", "*.*")
            ]
        )
        if chosen_file_path:
            self.write_to_log(f"Attached file: {chosen_file_path}")
            if self.on_file_attach:
                background_thread = threading.Thread(target=self.on_file_attach, args=(chosen_file_path,), daemon=True)
                background_thread.start()

    def add_message(self, sender_role, message_text, mode=None):
        if sender_role == "user":
            self.write_to_log(f"Query: '{message_text}'")
        else:
            ai_mode_name = mode or self.current_mode
            self.write_to_log(f"GAMBIT ({ai_mode_name}): {message_text}")
            
            # Remove markdown symbols (*, **, #, `) so it looks clean
            cleaned_text = re.sub(r'\*\*(.*?)\*\*', r'\1', message_text)
            cleaned_text = re.sub(r'\*(.*?)\*', r'\1', cleaned_text)
            cleaned_text = re.sub(r'(?m)^#+\s*(.*)', r'\1', cleaned_text)
            cleaned_text = re.sub(r'`(.*?)`', r'\1', cleaned_text)
            
            # Show answer in the big box
            self.ai_output_textbox.configure(state="normal")
            self.ai_output_textbox.delete("1.0", "end")
            self.ai_output_textbox.insert("end", cleaned_text)
            self.ai_output_textbox.configure(state="disabled")

    def set_status(self, new_status):
        self.current_status = new_status
        label_text = STATUS_MESSAGES.get(new_status, "Awaiting command, Sir")
        self.state_label.configure(text=label_text)
        
        if new_status == "listening":
            self.mic_button.configure(fg_color=COLOR_THEME["accent_cyan"], text_color=COLOR_THEME["background_darkest"])
            self.microphone_visualizer.set_active(True)
            self.write_to_log("Voice Recognition engaged")
        else:
            self.mic_button.configure(fg_color="transparent", text_color=COLOR_THEME["text_cyan"])
            self.microphone_visualizer.set_active(False)
            
        self.main_neural_visualizer.set_mode(new_status)

    def set_mode(self, new_mode):
        self.current_mode = new_mode
        self.write_to_log(f"Mode switched to {new_mode}")
        self.update_ui_colors(new_mode)

    def update_ui_colors(self, current_mode):
        colors = AI_MODE_COLORS.get(current_mode, AI_MODE_COLORS["GENERAL"])
        primary_color = colors["primary"]
        secondary_color = colors["secondary"]
        
        # Change text and border colors across the whole UI
        self.title_label.configure(text_color=primary_color)
        self.log_terminal_panel.configure(border_color=primary_color)
        self.system_status_label.configure(text_color=primary_color)
        self.state_label.configure(text_color=primary_color)
        self.ai_output_header.configure(text_color=primary_color)
        
        self.user_text_input.configure(border_color=primary_color)
        self.send_button.configure(fg_color=primary_color)
        
        if self.current_status != "listening":
            self.mic_button.configure(border_color=primary_color, text_color=primary_color)
        else:
            self.mic_button.configure(fg_color=primary_color)
            
        for button_name, button_widget in self.sidebar_buttons_dict.items():
            if button_widget.cget("fg_color") != COLOR_THEME["background_sidebar"]:  # if active
                button_widget.configure(text_color=primary_color, border_color=primary_color)
                
        # Update Visualizers
        self.main_neural_visualizer.primary_color = primary_color
        self.main_neural_visualizer.secondary_color = secondary_color
        self.microphone_visualizer.primary_color = primary_color
        
        # Update progressbars
        self.temp_progress.configure(progress_color=primary_color)
        self.cpu_progress.configure(progress_color=primary_color)
        self.ram_progress.configure(progress_color=primary_color)

    def set_live_transcript(self, transcript_text):
        self.user_text_input.delete(0, "end")
        if transcript_text:
            self.user_text_input.insert(0, transcript_text)

    def show_error(self, error_message):
        self.write_to_log(f"ERROR: {error_message}")
        self.set_status("error")
        
        # Wait 3 seconds, then go back to idle
        def reset_to_idle():
            self.set_status("idle")
        self.after(3000, reset_to_idle)
