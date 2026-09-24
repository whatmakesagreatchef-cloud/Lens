"""Colours, sizes and fonts for the dark, kitchen-friendly look."""

import customtkinter as ctk

# Surfaces, darkest to lightest
BG = "#0B0E12"
SURFACE = "#14181E"        # cards
SURFACE_2 = "#1C2129"      # buttons, inputs
SURFACE_3 = "#262C36"      # hover
BORDER = "#232933"
PREVIEW_BG = "#050608"

TEXT = "#F3F4F6"
MUTED = "#8B95A5"
SUBTLE = "#5B6472"

ACCENT = "#F5A524"         # amber: main action
ACCENT_HOVER = "#FFB84D"
ON_ACCENT = "#1A1204"

GREEN = "#34D399"
GREEN_BG = "#0E2A20"
RED = "#F87171"
RED_BG = "#3A1518"
AMBER = "#FBBF24"
AMBER_BG = "#3A2A0C"

RADIUS = 16
RADIUS_SMALL = 12
PAD = 18

FAMILY = "Segoe UI"


def font(size: int, weight: str = "normal") -> ctk.CTkFont:
    return ctk.CTkFont(family=FAMILY, size=size, weight=weight)
