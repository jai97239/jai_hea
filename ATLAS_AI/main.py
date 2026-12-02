from __future__ import annotations

import base64
import io
import json
import keyring
import math
import queue
import re
import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import messagebox
from tkinter import ttk

import requests
from voice_companion import VoiceCompanion


SERVICE = "ATLAS_CLOUD"
DEFAULT_URL = ""
APP_VERSION = "0.4.0"

BG = "#06111B"
PANEL = "#0A1B29"
PANEL_2 = "#0D2232"
PANEL_3 = "#102A3B"
BORDER = "#183A4C"
CYAN = "#37DDF2"
CYAN_SOFT = "#1B9EB6"
BLUE = "#5D9DFF"
TEXT = "#E7F5FC"
MUTED = "#7D9BAE"
GREEN = "#48E0A5"
AMBER = "#FFCB70"
RED = "#FF6B78"


def validate_worker_url(value: str) -> str:
    endpoint = (value or '').strip().rstrip('/')
    if (
        not endpoint
        or 'YOUR-WORKER' in endpoint.upper()
        or not re.fullmatch(r'https://[A-Za-z0-9.-]+(?::443)?', endpoint)
        or '..' in endpoint
    ):
        raise ValueError('Enter a valid HTTPS ATLAS Worker URL.')
    return endpoint

class AtlasRemote:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.events: queue.Queue = queue.Queue()
        self.busy = False
        self.closing = False
        self.voice_companion: VoiceCompanion | None = None
        self.conversation_id = keyring.get_password(SERVICE, "conversation_id")
        self.endpoint = keyring.get_password(SERVICE, "endpoint") or DEFAULT_URL
        self.core_state = "standby"
        self.core_message = "AWAITING INPUT"
        self.cloud_state = "NOT CONFIGURED" if not self.endpoint else "NOT CHECKED"
        self.voice_state = "IDLE"
        self.task_count = 0
        self.focus_active = False
        self._animation_job = None
        self._pulse_phase = 0.0
        self._particles = [
            (i * 0.785, 0.67 + (i % 3) * 0.18, 0.65 + (i % 4) * 0.16)
            for i in range(8)
        ]

        self.root.title("ATLAS | Personal Intelligence System")
        self.root.geometry("1440x900")
        self.root.minsize(1080, 720)
        self.root.configure(bg=BG)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._style()
        self.build()
        self.root.after(120, self.poll)
        self._animate_core()
        self.write("SYSTEM", "ATLAS desktop shell initialized. Configure cloud access in Settings or start a local phone transcription session.")
        self.refresh_status_cards()

    def _style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Atlas.TFrame", background=BG)
        style.configure("Atlas.TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 9))
        style.configure("Atlas.Treeview", background=PANEL, foreground=TEXT, fieldbackground=PANEL)

    def _label(self, parent, text, size=9, color=TEXT, weight="normal", **kwargs):
        return tk.Label(
            parent, text=text, bg=kwargs.pop("bg", parent.cget("bg")),
            fg=color, font=("Segoe UI", size, weight), **kwargs
        )

    def _section(self, parent, title, subtitle=None):
        frame = tk.Frame(parent, bg=parent.cget("bg"))
        self._label(frame, title.upper(), 8, CYAN, "bold").pack(anchor="w")
        if subtitle:
            self._label(frame, subtitle, 8, MUTED).pack(anchor="w", pady=(3, 0))
        return frame

    def _button(self, parent, text, command, primary=False, compact=False, danger=False):
        bg = CYAN if primary else (PANEL_3 if not danger else "#3A1A27")
        fg = BG if primary else (RED if danger else TEXT)
        active_bg = "#8AF1FF" if primary else ("#532534" if danger else "#174056")
        button = tk.Button(
            parent, text=text, command=command, bg=bg, fg=fg,
            activebackground=active_bg, activeforeground=fg,
            disabledforeground="#4D6575", relief="flat", bd=0,
            highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=CYAN, cursor="hand2",
            font=("Segoe UI", 9, "bold"), padx=12,
            pady=7 if compact else 10, anchor="center"
        )
        button.bind("<Enter>", lambda _e: button.configure(highlightbackground=CYAN))
        button.bind("<Leave>", lambda _e: button.configure(highlightbackground=BORDER))
        return button

    def build(self):
        # Header / system bar
        header = tk.Frame(self.root, bg="#081722", height=66, highlightthickness=0)
        header.pack(fill="x")
        header.pack_propagate(False)

        brand = tk.Frame(header, bg="#081722")
        brand.pack(side="left", padx=(22, 18), pady=10)
        self._label(brand, "A T L A S", 22, CYAN, "bold").pack(anchor="w")
        self._label(brand, "PERSONAL INTELLIGENCE SYSTEM", 7, MUTED, "bold").pack(anchor="w", pady=(0, 0))

        divider = tk.Frame(header, bg=BORDER, width=1, height=36)
        divider.pack(side="left", pady=15, padx=(0, 18))
        self._label(header, f"COMMAND CENTRE  •  v{APP_VERSION}", 9, TEXT, "bold").pack(side="left")

        right = tk.Frame(header, bg="#081722")
        right.pack(side="right", padx=18)
        self.header_clock = self._label(right, "", 9, MUTED, "bold")
        self.header_clock.pack(side="right", padx=(18, 0))
        self.cloud_chip = self._chip(right, "CLOUD • NOT CONFIGURED", MUTED)
        self.cloud_chip.pack(side="right", padx=5)
        self.voice_chip = self._chip(right, "VOICE • IDLE", MUTED)
        self.voice_chip.pack(side="right", padx=5)
        self._tick_clock()

        # Main composition
        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=14, pady=(12, 10))

        self.sidebar = tk.Frame(body, bg="#081722", width=212, highlightthickness=1, highlightbackground=BORDER)
        self.sidebar.pack(side="left", fill="y", padx=(0, 12))
        self.sidebar.pack_propagate(False)
        self._build_sidebar()

        workspace = tk.Frame(body, bg=BG)
        workspace.pack(side="left", fill="both", expand=True)
        workspace.grid_columnconfigure(0, weight=1)
        workspace.grid_columnconfigure(1, minsize=258, weight=0)
        workspace.grid_rowconfigure(0, weight=1)

        stage = tk.Frame(workspace, bg=BG)
        stage.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        stage.grid_columnconfigure(0, weight=1)
        stage.grid_rowconfigure(0, weight=3, minsize=285)
        stage.grid_rowconfigure(1, weight=2, minsize=210)

        self.core_panel = tk.Frame(stage, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        self.core_panel.grid(row=0, column=0, sticky="nsew", pady=(0, 12))
        self._build_core_panel()

        self.activity_panel = tk.Frame(stage, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        self.activity_panel.grid(row=1, column=0, sticky="nsew")
        self._build_activity_panel()

        self.right_panel = tk.Frame(workspace, bg=BG, width=258)
        self.right_panel.grid(row=0, column=1, sticky="ns")
        self.right_panel.grid_propagate(False)
        self._build_right_panel()

        # Bottom command line
        composer = tk.Frame(self.root, bg="#081722", height=72, highlightthickness=1, highlightbackground=BORDER)
        composer.pack(fill="x", side="bottom")
        composer.pack_propagate(False)
        self._label(composer, "COMMAND", 8, CYAN, "bold").pack(side="left", padx=(18, 12))
        self.prompt = tk.StringVar()
        self.prompt_entry = tk.Entry(
            composer, textvariable=self.prompt, bg="#0B1E2C", fg=TEXT,
            insertbackground=CYAN, relief="flat", bd=0,
            font=("Segoe UI", 11), highlightthickness=1,
            highlightbackground=BORDER, highlightcolor=CYAN
        )
        self.prompt_entry.pack(side="left", fill="x", expand=True, padx=(0, 12), ipady=12, pady=12)
        self.prompt_entry.bind("<Return>", lambda _e: self.send())
        self.send_button = self._button(composer, "TRANSMIT  ↗", self.send, primary=True)
        self.send_button.pack(side="right", padx=(0, 16), pady=12)

    def _chip(self, parent, text, color):
        chip = tk.Label(
            parent, text=text, bg="#102A3A", fg=color,
            font=("Segoe UI", 8, "bold"), padx=10, pady=6,
            highlightthickness=1, highlightbackground=BORDER
        )
        return chip

    def _build_sidebar(self):
        p = self.sidebar
        self._label(p, "NAVIGATION", 8, MUTED, "bold").pack(anchor="w", padx=16, pady=(18, 10))
        nav_items = [
            ("◈", "Overview", lambda: self.write("NAVIGATION", "Overview is active.")),
            ("⌁", "Memory archive", self.memory),
            ("◎", "Research mission", self.focus_view),
            ("▤", "Background tasks", self.tasks_view),
        ]
        for glyph, label, action in nav_items:
            row = tk.Frame(p, bg="#081722")
            row.pack(fill="x", padx=10, pady=2)
            b = tk.Button(
                row, text=f"  {glyph}   {label}", command=action,
                bg="#102B3A" if label == "Overview" else "#081722",
                fg=CYAN if label == "Overview" else MUTED,
                activebackground="#15384A", activeforeground=TEXT,
                font=("Segoe UI", 9, "bold"), anchor="w",
                relief="flat", bd=0, padx=10, pady=10, cursor="hand2"
            )
            b.pack(fill="x")

        line = tk.Frame(p, bg=BORDER, height=1)
        line.pack(fill="x", padx=14, pady=14)

        self._label(p, "VOICE LINK", 8, CYAN, "bold").pack(anchor="w", padx=16)
        self._label(p, "Phone microphone → PC transcription", 8, MUTED, wraplength=178, justify="left").pack(anchor="w", padx=16, pady=(5, 10))
        self.phone_button = self._button(p, "CONNECT PHONE", self.phone_mic, primary=True)
        self.phone_button.pack(fill="x", padx=12)

        self._label(p, "SESSION SECURITY", 8, MUTED, "bold").pack(anchor="w", padx=16, pady=(12, 5))
        self._label(p, "One paired phone\n10-minute pairing code\nStop to revoke the link", 8, MUTED, justify="left", wraplength=180).pack(anchor="w", padx=16)

        line2 = tk.Frame(p, bg=BORDER, height=1)
        line2.pack(fill="x", padx=14, pady=14)
        self._label(p, "RESEARCH OBJECTIVE", 8, CYAN, "bold").pack(anchor="w", padx=16)
        self.focus_goal = tk.StringVar()
        tk.Entry(
            p, textvariable=self.focus_goal, bg="#0B1E2C", fg=TEXT,
            insertbackground=CYAN, relief="flat", bd=0,
            font=("Segoe UI", 9), highlightthickness=1,
            highlightbackground=BORDER, highlightcolor=CYAN
        ).pack(fill="x", padx=12, pady=(8, 6), ipady=8)
        self._button(p, "START RESEARCH", self.start_focus, compact=True).pack(fill="x", padx=12)
        self._button(p, "PAUSE RESEARCH", self.pause_focus, compact=True).pack(fill="x", padx=12, pady=(5, 0))
        self._button(p, "NIGHTLY BRIEF", self.report, compact=True).pack(fill="x", padx=12, pady=(5, 0))

        spacer = tk.Frame(p, bg="#081722")
        spacer.pack(fill="both", expand=True)
        self._label(p, "ATLAS DESKTOP SHELL", 7, MUTED, "bold").pack(anchor="w", padx=16, pady=(0, 3))
        self._label(p, "Local voice processing\nCloud reasoning & memory", 8, MUTED, justify="left").pack(anchor="w", padx=16, pady=(0, 16))

    def _build_core_panel(self):
        top = tk.Frame(self.core_panel, bg=PANEL)
        top.pack(fill="x", padx=18, pady=(14, 0))
        self._label(top, "NEURAL CORE", 8, CYAN, "bold").pack(side="left")
        self._label(top, "LIVE VISUALIZATION", 7, MUTED, "bold").pack(side="right")
        self.core_canvas = tk.Canvas(
            self.core_panel, bg=PANEL, highlightthickness=0,
            height=270, bd=0
        )
        self.core_canvas.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.core_canvas.bind("<Configure>", lambda _e: self._draw_core())

    def _build_activity_panel(self):
        top = tk.Frame(self.activity_panel, bg=PANEL)
        top.pack(fill="x", padx=16, pady=(12, 8))
        self._label(top, "ACTIVITY STREAM", 8, CYAN, "bold").pack(side="left")
        self._label(top, "LOCAL EVENT LOG", 7, MUTED, "bold").pack(side="right")
        log_frame = tk.Frame(self.activity_panel, bg=PANEL)
        log_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.out = tk.Text(
            log_frame, bg="#071722", fg=TEXT, insertbackground=CYAN,
            relief="flat", bd=0, wrap="word", font=("Consolas", 9),
            padx=12, pady=10, spacing1=3, spacing3=4,
            highlightthickness=1, highlightbackground=BORDER,
            state="disabled"
        )
        scrollbar = tk.Scrollbar(log_frame, command=self.out.yview, bg=PANEL, troughcolor=PANEL)
        self.out.configure(yscrollcommand=scrollbar.set)
        self.out.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.out.tag_configure("meta", foreground=CYAN, font=("Consolas", 8, "bold"))
        self.out.tag_configure("user", foreground="#C7DDF2")
        self.out.tag_configure("assistant", foreground=TEXT)
        self.out.tag_configure("error", foreground=RED)
        self.out.tag_configure("system", foreground=MUTED)

    def _status_card(self, parent, heading, value, color=TEXT, detail=""):
        card = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        card.pack(fill="x", pady=(0, 9))
        self._label(card, heading.upper(), 7, MUTED, "bold").pack(anchor="w", padx=12, pady=(10, 3))
        value_label = self._label(card, value, 10, color, "bold")
        value_label.pack(anchor="w", padx=12)
        if detail:
            self._label(card, detail, 8, MUTED, justify="left", wraplength=218).pack(anchor="w", padx=12, pady=(4, 10))
        else:
            tk.Frame(card, bg=PANEL, height=9).pack()
        return value_label

    def _build_right_panel(self):
        p = self.right_panel
        self._label(p, "SYSTEM TELEMETRY", 8, CYAN, "bold").pack(anchor="w", pady=(2, 10))
        self.cloud_value = self._status_card(p, "Cloud agent", self.cloud_state, AMBER, "Cloud URL and access token are configured in Settings.")
        self.voice_value = self._status_card(p, "Phone microphone", "IDLE", MUTED, "Push-to-talk • one paired phone")
        self.speech_value = self._status_card(p, "Speech engine", "LOCAL WHISPER", GREEN, "English • Hindi • Gujarati • auto-detect\nFirst voice use downloads the local model once.")
        self.research_value = self._status_card(p, "Research mission", "PAUSED", MUTED, "Runs in cloud only after deployment.")
        self._label(p, "QUICK ACTIONS", 8, CYAN, "bold").pack(anchor="w", pady=(8, 8))
        self._button(p, "TEST CLOUD CONNECTION", self.health, compact=True).pack(fill="x", pady=(0, 6))
        self._button(p, "OPEN SETTINGS", self.settings, compact=True).pack(fill="x", pady=(0, 6))
        self._button(p, "VIEW MEMORY", self.memory, compact=True).pack(fill="x", pady=(0, 6))
        self._button(p, "CREATE TASK", self.create_task, compact=True).pack(fill="x", pady=(0, 6))
        self._button(p, "CHECK TASK", self.check_task, compact=True).pack(fill="x")

        note = tk.Frame(p, bg="#102334", highlightthickness=1, highlightbackground=BORDER)
        note.pack(fill="x", pady=(16, 0))
        self._label(note, "PRIVACY NOTE", 7, CYAN, "bold").pack(anchor="w", padx=11, pady=(10, 4))
        self._label(note, "Email one-time PIN plus a second pairing code protect the temporary HTTPS phone link. Stop the session to revoke access.", 8, MUTED, wraplength=220, justify="left").pack(anchor="w", padx=11, pady=(0, 10))

    def _draw_core(self):
        if not hasattr(self, "core_canvas"):
            return
        canvas = self.core_canvas
        canvas.delete("static")
        w = max(canvas.winfo_width(), 320)
        h = max(canvas.winfo_height(), 240)
        cx, cy = w / 2, h / 2 - 3
        radius = min(105, h * 0.35, w * 0.22)
        canvas.create_oval(cx-radius-30, cy-radius-30, cx+radius+30, cy+radius+30, outline="#0D3040", width=1, tags="static")
        for i in range(48):
            angle = 2 * math.pi * i / 48
            r1, r2 = radius + 18, radius + (29 if i % 4 == 0 else 23)
            canvas.create_line(
                cx + math.cos(angle)*r1, cy + math.sin(angle)*r1,
                cx + math.cos(angle)*r2, cy + math.sin(angle)*r2,
                fill="#1A5A6D" if i % 4 == 0 else "#143746",
                width=2 if i % 4 == 0 else 1, tags="static"
            )
        canvas.create_oval(cx-radius-12, cy-radius-12, cx+radius+12, cy+radius+12, outline="#17495B", width=1, dash=(2, 6), tags="static")
        self._draw_core_animation(cx, cy, radius)
        canvas.create_text(cx, h-24, text=self.core_message, fill=CYAN, font=("Consolas", 9, "bold"), tags="static")

    def _draw_core_animation(self, cx, cy, radius):
        canvas = self.core_canvas
        t = time.monotonic()
        pulse = 4 * (1 + math.sin(t * (3.0 if self.core_state in ("thinking", "listening") else 1.7))) / 2
        for ring in range(4):
            rr = radius + 18 + ring * 8 + pulse * (0.3 if ring % 2 else 0.5)
            canvas.create_oval(cx-rr, cy-rr, cx+rr, cy+rr, outline=("#14586B" if ring < 2 else "#103546"), width=1, tags="anim")
        sweep = (t * (130 if self.core_state == "thinking" else 52)) % 360
        canvas.create_arc(
            cx-radius-19, cy-radius-19, cx+radius+19, cy+radius+19,
            start=sweep, extent=82, style="arc", outline=CYAN,
            width=3, tags="anim"
        )
        canvas.create_arc(
            cx-radius-27, cy-radius-27, cx+radius+27, cy+radius+27,
            start=(sweep+168) % 360, extent=42, style="arc",
            outline="#2789A0", width=2, tags="anim"
        )
        # Subtle drifting particles around the core
        speed = 1.2 if self.core_state == "thinking" else 0.48
        for i, (phase, scale, size) in enumerate(self._particles):
            a = phase + t * speed
            rr = radius + 32 + 13 * math.sin(t * 1.1 + i)
            x, y = cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.82
            dot = max(2, int(size * 2))
            canvas.create_oval(x-dot-2, y-dot-2, x+dot+2, y+dot+2, fill="#123D4B", outline="", tags="anim")
            canvas.create_oval(x-dot, y-dot, x+dot, y+dot, fill=CYAN if i % 3 == 0 else "#58AEBF", outline="", tags="anim")
        # Layered cyan reactor nucleus
        colors = ["#092333", "#0B3448", "#10536A", "#16758A", "#259CAF"]
        for i, color in enumerate(colors):
            rr = radius * (0.78 - i * 0.105) + pulse * (0.12 if i > 1 else 0)
            canvas.create_oval(cx-rr, cy-rr, cx+rr, cy+rr, fill=color, outline="#2BBFD1" if i == 0 else "", width=1, tags="anim")
        canvas.create_oval(cx-12, cy-12, cx+12, cy+12, fill="#C9FBFF", outline="", tags="anim")
        canvas.create_oval(cx-4, cy-4, cx+4, cy+4, fill="#FFFFFF", outline="", tags="anim")
        # Crosshair guides
        guide = radius + 53
        canvas.create_line(cx-guide, cy, cx-radius-32, cy, fill="#164356", tags="anim")
        canvas.create_line(cx+radius+32, cy, cx+guide, cy, fill="#164356", tags="anim")
        canvas.create_line(cx, cy-guide, cx, cy-radius-32, fill="#164356", tags="anim")
        canvas.create_line(cx, cy+radius+32, cx, cy+guide, fill="#164356", tags="anim")

    def _animate_core(self):
        if self.closing:
            return
        if hasattr(self, "core_canvas"):
            canvas = self.core_canvas
            canvas.delete("anim")
            w, h = canvas.winfo_width(), canvas.winfo_height()
            if w > 10 and h > 10:
                self._draw_core_animation(w / 2, h / 2 - 3, min(105, h * 0.35, w * 0.22))
        self._animation_job = self.root.after(40, self._animate_core)

    def _tick_clock(self):
        if self.closing:
            return
        self.header_clock.configure(text=datetime.now().strftime("%a  %d %b  •  %I:%M:%S %p"))
        self.root.after(1000, self._tick_clock)

    def set_core(self, state, message):
        self.core_state = state
        self.core_message = message[:42].upper()
        if hasattr(self, "core_canvas"):
            self._draw_core()

    def refresh_status_cards(self):
        if not hasattr(self, "cloud_value"):
            return
        cloud_text = "NOT CONFIGURED" if not self.endpoint else self.cloud_state
        self.cloud_value.configure(text=cloud_text, fg=GREEN if cloud_text == "CONNECTED" else AMBER)
        self.voice_value.configure(text=self.voice_state, fg=GREEN if self.voice_state == "PAIRED" else (CYAN if self.voice_state == "STARTING" else MUTED))
        self.research_value.configure(text="ACTIVE" if self.focus_active else "PAUSED", fg=GREEN if self.focus_active else MUTED)
        self.cloud_chip.configure(text="CLOUD • " + ("CONNECTED" if cloud_text == "CONNECTED" else "OFFLINE"), fg=GREEN if cloud_text == "CONNECTED" else AMBER)
        self.voice_chip.configure(text="VOICE • " + self.voice_state, fg=GREEN if self.voice_state == "PAIRED" else MUTED)

    def write(self, who, text, kind=None):
        if not hasattr(self, "out"):
            return
        timestamp = datetime.now().strftime("%H:%M:%S")
        category = kind or ("error" if "ERROR" in who.upper() else ("user" if who.upper() == "YOU" else ("assistant" if who.upper() == "ATLAS" else "system")))
        self.out.configure(state="normal")
        self.out.insert("end", f"[{timestamp}]  ", "meta")
        self.out.insert("end", f"{who}\n", "meta")
        self.out.insert("end", str(text).strip() + "\n\n", category)
        self.out.configure(state="disabled")
        self.out.see("end")

    def credentials(self):
        token = keyring.get_password(SERVICE, "access_token")
        if not token:
            raise RuntimeError("Add your ATLAS access token in Settings. The token is stored in Windows Credential Manager.")
        return {"Authorization": "Bearer " + token, "Content-Type": "application/json"}

    def worker_url(self):
        try:
            return validate_worker_url(self.endpoint)
        except ValueError as exc:
            raise RuntimeError(
                "ATLAS Cloud is not connected yet. Add your deployed Cloud Worker URL in Settings. "
                "Phone pairing and local transcription can still run without it, but AI replies need the cloud service."
            ) from exc

    def request(self, path, method="GET", payload=None):
        url = self.worker_url() + "/" + path.lstrip("/")
        return requests.request(url=url, method=method, headers=self.credentials(), json=payload, timeout=600)

    def run(self, label, fn, state="thinking"):
        if self.busy:
            self.write("SYSTEM", "ATLAS is already processing a request. Please wait for the current action to finish.")
            return
        self.busy = True
        self.set_core(state, label)
        self.write("SYSTEM", label)

        def worker():
            try:
                self.events.put(("ok", fn()))
            except Exception as exc:
                self.events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def send(self):
        if self.busy:
            self.write("SYSTEM", "ATLAS is still processing the previous command. Please wait for its response.")
            return
        message = self.prompt.get().strip()
        if not message:
            return
        self.prompt.set("")
        self.write("YOU", message)
        self.set_core("thinking", "PROCESSING COMMAND")
        self.send_button.configure(state="disabled")

        def work():
            response = self.request(
                "/api/agent", "POST",
                {"message": message, "conversation_id": self.conversation_id}
            )
            response.raise_for_status()
            data = response.json()
            self.conversation_id = data.get("conversation_id", self.conversation_id)
            if self.conversation_id:
                keyring.set_password(SERVICE, "conversation_id", self.conversation_id)
            sources = data.get("sources") or []
            source_lines = "\n".join(
                f"• {item.get('title', 'Source')}: {item.get('url', '')}"
                for item in sources[:8]
            )
            meta = (
                f"\n\nProvider: {data.get('provider', 'unknown')} • "
                f"Model: {data.get('model', 'default')} • "
                f"Agent rounds: {data.get('steps', '?')}"
            )
            if source_lines:
                meta += "\n\nSources used:\n" + source_lines
            return f"{data.get('answer', 'No answer returned')}{meta}"

        self.run("ATLAS is reasoning, researching and working…", work, "thinking")

    def phone_mic(self):
        if self.voice_companion:
            self.stop_phone_mic()
            return
        if self.busy:
            self.write("SYSTEM", "ATLAS is still finishing another action. Try connecting the phone again in a moment.")
            return
        self.voice_state = "STARTING"
        self.phone_button.configure(text="STARTING…", state="disabled")
        self.refresh_status_cards()

        def work():
            access_email = keyring.get_password(SERVICE, "voice_access_email") or ""
            if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", access_email.strip()):
                raise RuntimeError("Set your email under Settings → Phone-link access email first. Cloudflare sends a one-time PIN to that inbox before the phone page opens.")
            companion = VoiceCompanion(
                self.send_voice_text,
                lambda message: self.events.put(("voice_status", message)),
                allowed_email=access_email
            )
            self.voice_companion = companion
            self.voice_state = "STARTING"
            try:
                url, code = companion.start()
                return {"phone_link": url, "pairing_code": code}
            except Exception:
                self.voice_companion = None
                self.voice_state = "ERROR"
                raise

        self.run("Creating the temporary HTTPS phone link…", work, "thinking")

    def send_voice_text(self, message):
        response = self.request(
            "/api/agent", "POST",
            {"message": message, "conversation_id": self.conversation_id}
        )
        response.raise_for_status()
        data = response.json()
        self.conversation_id = data.get("conversation_id", self.conversation_id)
        if self.conversation_id:
            keyring.set_password(SERVICE, "conversation_id", self.conversation_id)
        return {
            "answer": data.get("answer", "No answer returned"),
            "provider": data.get("provider", "unknown"),
            "model": data.get("model", "default")
        }

    def stop_phone_mic(self):
        companion = self.voice_companion
        self.voice_companion = None
        self.voice_state = "IDLE"
        if hasattr(self, "phone_button"):
            self.phone_button.configure(text="CONNECT PHONE", state="normal")
        if companion:
            companion.stop()
        self.set_core("standby", "AWAITING INPUT")
        self.refresh_status_cards()
        self.write("PHONE MIC", "The phone session and temporary link have been stopped.")

    def show_phone_link(self, url, code):
        window = tk.Toplevel(self.root)
        window.title("ATLAS | Pair your phone")
        window.geometry("570x650")
        window.configure(bg=BG)
        window.transient(self.root)
        window.grab_set()

        header = tk.Frame(window, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        header.pack(fill="x", padx=16, pady=(16, 10))
        self._label(header, "SECURE SESSION PAIRING", 8, CYAN, "bold").pack(anchor="w", padx=16, pady=(14, 4))
        self._label(header, "Your phone becomes ATLAS's microphone", 15, TEXT, "bold").pack(anchor="w", padx=16, pady=(0, 14))

        qr_frame = tk.Frame(window, bg="#F4FAFC", padx=10, pady=10)
        qr_frame.pack(pady=7)
        try:
            import qrcode
            qr = qrcode.make(url, box_size=5, border=2)
            buffer = io.BytesIO()
            qr.save(buffer, format="PNG")
            self.phone_qr_image = tk.PhotoImage(data=base64.b64encode(buffer.getvalue()).decode("ascii"))
            tk.Label(qr_frame, image=self.phone_qr_image, bg="#F4FAFC").pack()
        except Exception:
            self._label(window, "QR preview unavailable — use the link below.", 9, AMBER).pack(pady=8)

        self._label(window, "1  SCAN THIS LINK", 8, CYAN, "bold").pack(anchor="w", padx=24, pady=(8, 4))
        link = tk.Entry(window, bg=PANEL_2, fg=TEXT, relief="flat", font=("Segoe UI", 9), insertbackground=CYAN)
        link.insert(0, url)
        link.configure(state="readonly")
        link.pack(fill="x", padx=24, ipady=9)

        self._label(window, "2  ENTER THIS ONE-TIME CODE", 8, CYAN, "bold").pack(anchor="w", padx=24, pady=(14, 4))
        self._label(window, code, 22, TEXT, "bold").pack(anchor="w", padx=24)
        self._label(
            window,
            "Cloudflare first sends a one-time PIN to your allowed email address. "
            "After email verification, enter this code to pair one phone. "
            "The code expires in 10 minutes. Stop the session to revoke access.",
            8, MUTED, wraplength=510, justify="left"
        ).pack(anchor="w", padx=24, pady=(10, 14))

        buttons = tk.Frame(window, bg=BG)
        buttons.pack(fill="x", padx=24, pady=(0, 18))

        def copy_link():
            self.root.clipboard_clear()
            self.root.clipboard_append(url)
            self.root.update()
            messagebox.showinfo("ATLAS", "Phone link copied.")

        self._button(buttons, "COPY LINK", copy_link, primary=True).pack(side="left", expand=True, fill="x", padx=(0, 6))
        self._button(buttons, "STOP SESSION", lambda: (self.stop_phone_mic(), window.destroy()), danger=True).pack(side="left", expand=True, fill="x", padx=(6, 0))

        def close_dialog():
            window.grab_release()
            window.destroy()

        window.protocol("WM_DELETE_WINDOW", close_dialog)

    def close(self):
        self.closing = True
        if self._animation_job:
            try:
                self.root.after_cancel(self._animation_job)
            except tk.TclError:
                pass
        if self.voice_companion:
            self.voice_companion.stop()
            self.voice_companion = None
        self.root.destroy()

    def health(self):
        def work():
            endpoint = self.worker_url()
            health = requests.get(endpoint + "/health", timeout=15)
            health.raise_for_status()
            status = self.request("/api/status")
            status.raise_for_status()
            data = status.json()
            providers = data.get("providers", {})
            provider_line = ", ".join(
                f"{name}: {'ready' if ready else 'not configured'}"
                for name, ready in providers.items()
            )
            models = data.get("models", {})
            model_line = ", ".join(f"{name}: {model}" for name, model in models.items())
            focus = data.get("focus") or {}
            return {
                "health": True,
                "details": (
                    "Cloud Worker is reachable.\n" + provider_line +
                    "\n\nConfigured models:\n" + model_line +
                    ("\n\nActive research: " + str(focus.get("goal", "")) if focus.get("active") else "\nResearch: paused")
                )
            }
        self.run("Checking cloud Worker and configured providers…", work, "thinking")

    def memory(self):
        def work():
            response = self.request("/api/memory")
            response.raise_for_status()
            rows = response.json()
            return "\n\n".join(
                f"[{row.get('kind')}] {row.get('content')}\nSource: {row.get('source')}"
                for row in rows
            ) or "No saved memories yet."
        self.run("Loading persistent cloud memory…", work, "thinking")

    def focus_view(self):
        self.write("RESEARCH", "Set a research objective in the left rail, then choose START RESEARCH. This runs in the cloud after deployment.")

    def tasks_view(self):
        self.write("TASKS", "Create a background task from the right-hand quick actions. Keep the returned task ID to inspect its status.")

    def create_task(self):
        goal_window = tk.Toplevel(self.root)
        goal_window.title("ATLAS | New background task")
        goal_window.geometry("480x210")
        goal_window.configure(bg=BG)
        goal_window.transient(self.root)
        self._label(goal_window, "WHAT SHOULD ATLAS WORK ON?", 9, CYAN, "bold").pack(anchor="w", padx=18, pady=(20, 8))
        goal = tk.StringVar()
        entry = tk.Entry(goal_window, textvariable=goal, bg=PANEL_2, fg=TEXT, insertbackground=CYAN, relief="flat", font=("Segoe UI", 10))
        entry.pack(fill="x", padx=18, ipady=10)
        entry.focus_set()

        def submit():
            value = goal.get().strip()
            if not value:
                return
            goal_window.destroy()

            def work():
                response = self.request("/api/tasks", "POST", {"goal": value})
                response.raise_for_status()
                return {"task_created": True, **response.json()}

            self.run("Creating a durable cloud task…", work, "thinking")

        self._button(goal_window, "CREATE TASK", submit, primary=True).pack(anchor="e", padx=18, pady=16)

    def check_task(self):
        task_window = tk.Toplevel(self.root)
        task_window.title("ATLAS | Task status")
        task_window.geometry("480x210")
        task_window.configure(bg=BG)
        task_window.transient(self.root)
        self._label(task_window, "ENTER THE TASK ID", 9, CYAN, "bold").pack(anchor="w", padx=18, pady=(20, 8))
        task_id = tk.StringVar()
        entry = tk.Entry(task_window, textvariable=task_id, bg=PANEL_2, fg=TEXT, insertbackground=CYAN, relief="flat", font=("Consolas", 10))
        entry.pack(fill="x", padx=18, ipady=10)
        entry.focus_set()

        def submit():
            value = task_id.get().strip()
            if not re.fullmatch(r"[a-fA-F0-9-]{36}", value):
                messagebox.showerror("ATLAS", "Enter the 36-character task ID returned by ATLAS.")
                return
            task_window.destroy()

            def work():
                response = self.request("/api/tasks/" + value)
                response.raise_for_status()
                return "Task status:\n" + json.dumps(response.json(), indent=2, ensure_ascii=False)

            self.run("Checking task status…", work, "thinking")

        self._button(task_window, "CHECK STATUS", submit, primary=True).pack(anchor="e", padx=18, pady=16)

    def start_focus(self):
        goal = self.focus_goal.get().strip()
        if not goal:
            self.write("RESEARCH", "Enter a research objective in the left panel first.")
            return

        def work():
            response = self.request("/api/focus", "POST", {"goal": goal})
            response.raise_for_status()
            return {"focus_started": True, "details": response.json()}

        self.run("Starting continuous research in the cloud…", work, "thinking")

    def pause_focus(self):
        def work():
            response = self.request("/api/focus/pause", "POST", {})
            response.raise_for_status()
            return {"focus_paused": True, "details": response.json()}

        self.run("Pausing the cloud research mission…", work, "thinking")

    def report(self):
        def work():
            response = self.request("/api/reports")
            response.raise_for_status()
            rows = response.json()
            return "\n\n".join(
                row.get("report_date", "") + "\n" + row.get("summary", "")
                for row in rows
            ) or "No nightly reports have been generated yet."
        self.run("Loading nightly intelligence brief…", work, "thinking")

    def settings(self):
        window = tk.Toplevel(self.root)
        window.title("ATLAS | Connection settings")
        window.geometry("610x500")
        window.configure(bg=BG)
        window.transient(self.root)
        window.grab_set()
        self._label(window, "CLOUD CONNECTION", 16, CYAN, "bold").pack(anchor="w", padx=22, pady=(22, 4))
        self._label(window, "Connect your own deployed ATLAS Worker. Phone pairing and local speech-to-text do not require cloud setup.", 9, MUTED, wraplength=560, justify="left").pack(anchor="w", padx=22, pady=(0, 16))

        self._label(window, "CLOUDFLARE WORKER URL", 8, TEXT, "bold").pack(anchor="w", padx=22, pady=(0, 5))
        endpoint = tk.StringVar(value=self.endpoint)
        endpoint_entry = tk.Entry(window, textvariable=endpoint, bg=PANEL_2, fg=TEXT, insertbackground=CYAN, relief="flat", font=("Segoe UI", 10))
        endpoint_entry.pack(fill="x", padx=22, ipady=10)

        self._label(window, "PHONE-LINK ACCESS EMAIL", 8, TEXT, "bold").pack(anchor="w", padx=22, pady=(16, 5))
        access_email = tk.StringVar(value=keyring.get_password(SERVICE, "voice_access_email") or "")
        email_entry = tk.Entry(window, textvariable=access_email, bg=PANEL_2, fg=TEXT, insertbackground=CYAN, relief="flat", font=("Segoe UI", 10))
        email_entry.pack(fill="x", padx=22, ipady=9)
        self._label(window, "Cloudflare will send a one-time PIN here before anyone can open your phone page.", 8, MUTED).pack(anchor="w", padx=22, pady=(4, 0))

        self._label(window, "PRIVATE ATLAS ACCESS TOKEN", 8, TEXT, "bold").pack(anchor="w", padx=22, pady=(14, 5))
        token = tk.StringVar()
        token_entry = tk.Entry(window, textvariable=token, show="•", bg=PANEL_2, fg=TEXT, insertbackground=CYAN, relief="flat", font=("Segoe UI", 10))
        token_entry.pack(fill="x", padx=22, ipady=10)
        self._label(window, "The email and token are stored in Windows Credential Manager and are never written to the project.", 8, MUTED, wraplength=550, justify="left").pack(anchor="w", padx=22, pady=(8, 12))

        def save():
            value = endpoint.get().strip().rstrip("/")
            if value and (
                not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::443)?", value)
                or ".." in value
            ):
                messagebox.showerror("ATLAS", "Enter a valid HTTPS Worker URL, for example https://atlas-cloud-core.example.workers.dev")
                return
            email_value = access_email.get().strip().lower()
            if email_value and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email_value):
                messagebox.showerror("ATLAS", "Enter a valid email address for phone-link access verification.")
                return
            self.endpoint = value
            keyring.set_password(SERVICE, "endpoint", value)
            keyring.set_password(SERVICE, "voice_access_email", email_value)
            if token.get().strip():
                keyring.set_password(SERVICE, "access_token", token.get().strip())
            self.cloud_state = "NOT CHECKED" if value else "NOT CONFIGURED"
            self.refresh_status_cards()
            window.grab_release()
            window.destroy()
            self.write("SETTINGS", "Connection settings saved. Use TEST CLOUD CONNECTION to verify the live service.")

        row = tk.Frame(window, bg=BG)
        row.pack(fill="x", padx=22, pady=(6, 18))
        self._button(row, "SAVE SETTINGS", save, primary=True).pack(side="right")
        self._button(row, "CANCEL", lambda: (window.grab_release(), window.destroy()), compact=True).pack(side="right", padx=(0, 8))

    def poll(self):
        if self.closing:
            return
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "voice_status":
                    self.write("PHONE MIC", value)
                    status_text = str(value).lower()
                    if "paired" in status_text:
                        self.voice_state = "PAIRED"
                        self.set_core("listening", "PHONE MICROPHONE PAIRED")
                        self.refresh_status_cards()
                    elif "transcribing" in status_text:
                        self.set_core("listening", "TRANSCRIBING VOICE")
                    elif "session is ready" in status_text:
                        self.set_core("listening", "PHONE LINK READY")
                    continue

                self.busy = False
                self.send_button.configure(state="normal")

                if kind == "ok" and isinstance(value, dict) and value.get("phone_link"):
                    self.voice_state = "LINK READY"
                    self.phone_button.configure(text="STOP PHONE LINK", state="normal")
                    self.set_core("listening", "PHONE LINK READY")
                    self.refresh_status_cards()
                    self.write("PHONE MIC", "QR pairing link is ready. Scan it with your phone and enter the one-time code.")
                    self.show_phone_link(value.get("phone_link", ""), value.get("pairing_code", ""))

                elif kind == "ok" and isinstance(value, dict) and value.get("health"):
                    self.cloud_state = "CONNECTED"
                    self.refresh_status_cards()
                    self.set_core("standby", "CLOUD CONNECTION VERIFIED")
                    self.write("CLOUD", value.get("details", "Connection verified."))

                elif kind == "ok" and isinstance(value, dict) and value.get("task_created"):
                    self.set_core("standby", "TASK QUEUED")
                    self.write("ATLAS", "Background task created:\n" + json.dumps(value, indent=2))

                elif kind == "ok" and isinstance(value, dict) and value.get("focus_started"):
                    self.focus_active = True
                    self.refresh_status_cards()
                    self.set_core("standby", "RESEARCH MISSION ACTIVE")
                    self.write("RESEARCH", "Research focus started:\n" + json.dumps(value.get("details", {}), indent=2))

                elif kind == "ok" and isinstance(value, dict) and value.get("focus_paused"):
                    self.focus_active = False
                    self.refresh_status_cards()
                    self.set_core("standby", "RESEARCH PAUSED")
                    self.write("RESEARCH", "Research focus paused.")

                elif kind == "ok":
                    self.set_core("standby", "AWAITING INPUT")
                    self.write("ATLAS", value)

                else:
                    self.set_core("standby", "AWAITING INPUT")
                    self.write("ATLAS • ERROR", value)
                    if "ATLAS Cloud is not connected" in str(value):
                        self.cloud_state = "NOT CONFIGURED"
                    if self.voice_state == "ERROR":
                        self.phone_button.configure(text="CONNECT PHONE", state="normal")
                    self.refresh_status_cards()
        except queue.Empty:
            pass
        self.root.after(120, self.poll)


def main():
    root = tk.Tk()
    app = AtlasRemote(root)
    root.mainloop()


if __name__ == "__main__":
    main()
