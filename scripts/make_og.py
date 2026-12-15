"""Generate /public/og.png (1200x630) for Policy Pulse link previews.

Pure Pillow, no network. Run: python scripts/make_og.py
"""
import glob
import os

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
NAV = (19, 34, 61, 255)          # --color-nav #13223d
INK = (255, 255, 255, 255)
MUTED = (196, 205, 220, 255)
PEN = (255, 215, 74, 255)        # --color-pen #ffd74a
SURFACE2 = (242, 245, 250, 255)
LINE = (214, 221, 233, 255)
ACCENT = (176, 122, 26, 255)

ROOT = "/e/AI Projects/Projects/Policy Pulse AI/web"


# Pillow cannot load woff2, so the OG image uses the Windows metric-compatible faces:
# Caladea (Cambria/NewsReader-like serif) and DejaVu Sans (Instrument Sans-like).
SERIF_PATH = "/c/Windows/Fonts/Caladea-Regular.ttf"
SANS_PATH = "/c/Windows/Fonts/DejaVuSans.ttf"
print("serif:", SERIF_PATH)
print("sans:", SANS_PATH)


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except (OSError, ValueError):
        return ImageFont.load_default()


SERIF = font(SERIF_PATH, 84)
SANS = font(SANS_PATH, 26)
SANS_SM = font(SANS_PATH, 22)
SANS_TINY = font(SANS_PATH, 19)
SANS_ANS = font(SANS_PATH, 23)

img = Image.new("RGBA", (W, H), NAV)
d = ImageDraw.Draw(img)


def put(xy, s, fnt, fill, anchor="la"):
    d.text(xy, s, font=fnt, fill=fill, anchor=anchor)


def wrap(s, fnt, max_w):
    lines, cur = [], ""
    for word in s.split():
        trial = f"{cur} {word}".strip()
        if d.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# soft amber glow, top-right
for i in range(240, 0, -4):
    alpha = int(6 * (1 - i / 280))
    if alpha <= 0:
        continue
    d.ellipse([W - 460 - i, -300 - i, W + 260 - i, 420 - i], fill=(255, 215, 74, alpha))

put((96, 96), "HR POLICY ASSISTANT", SANS_SM, PEN)

# headline, two serif lines
put((96, 150), "Answers your people", SERIF, INK)
can_w = d.textlength("can ", font=SERIF)
check_w = d.textlength("check", font=SERIF)

# yellow highlight behind "check"
d.rounded_rectangle([96 + can_w, 244, 96 + can_w + check_w, 344], radius=10, fill=PEN)
put((96 + can_w, 248), "check", SERIF, NAV)

# subhead, wrapped
sub = "Employees ask in plain words. Policy Pulse answers only from your own policies, quotes the exact lines — and says so when there is no answer."
y = 380
for line in wrap(sub, SANS, 900):
    put((96, y), line, SANS, MUTED)
    y += 34

# ---- example answer card
cx, cy, cw, ch = 96, 470, 1008, 132
d.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=14, fill=SURFACE2, outline=LINE, width=1)

# question bubble
d.rounded_rectangle([cx + 28, cy + 20, cx + 28 + 660, cy + 72], radius=26, fill=PEN)
put((cx + 48, cy + 46), "Can I take time off when my child is born?", font(SANS_PATH, 24), NAV)

# answer
put((cx + 28, cy + 92), "Yes — 16 weeks of paid parental leave after birth or adoption.", SANS_ANS, INK)

# source chip
chip_w, chip_h = 720, 30
d.rounded_rectangle([cx + 28, cy + 124, cx + 28 + chip_w, cy + 124 + chip_h], radius=15, fill=(255, 255, 255, 255), outline=LINE, width=1)
put((cx + 46, cy + 139), "Leave Policy · page 3 · Parental leave", SANS_TINY, ACCENT)

# citation badge
d.ellipse([cx + cw - 160, cy + 124, cx + cw - 160 + 48, cy + 124 + 48], fill=PEN)
put((cx + cw - 136, cy + 148), "1", font(SANS_PATH, 22), NAV)

# footer
put((96, 618), "policy-pulse-ai-theta.vercel.app", SANS_TINY, MUTED)

OUT = r"E:\AI Projects\Projects\Policy Pulse AI\web\public\og.png"
os.makedirs(os.path.dirname(OUT), exist_ok=True)
img.convert("RGB").save(OUT, "PNG")
print("wrote", OUT, img.size)
