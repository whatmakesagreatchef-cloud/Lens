"""The Chef Vision main window."""

from __future__ import annotations

import logging
import queue
import sys
import threading
import tkinter as tk
from typing import Callable

import customtkinter as ctk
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
PULSE_INTERVAL_MS = 450
MAX_FRAME_AGE = 2.0  # seconds; older frames count as "no picture"
ASK_LABEL = "ASK CHEF VISION"
NO_CAMERAS = "No cameras found"

# Small symbol shown before each quick-action label.
QUICK_ICONS = ("◉", "☰", "▦", "✿", "➜")


def configure_appearance() -> None:
    """Call once before creating the window."""
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")


class ChefVisionApp:
    def __init__(
        self,
        root: ctk.CTk,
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
        self._pulse_on = False
        self._refreshing = False
        self._photo: ImageTk.PhotoImage | None = None
        self._closed = False

        self.speak_var = tk.BooleanVar(value=settings.speak and speaker.available)

        self._build_window()
        self._show_startup_message()
        self.refresh_cameras()
        self._tick()

    # ------------------------------------------------------------------ layout
    def _build_window(self) -> None:
        root = self.root
        root.title(f"Chef Vision {__version__}")
        root.configure(fg_color=t.BG)
        root.minsize(1100, 720)
        root.geometry("1440x900")
        if sys.platform.startswith("win"):
            # CustomTkinter needs the window to exist before maximising.
            root.after(50, lambda: root.state("zoomed"))
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", lambda _e: self.stop_speaking())

        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(1, weight=1)

        self._build_header()

        body = ctk.CTkFrame(root, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=24, pady=(4, 24))
        body.grid_columnconfigure(0, weight=11, uniform="cols")
        body.grid_columnconfigure(1, weight=9, uniform="cols")
        body.grid_rowconfigure(0, weight=1)

        self._build_camera_card(body)

        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(16, 0))
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(2, weight=1)
        self._build_quick_actions(right)
        self._build_ask_card(right)
        self._build_response_card(right)

    def _card(self, parent, **grid) -> ctk.CTkFrame:
        card = ctk.CTkFrame(
            parent, fg_color=t.SURFACE, corner_radius=t.RADIUS, border_width=1, border_color=t.BORDER
        )
        card.grid(**grid)
        return card

    def _section_title(self, parent, text: str) -> ctk.CTkLabel:
        return ctk.CTkLabel(parent, text=text, font=t.font(13, "bold"), text_color=t.MUTED)

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self.root, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 14))
        header.grid_columnconfigure(1, weight=1)

        brand = ctk.CTkFrame(header, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            brand,
            text="◉",
            width=46,
            height=46,
            corner_radius=12,
            fg_color=t.ACCENT,
            text_color=t.ON_ACCENT,
            font=t.font(24, "bold"),
        ).grid(row=0, column=0, rowspan=2, padx=(0, 14))
        ctk.CTkLabel(brand, text="CHEF VISION", font=t.font(24, "bold"), text_color=t.TEXT).grid(
            row=0, column=1, sticky="sw"
        )
        ctk.CTkLabel(
            brand,
            text=f"AI eyes for your kitchen  ·  v{__version__}",
            font=t.font(12),
            text_color=t.MUTED,
        ).grid(row=1, column=1, sticky="nw")

        right = ctk.CTkFrame(header, fg_color="transparent")
        right.grid(row=0, column=2, sticky="e")
        ctk.CTkLabel(
            right,
            text="🔒  Photos are only sent when you ask",
            font=t.font(12),
            text_color=t.SUBTLE,
        ).grid(row=0, column=0, padx=(0, 16))
        self.activity = ctk.CTkLabel(
            right,
            text="●  READY",
            height=38,
            corner_radius=19,
            fg_color=t.GREEN_BG,
            text_color=t.GREEN,
            font=t.font(14, "bold"),
            padx=18,
        )
        self.activity.grid(row=0, column=1)

    def _build_camera_card(self, body) -> None:
        card = self._card(body, row=0, column=0, sticky="nsew")
        self.camera_card = card
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=t.PAD, pady=(t.PAD, 12))
        top.grid_columnconfigure(0, weight=1)
        self._section_title(top, "LIVE CAMERA").grid(row=0, column=0, sticky="w")

        self.camera_menu = ctk.CTkOptionMenu(
            top,
            values=["Searching..."],
            command=self._on_camera_chosen,
            width=300,
            height=40,
            corner_radius=t.RADIUS_SMALL,
            fg_color=t.SURFACE_2,
            button_color=t.SURFACE_2,
            button_hover_color=t.SURFACE_3,
            text_color=t.TEXT,
            dropdown_fg_color=t.SURFACE_2,
            dropdown_hover_color=t.SURFACE_3,
            dropdown_text_color=t.TEXT,
            font=t.font(14),
            dropdown_font=t.font(14),
            dynamic_resizing=False,
        )
        self.camera_menu.grid(row=0, column=1, padx=(12, 8))
        self.refresh_button = ctk.CTkButton(
            top,
            text="⟳  Refresh cameras",
            command=self.refresh_cameras,
            width=170,
            height=40,
            corner_radius=t.RADIUS_SMALL,
            fg_color=t.SURFACE_2,
            hover_color=t.SURFACE_3,
            text_color=t.TEXT,
            font=t.font(14, "bold"),
        )
        self.refresh_button.grid(row=0, column=2)

        # Rounded black frame holding the video. Its border glows amber while
        # a photo is being analysed.
        self.preview_frame = ctk.CTkFrame(
            card, fg_color=t.PREVIEW_BG, corner_radius=t.RADIUS_SMALL,
            border_width=3, border_color=t.PREVIEW_BG,
        )
        self.preview_frame.grid(row=1, column=0, sticky="nsew", padx=t.PAD)
        self.preview_frame.grid_columnconfigure(0, weight=1)
        self.preview_frame.grid_rowconfigure(0, weight=1)
        self.preview_area = tk.Frame(self.preview_frame, bg=t.PREVIEW_BG, highlightthickness=0)
        self.preview_area.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.preview_area.grid_propagate(False)
        self.preview = tk.Label(
            self.preview_area,
            bg=t.PREVIEW_BG,
            fg=t.MUTED,
            font=(t.FAMILY, 15),
            text="Starting camera...",
            justify="center",
        )
        self.preview.place(relx=0.5, rely=0.5, anchor="center")

        # Badge in the corner of the video: LIVE / ANALYSING / OFFLINE
        self.preview_badge = ctk.CTkLabel(
            self.preview_frame,
            text="",
            height=30,
            corner_radius=15,
            fg_color=t.SURFACE_2,
            bg_color=t.PREVIEW_BG,
            text_color=t.TEXT,
            font=t.font(12, "bold"),
            padx=12,
        )
        self.preview_badge.place(x=24, y=24)

        self.camera_status = ctk.CTkLabel(card, text="", font=t.font(13), text_color=t.MUTED)
        self.camera_status.grid(row=2, column=0, sticky="w", padx=t.PAD + 2, pady=(10, 14))

    def _build_quick_actions(self, parent) -> None:
        card = self._card(parent, row=0, column=0, sticky="ew")
        card.grid_columnconfigure((0, 1), weight=1, uniform="quick")
        self._section_title(card, "QUICK ACTIONS").grid(
            row=0, column=0, columnspan=2, sticky="w", padx=t.PAD, pady=(t.PAD, 10)
        )
        self.action_buttons: list[ctk.CTkButton] = []
        last = len(QUICK_ACTIONS) - 1
        for i, (action, icon) in enumerate(zip(QUICK_ACTIONS, QUICK_ICONS)):
            button = ctk.CTkButton(
                card,
                text=f"{icon}   {action.label}",
                command=lambda a=action: self.ask(a.prompt),
                height=52,
                corner_radius=t.RADIUS_SMALL,
                fg_color=t.SURFACE_2,
                hover_color=t.SURFACE_3,
                border_width=1,
                border_color=t.BORDER,
                text_color=t.TEXT,
                text_color_disabled=t.SUBTLE,
                font=t.font(14, "bold"),
                anchor="w",
            )
            alone = i == last and i % 2 == 0
            left = t.PAD if (i % 2 == 0) else 5
            right = t.PAD if (i % 2 == 1 or alone) else 5
            button.grid(
                row=1 + i // 2,
                column=i % 2,
                columnspan=2 if alone else 1,
                sticky="ew",
                padx=(left, right),
                pady=(0, t.PAD if i == last else 10),
            )
            self.action_buttons.append(button)

    def _build_ask_card(self, parent) -> None:
        card = self._card(parent, row=1, column=0, sticky="ew", pady=16)
        card.grid_columnconfigure(0, weight=1)
        self._section_title(card, "ASK CHEF VISION").grid(
            row=0, column=0, sticky="w", padx=t.PAD, pady=(t.PAD, 10)
        )
        self.question_entry = ctk.CTkEntry(
            card,
            placeholder_text="e.g.  Is anything missing from this station?",
            height=54,
            corner_radius=t.RADIUS_SMALL,
            fg_color=t.SURFACE_2,
            border_color=t.BORDER,
            border_width=1,
            text_color=t.TEXT,
            placeholder_text_color=t.SUBTLE,
            font=t.font(17),
        )
        self.question_entry.grid(row=1, column=0, sticky="ew", padx=t.PAD)
        self.question_entry.bind("<Return>", lambda _e: self.ask(self.question_entry.get()))

        self.ask_button = ctk.CTkButton(
            card,
            text=ASK_LABEL,
            command=lambda: self.ask(self.question_entry.get()),
            height=64,
            corner_radius=t.RADIUS_SMALL,
            fg_color=t.ACCENT,
            hover_color=t.ACCENT_HOVER,
            text_color=t.ON_ACCENT,
            text_color_disabled="#6B5424",
            font=t.font(20, "bold"),
        )
        self.ask_button.grid(row=2, column=0, sticky="ew", padx=t.PAD, pady=(12, t.PAD))
        self.action_buttons.append(self.ask_button)

    def _build_response_card(self, parent) -> None:
        card = self._card(parent, row=2, column=0, sticky="nsew")
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(3, weight=1)

        self._section_title(card, "CHEF VISION RESPONSE").grid(
            row=0, column=0, sticky="w", padx=t.PAD, pady=(t.PAD, 0)
        )
        self.response_meta = ctk.CTkLabel(
            card, text="", font=t.font(12), text_color=t.SUBTLE, anchor="w", justify="left"
        )
        self.response_meta.grid(row=1, column=0, sticky="ew", padx=t.PAD)

        self.progress = ctk.CTkProgressBar(
            card, mode="indeterminate", height=4, corner_radius=2,
            fg_color=t.SURFACE, progress_color=t.ACCENT,
        )
        self.progress.grid(row=2, column=0, sticky="ew", padx=t.PAD, pady=(6, 0))
        self.progress.grid_remove()

        self.response = ctk.CTkTextbox(
            card,
            font=t.font(20),
            fg_color="transparent",
            text_color=t.TEXT,
            wrap="word",
            border_width=0,
            height=120,
            scrollbar_button_color=t.SURFACE_2,
            scrollbar_button_hover_color=t.SURFACE_3,
        )
        self.response.grid(row=3, column=0, sticky="nsew", padx=(t.PAD - 6, 8), pady=(4, 4))
        self.response.configure(state="disabled")

        footer = ctk.CTkFrame(card, fg_color="transparent")
        footer.grid(row=4, column=0, sticky="ew", padx=t.PAD, pady=(0, t.PAD - 4))
        footer.grid_columnconfigure(0, weight=1)
        self.speak_switch = ctk.CTkSwitch(
            footer,
            text="Read answers aloud",
            variable=self.speak_var,
            command=self._on_speak_toggled,
            font=t.font(14),
            text_color=t.TEXT,
            progress_color=t.ACCENT,
            button_color=t.TEXT,
            button_hover_color="#FFFFFF",
            fg_color=t.SURFACE_3,
            state="normal" if self.speaker.available else "disabled",
        )
        self.speak_switch.grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            footer,
            text="■  Stop speaking",
            command=self.stop_speaking,
            width=150,
            height=38,
            corner_radius=t.RADIUS_SMALL,
            fg_color="transparent",
            hover_color=t.SURFACE_2,
            border_width=1,
            border_color=t.SURFACE_3,
            text_color=t.TEXT,
            font=t.font(13, "bold"),
        ).grid(row=0, column=1, sticky="e")

    # ----------------------------------------------------------------- helpers
    def _set_response(self, text: str, meta: str = "", colour: str = t.TEXT) -> None:
        self.response.configure(state="normal", text_color=colour)
        self.response.delete("1.0", "end")
        self.response.insert("1.0", text)
        self.response.configure(state="disabled")
        self.response_meta.configure(text=meta)

    def response_text(self) -> str:
        return self.response.get("1.0", "end").strip()

    def _show_startup_message(self) -> None:
        if self.settings.provider == "anthropic" and not self.settings.anthropic_api_key:
            self._set_response(
                "No AI key set up yet. The camera works, but to get answers: copy the file "
                ".env.example, rename the copy to .env, paste your Anthropic API key after "
                "ANTHROPIC_API_KEY= and restart Chef Vision. See README.md for help.",
                colour=t.AMBER,
            )
        else:
            self._set_response(
                "Point the camera at your station, then tap a quick action or type a "
                "question and press Ask Chef Vision."
            )

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        for button in self.action_buttons:
            button.configure(state=state)
        if busy:
            self.ask_button.configure(text="ANALYSING…")
            self.preview_frame.configure(border_color=t.ACCENT)
            self.progress.grid()
            self.progress.start()
            self._pulse()
        else:
            self.ask_button.configure(text=ASK_LABEL)
            self.preview_frame.configure(border_color=t.PREVIEW_BG)
            self.progress.stop()
            self.progress.grid_remove()
            self.activity.configure(text="●  READY", fg_color=t.GREEN_BG, text_color=t.GREEN)

    def _pulse(self) -> None:
        """Blink the header badge while a photo is being analysed."""
        if not self._busy or self._closed:
            return
        self._pulse_on = not self._pulse_on
        self.activity.configure(
            text="●  ANALYSING IMAGE" if self._pulse_on else "○  ANALYSING IMAGE",
            fg_color=t.AMBER_BG,
            text_color=t.AMBER,
        )
        self.root.after(PULSE_INTERVAL_MS, self._pulse)

    # ----------------------------------------------------------------- cameras
    def refresh_cameras(self) -> None:
        if self._refreshing:
            return
        self._refreshing = True
        self.refresh_button.configure(state="disabled", text="Searching…")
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
        self.refresh_button.configure(state="normal", text="⟳  Refresh cameras")
        self._cameras = cameras
        log.info("Cameras found: %s", [c.label for c in cameras])

        if not cameras:
            self.camera.select(None)
            self.camera_menu.configure(values=[NO_CAMERAS])
            self.camera_menu.set(NO_CAMERAS)
            return

        self.camera_menu.configure(values=[c.label for c in cameras])
        current = self.camera.camera
        match = next((c for c in cameras if current and c.id == current.id), None)
        if match is not None:
            self.camera_menu.set(match.label)  # keep the camera that's running
        else:
            self._select_camera(cameras[0])

    def _on_camera_chosen(self, label: str) -> None:
        chosen = next((c for c in self._cameras if c.label == label), None)
        if chosen is not None and (not self.camera.camera or chosen.id != self.camera.camera.id):
            self._select_camera(chosen)

    def _select_camera(self, info: CameraInfo) -> None:
        self.camera_menu.set(info.label)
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
                colour=t.AMBER,
            )
            return
        try:
            assistant = self._get_assistant()
        except VisionError as exc:
            self._set_response(str(exc), colour=t.AMBER)
            return

        self._set_busy(True)
        self._set_response("Looking…", meta=f"You asked: {question}", colour=t.MUTED)

        def work() -> None:
            self._events.put(("answer", assistant.ask(frame, question)))

        threading.Thread(target=work, name="chef-vision-ask", daemon=True).start()

    def _show_answer(self, answer: ChefAnswer) -> None:
        self._set_busy(False)
        meta = f"You asked: {answer.question}   ·   {answer.seconds:.1f}s"
        self._set_response(answer.text, meta=meta, colour=t.TEXT if answer.ok else t.AMBER)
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

    def _update_badges(self, status: CameraStatus) -> None:
        name = self.camera.camera.label if self.camera.camera else ""
        colour = {CameraStatus.LIVE: t.GREEN, CameraStatus.DISCONNECTED: t.RED}.get(status, t.MUTED)
        self.camera_status.configure(
            text=f"●  {status.value}" + (f"   ·   {name}" if name else ""), text_color=colour
        )

        if self._busy:
            badge = ("◉  FRAME SENT · ANALYSING", t.AMBER_BG, t.AMBER)
        elif status == CameraStatus.LIVE:
            badge = ("●  LIVE", t.RED_BG, t.RED)
        elif status == CameraStatus.DISCONNECTED:
            badge = ("●  OFFLINE", t.SURFACE_2, t.MUTED)
        else:
            badge = ("", None, None)
        text, bg, fg = badge
        if text:
            self.preview_badge.configure(text=text, fg_color=bg, text_color=fg)
            self.preview_badge.place(x=24, y=24)
        else:
            self.preview_badge.place_forget()

    def _update_preview(self) -> None:
        status = self.camera.status
        self._update_badges(status)

        frame = self.camera.latest_frame(max_age=MAX_FRAME_AGE)
        if frame is None:
            message = {
                CameraStatus.NO_CAMERA: "No camera selected\n\nPlug one in and press Refresh cameras",
                CameraStatus.CONNECTING: "Connecting to camera…",
                CameraStatus.DISCONNECTED: "Camera disconnected\n\nCheck the cable — reconnecting…",
                CameraStatus.LIVE: "Waiting for picture…",
            }[status]
            if self._refreshing and status == CameraStatus.NO_CAMERA:
                message = "Searching for cameras…"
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
