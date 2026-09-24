"""The Chef Vision main window."""

from __future__ import annotations

import logging
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk
from typing import Callable

import cv2
from PIL import Image, ImageTk

from chef_vision import __version__
from chef_vision.assistant import QUICK_ACTIONS, ChefAnswer, ChefAssistant
from chef_vision.camera import CameraInfo, CameraManager, CameraRegistry, CameraStatus
from chef_vision.config import Settings
from chef_vision.speech import Speaker
from chef_vision.ui import theme as t
from chef_vision.vision import VisionError, VisionProvider

log = logging.getLogger(__name__)

PREVIEW_INTERVAL_MS = 33
MAX_FRAME_AGE = 2.0  # seconds; older frames count as "no picture"


class ChefVisionApp:
    def __init__(
        self,
        root: tk.Tk,
        settings: Settings,
        registry: CameraRegistry,
        camera: CameraManager,
        speaker: Speaker,
        provider_factory: Callable[[Settings], VisionProvider],
    ) -> None:
        self.root = root
        self.settings = settings
        self.registry = registry
        self.camera = camera
        self.speaker = speaker
        self.provider_factory = provider_factory

        self._assistant: ChefAssistant | None = None
        self._cameras: list[CameraInfo] = []
        self._events: queue.Queue = queue.Queue()
        self._busy = False
        self._refreshing = False
        self._photo: ImageTk.PhotoImage | None = None
        self._closed = False

        self.speak_var = tk.BooleanVar(value=settings.speak and speaker.available)
        self.question_var = tk.StringVar()
        self.camera_var = tk.StringVar()

        self._build_window()
        self._show_startup_message()
        self.refresh_cameras()
        self._tick()

    # ------------------------------------------------------------------ layout
    def _build_window(self) -> None:
        root = self.root
        root.title(f"Chef Vision {__version__}")
        root.configure(bg=t.BG)
        root.minsize(1000, 680)
        root.geometry("1360x860")
        if sys.platform.startswith("win"):
            try:
                root.state("zoomed")
            except tk.TclError:
                pass
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", lambda _e: self.stop_speaking())

        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(
            "Chef.TCombobox",
            fieldbackground=t.PANEL_LIGHT,
            background=t.PANEL_LIGHT,
            foreground=t.TEXT,
            arrowcolor=t.TEXT,
            padding=8,
        )
        style.map(
            "Chef.TCombobox",
            fieldbackground=[("readonly", t.PANEL_LIGHT)],
            foreground=[("readonly", t.TEXT)],
            selectbackground=[("readonly", t.PANEL_LIGHT)],
            selectforeground=[("readonly", t.TEXT)],
        )
        root.option_add("*TCombobox*Listbox.font", t.BODY_FONT)
        root.option_add("*TCombobox*Listbox.background", t.PANEL_LIGHT)
        root.option_add("*TCombobox*Listbox.foreground", t.TEXT)
        style.configure("Chef.Vertical.TScrollbar", background=t.PANEL_LIGHT, troughcolor=t.PANEL)

        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)

        # Header ------------------------------------------------------------
        header = tk.Frame(root, bg=t.BG)
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 6))
        header.columnconfigure(1, weight=1)
        tk.Label(header, text="CHEF VISION", font=t.TITLE_FONT, bg=t.BG, fg=t.TEXT).grid(
            row=0, column=0, sticky="w"
        )
        tk.Label(
            header,
            text="Camera stays on this computer. One photo is sent only when you ask.",
            font=(t.FONT, 11),
            bg=t.BG,
            fg=t.MUTED,
        ).grid(row=0, column=1, sticky="w", padx=20)
        self.activity = tk.Label(
            header, text="READY", font=t.STATUS_FONT, bg=t.OK, fg="#08130b", padx=18, pady=6
        )
        self.activity.grid(row=0, column=2, sticky="e")

        body = tk.Frame(root, bg=t.BG)
        body.grid(row=1, column=0, sticky="nsew", padx=20, pady=(6, 18))
        body.columnconfigure(0, weight=5, uniform="cols")
        body.columnconfigure(1, weight=4, uniform="cols")
        body.rowconfigure(0, weight=1)

        self._build_camera_panel(body)
        self._build_assistant_panel(body)

    def _button(
        self, parent, text, command, bg, active, font=t.BUTTON_FONT, fg=t.TEXT, pady=10, padx=14
    ):
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=font,
            bg=bg,
            fg=fg,
            activebackground=active,
            activeforeground=fg,
            disabledforeground="#6b7280",
            relief="flat",
            bd=0,
            cursor="hand2",
            highlightthickness=0,
            pady=pady,
            padx=padx,
        )

    def _build_camera_panel(self, body: tk.Frame) -> None:
        panel = tk.Frame(body, bg=t.PANEL, padx=14, pady=14)
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(2, weight=1)

        tk.Label(panel, text="LIVE CAMERA", font=t.HEADING_FONT, bg=t.PANEL, fg=t.MUTED).grid(
            row=0, column=0, sticky="w"
        )

        controls = tk.Frame(panel, bg=t.PANEL)
        controls.grid(row=1, column=0, sticky="ew", pady=(8, 10))
        controls.columnconfigure(0, weight=1)
        self.camera_box = ttk.Combobox(
            controls,
            textvariable=self.camera_var,
            state="readonly",
            style="Chef.TCombobox",
            font=t.BODY_FONT,
        )
        self.camera_box.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.camera_box.bind("<<ComboboxSelected>>", self._on_camera_chosen)
        self.refresh_button = self._button(
            controls, "REFRESH CAMERAS", self.refresh_cameras, t.PANEL_LIGHT, "#323a45", pady=6
        )
        self.refresh_button.grid(row=0, column=1)

        # The border of this frame turns red while a photo is being analysed.
        self.preview_border = tk.Frame(panel, bg=t.PANEL, padx=4, pady=4)
        self.preview_border.grid(row=2, column=0, sticky="nsew")
        self.preview_border.columnconfigure(0, weight=1)
        self.preview_border.rowconfigure(0, weight=1)
        self.preview_area = tk.Frame(self.preview_border, bg="black")
        self.preview_area.grid(row=0, column=0, sticky="nsew")
        self.preview_area.grid_propagate(False)
        self.preview = tk.Label(
            self.preview_area, bg="black", fg=t.MUTED, font=t.HEADING_FONT, text="Starting camera..."
        )
        self.preview.place(relx=0.5, rely=0.5, anchor="center")

        self.camera_status = tk.Label(panel, text="", font=t.BODY_FONT, bg=t.PANEL, fg=t.MUTED)
        self.camera_status.grid(row=3, column=0, sticky="w", pady=(8, 0))

    def _build_assistant_panel(self, body: tk.Frame) -> None:
        panel = tk.Frame(body, bg=t.PANEL, padx=14, pady=14)
        panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(7, weight=1)

        tk.Label(panel, text="QUICK ACTIONS", font=t.HEADING_FONT, bg=t.PANEL, fg=t.MUTED).grid(
            row=0, column=0, sticky="w"
        )
        quick = tk.Frame(panel, bg=t.PANEL)
        quick.grid(row=1, column=0, sticky="ew", pady=(8, 12))
        quick.columnconfigure((0, 1), weight=1, uniform="quick")
        self.action_buttons: list[tk.Button] = []
        for i, action in enumerate(QUICK_ACTIONS):
            button = self._button(
                quick, action.label, lambda a=action: self.ask(a.prompt), t.QUICK, t.QUICK_ACTIVE,
                pady=12, padx=4,
            )
            last_alone = i == len(QUICK_ACTIONS) - 1 and i % 2 == 0
            button.grid(
                row=i // 2, column=i % 2, columnspan=2 if last_alone else 1,
                sticky="ew", padx=3, pady=3,
            )
            self.action_buttons.append(button)

        tk.Label(panel, text="ASK CHEF VISION:", font=t.HEADING_FONT, bg=t.PANEL, fg=t.MUTED).grid(
            row=2, column=0, sticky="w"
        )
        self.question_entry = tk.Entry(
            panel,
            textvariable=self.question_var,
            font=t.ENTRY_FONT,
            bg=t.PANEL_LIGHT,
            fg=t.TEXT,
            insertbackground=t.TEXT,
            relief="flat",
            highlightthickness=0,
        )
        self.question_entry.grid(row=3, column=0, sticky="ew", pady=(6, 10), ipady=10)
        self.question_entry.bind("<Return>", lambda _e: self.ask(self.question_var.get()))

        self.ask_button = self._button(
            panel,
            "ASK CHEF VISION",
            lambda: self.ask(self.question_var.get()),
            t.ACCENT,
            t.ACCENT_ACTIVE,
            font=t.BIG_BUTTON_FONT,
            fg="#1a1204",
            pady=16,
        )
        self.ask_button.grid(row=4, column=0, sticky="ew")
        self.action_buttons.append(self.ask_button)

        tk.Label(
            panel, text="CHEF VISION RESPONSE:", font=t.HEADING_FONT, bg=t.PANEL, fg=t.MUTED
        ).grid(row=5, column=0, sticky="w", pady=(16, 0))
        self.response_meta = tk.Label(panel, text="", font=(t.FONT, 12), bg=t.PANEL, fg=t.MUTED)
        self.response_meta.grid(row=6, column=0, sticky="w")

        response_frame = tk.Frame(panel, bg=t.PANEL_LIGHT)
        response_frame.grid(row=7, column=0, sticky="nsew", pady=(6, 10))
        response_frame.columnconfigure(0, weight=1)
        response_frame.rowconfigure(0, weight=1)
        self.response = tk.Text(
            response_frame,
            font=t.RESPONSE_FONT,
            bg=t.PANEL_LIGHT,
            fg=t.TEXT,
            wrap="word",
            relief="flat",
            highlightthickness=0,
            padx=14,
            pady=12,
            height=6,
            state="disabled",
            cursor="arrow",
        )
        self.response.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(
            response_frame, command=self.response.yview, style="Chef.Vertical.TScrollbar"
        )
        scroll.grid(row=0, column=1, sticky="ns")
        self.response.configure(yscrollcommand=scroll.set)

        speech_row = tk.Frame(panel, bg=t.PANEL)
        speech_row.grid(row=8, column=0, sticky="ew")
        tk.Checkbutton(
            speech_row,
            text="Read answers aloud",
            variable=self.speak_var,
            command=self._on_speak_toggled,
            font=t.BODY_FONT,
            bg=t.PANEL,
            fg=t.TEXT,
            selectcolor=t.PANEL_LIGHT,
            activebackground=t.PANEL,
            activeforeground=t.TEXT,
            highlightthickness=0,
            state="normal" if self.speaker.available else "disabled",
        ).pack(side="left")
        self._button(
            speech_row, "STOP SPEAKING", self.stop_speaking, t.PANEL_LIGHT, "#323a45", pady=6
        ).pack(side="right")

    # ----------------------------------------------------------------- helpers
    def _set_response(self, text: str, meta: str = "", colour: str = t.TEXT) -> None:
        self.response.configure(state="normal", fg=colour)
        self.response.delete("1.0", "end")
        self.response.insert("1.0", text)
        self.response.configure(state="disabled")
        self.response_meta.configure(text=meta)

    def _show_startup_message(self) -> None:
        if self.settings.provider == "anthropic" and not self.settings.anthropic_api_key:
            self._set_response(
                "No AI key set up yet. The camera works, but to get answers: copy the file "
                ".env.example, rename the copy to .env, paste your Anthropic API key after "
                "ANTHROPIC_API_KEY= and restart Chef Vision. See README.md for help.",
                colour=t.WARN,
            )
        else:
            self._set_response(
                "Point the camera at your station, then press a quick action or type a "
                "question and press ASK CHEF VISION."
            )

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        for button in self.action_buttons:
            button.configure(state=state)
        if busy:
            self.activity.configure(text="● ANALYSING IMAGE…", bg=t.BUSY, fg="white")
            self.preview_border.configure(bg=t.BUSY)
        else:
            self.activity.configure(text="READY", bg=t.OK, fg="#08130b")
            self.preview_border.configure(bg=t.PANEL)

    # ----------------------------------------------------------------- cameras
    def refresh_cameras(self) -> None:
        if self._refreshing:
            return
        self._refreshing = True
        self.refresh_button.configure(state="disabled", text="SEARCHING...")
        in_use = {self.camera.camera.id} if self.camera.camera else set()

        def work() -> None:
            try:
                cameras = self.registry.list_cameras(in_use=in_use)
            except Exception:
                log.exception("Camera refresh failed")
                cameras = []
            self._events.put(("cameras", cameras))

        threading.Thread(target=work, name="camera-refresh", daemon=True).start()

    def _apply_camera_list(self, cameras: list[CameraInfo]) -> None:
        self._refreshing = False
        self.refresh_button.configure(state="normal", text="REFRESH CAMERAS")
        self._cameras = cameras
        self.camera_box.configure(values=[c.label for c in cameras])
        log.info("Cameras found: %s", [c.label for c in cameras])

        if not cameras:
            self.camera.select(None)
            self.camera_var.set("")
            self.camera_box.set("No cameras found")
            return

        current = self.camera.camera
        match = next((c for c in cameras if current and c.id == current.id), None)
        if match is not None:
            self.camera_var.set(match.label)  # keep the camera that's running
        else:
            self._select_camera(cameras[0])

    def _on_camera_chosen(self, _event=None) -> None:
        index = self.camera_box.current()
        if 0 <= index < len(self._cameras):
            chosen = self._cameras[index]
            if not self.camera.camera or chosen.id != self.camera.camera.id:
                self._select_camera(chosen)

    def _select_camera(self, info: CameraInfo) -> None:
        self.camera_var.set(info.label)
        self.camera.select(info)

    # ------------------------------------------------------------ asking the AI
    def _get_assistant(self) -> ChefAssistant:
        if self._assistant is None:
            self._assistant = ChefAssistant(self.provider_factory(self.settings))
        return self._assistant

    def ask(self, question: str) -> None:
        if self._busy:
            return
        question = (question or "").strip() or QUICK_ACTIONS[0].prompt
        self.stop_speaking()

        # Privacy: this is the ONLY place a frame is taken for analysis, and it
        # only runs when the chef presses a button or hits Enter.
        frame = self.camera.latest_frame(max_age=MAX_FRAME_AGE)
        if frame is None:
            self._set_response(
                "I can't see anything right now. Make sure a camera is selected and the live "
                "preview is showing, then try again.",
                colour=t.WARN,
            )
            return
        try:
            assistant = self._get_assistant()
        except VisionError as exc:
            self._set_response(str(exc), colour=t.WARN)
            return

        self._set_busy(True)
        self._set_response("Looking...", meta=f"You asked: {question}", colour=t.MUTED)

        def work() -> None:
            self._events.put(("answer", assistant.ask(frame, question)))

        threading.Thread(target=work, name="chef-vision-ask", daemon=True).start()

    def _show_answer(self, answer: ChefAnswer) -> None:
        self._set_busy(False)
        meta = f"You asked: {answer.question}   ·   {answer.seconds:.1f}s"
        self._set_response(answer.text, meta=meta, colour=t.TEXT if answer.ok else t.WARN)
        if answer.ok and self.speak_var.get():
            self.speaker.speak(answer.text)

    # ------------------------------------------------------------------ speech
    def stop_speaking(self) -> None:
        self.speaker.stop()

    def _on_speak_toggled(self) -> None:
        self.speaker.enabled = self.speak_var.get()
        if not self.speaker.enabled:
            self.speaker.stop()

    # -------------------------------------------------------------- main loop
    def _tick(self) -> None:
        if self._closed:
            return
        try:
            while True:
                kind, payload = self._events.get_nowait()
                if kind == "cameras":
                    self._apply_camera_list(payload)
                elif kind == "answer":
                    self._show_answer(payload)
        except queue.Empty:
            pass

        self._update_preview()
        self.root.after(PREVIEW_INTERVAL_MS, self._tick)

    def _update_preview(self) -> None:
        status = self.camera.status
        colour = {CameraStatus.LIVE: t.OK, CameraStatus.DISCONNECTED: t.BUSY}.get(status, t.MUTED)
        name = self.camera.camera.label if self.camera.camera else ""
        self.camera_status.configure(
            text=f"● {status.value}" + (f"  —  {name}" if name else ""), fg=colour
        )

        frame = self.camera.latest_frame(max_age=MAX_FRAME_AGE)
        if frame is None:
            message = {
                CameraStatus.NO_CAMERA: "No camera selected.\nPlug one in and press REFRESH CAMERAS.",
                CameraStatus.CONNECTING: "Connecting to camera...",
                CameraStatus.DISCONNECTED: "Camera disconnected.\nCheck the cable - reconnecting...",
                CameraStatus.LIVE: "Waiting for picture...",
            }[status]
            if self._refreshing and status == CameraStatus.NO_CAMERA:
                message = "Searching for cameras..."
            self._photo = None
            self.preview.configure(image="", text=message)
            return

        area_w = max(self.preview_area.winfo_width(), 50)
        area_h = max(self.preview_area.winfo_height(), 50)
        height, width = frame.shape[:2]
        scale = min(area_w / width, area_h / height)
        size = (max(1, int(width * scale)), max(1, int(height * scale)))
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(rgb).resize(size, Image.BILINEAR)
        self._photo = ImageTk.PhotoImage(image)
        self.preview.configure(image=self._photo, text="")

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.speaker.stop()
        self.camera.stop()
        self.root.destroy()
