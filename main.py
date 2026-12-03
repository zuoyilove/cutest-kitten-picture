"""Cutest Kitten Picture Showdown — entry program (pure standard library).

Draws, with the Python standard library only — no third-party package,
no randomness, no network and no clock — a single picture of a cream
kitten curled up fast asleep, hugging a big pink yarn ball, a little
butterfly hovering above its head, on a soft round rug.  The kitten is
the whole point of the frame: closed happy eyes, pink nose, blush
cheeks, paws wrapped around the yarn.

Writes ``entry.png`` (1024x1024, RGB) into ``$MAKEFUN_OUTPUT_DIR``
(default ``/output``).  Runs byte-identically every time: every
coordinate is a literal and the PNG is encoded by hand with fixed
zlib settings.  The picture is painted into one RGB bytearray with
per-row span fills (slice assignment, C speed), so it runs in seconds
with no supersampling pass.

Scene is original to this entry (not a copy of any earlier cat entry):
sleeping curled kitten + yarn ball + butterfly, instead of a kitten
peeking out of a box.
"""

import math
import os
import struct
import zlib

W = 1024        # final width / height
H = 1024
STRIDE = W * 3  # bytes per row

# The canvas: one RGB bytearray, row-major, top to bottom.
_buf = bytearray(W * H * 3)


def _c(r, g, b):
    return bytes((r, g, b))


SKY_TOP = _c(255, 233, 243)
SKY_BOT = _c(255, 243, 220)
SUN = _c(255, 214, 130)
SUN_INNER = _c(255, 228, 165)
DOT = _c(255, 205, 190)

RUG = _c(246, 201, 212)
RUG_INNER = _c(250, 219, 228)
RUG_EDGE = _c(238, 183, 197)

CREAM = _c(255, 246, 232)
CREAM_DEEP = _c(247, 227, 194)
CREAM_EDGE = _c(235, 201, 160)
PATCH = _c(242, 166, 94)
PATCH_DARK = _c(217, 123, 41)
PINK = _c(255, 158, 187)
PINK_DARK = _c(244, 114, 153)
EYE = _c(74, 44, 26)
WHITE = _c(255, 255, 255)
BLUSH = _c(255, 183, 197)
NOSE = _c(235, 105, 135)
YARN = _c(242, 125, 143)
YARN_DARK = _c(208, 82, 104)
YARN_LIGHT = _c(250, 160, 175)
HEART = _c(244, 114, 153)
WHISKER = _c(150, 115, 90)
WING = _c(201, 167, 245)
WING_DARK = _c(168, 127, 232)
WING_SPOT = _c(255, 255, 255)


def _span(y, x0, x1, rgb):
    """Fill pixels [x0, x1) on row y with the 3-byte colour rgb."""
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 > W:
        x1 = W
    if x1 <= x0:
        return
    i = y * STRIDE + x0 * 3
    _buf[i:i + (x1 - x0) * 3] = rgb * (x1 - x0)


def _rect(x0, y0, x1, y1, rgb):
    """Fill the axis-aligned rectangle [x0, x1) x [y0, y1)."""
    for y in range(max(0, y0), min(H, y1)):
        _span(y, x0, x1, rgb)


def _ellipse(cx, cy, rx, ry, rgb):
    """Fill an ellipse centred at (cx, cy) with radii rx, ry."""
    if rx <= 0 or ry <= 0:
        return
    y0 = max(0, int(math.ceil(cy - ry)))
    y1 = min(H, int(math.floor(cy + ry)) + 1)
    for y in range(y0, y1):
        dy = (y - cy) / ry
        dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
        _span(y, int(math.ceil(cx - dx)), int(math.floor(cx + dx)) + 1, rgb)


def _disc(cx, cy, r, rgb):
    """Fill a disc of radius r (floats allowed) centred at (cx, cy)."""
    _ellipse(cx, cy, r, r, rgb)


def _poly(points, rgb):
    """Fill a polygon (even-odd scanline fill, y down)."""
    ys = [p[1] for p in points]
    y0 = max(0, min(ys))
    y1 = min(H, max(ys) + 1)
    n = len(points)
    for y in range(y0, y1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x0, yy0 = points[i]
            x1, yy1 = points[(i + 1) % n]
            if (yy0 <= yc < yy1) or (yy1 <= yc < yy0):
                t = (yc - yy0) / (yy1 - yy0)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            _span(y, int(math.ceil(xs[k])), int(math.ceil(xs[k + 1])), rgb)


def _round_rect(x0, y0, x1, y1, r, rgb):
    """Fill a rectangle with corners rounded by radius r."""
    mid_y0 = y0 + r
    mid_y1 = y1 - r
    for y in range(max(0, y0), min(H, y1)):
        if y < mid_y0:
            t = (y + 0.5 - mid_y0) / r
            dx = r * math.sqrt(max(0.0, 1.0 - t * t))
            _span(y, int(math.ceil(x0 + r - dx)),
                  int(math.floor(x1 - r + dx)) + 1, rgb)
        elif y >= mid_y1:
            t = (y + 0.5 - mid_y1) / r
            dx = r * math.sqrt(max(0.0, 1.0 - t * t))
            _span(y, int(math.ceil(x0 + r - dx)),
                  int(math.floor(x1 - r + dx)) + 1, rgb)
        else:
            _span(y, x0, x1, rgb)


def _line(x0, y0, x1, y1, w, rgb):
    """Draw a thick line by stamping discs along the segment."""
    dx = x1 - x0
    dy = y1 - y0
    length = math.hypot(dx, dy)
    if length == 0:
        _disc(x0, y0, w / 2, rgb)
        return
    step = max(1.0, w / 3.0)
    n = int(length / step) + 1
    r = w / 2
    for i in range(n + 1):
        t = i / n
        _disc(int(round(x0 + dx * t)), int(round(y0 + dy * t)), r, rgb)


def _arc(cx, cy, rx, ry, start_deg, end_deg, w, rgb):
    """Draw a thick arc (angles in degrees, 0 = 3 o'clock, clockwise)."""
    a0 = math.radians(start_deg)
    a1 = math.radians(end_deg)
    if a1 <= a0:
        a1 += 2 * math.pi
    arc_len = max(rx, ry) * (a1 - a0)
    steps = max(8, int(arc_len / max(1.0, w / 3.0)))
    r = w / 2
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        _disc(int(round(cx + rx * math.cos(a))),
              int(round(cy + ry * math.sin(a))), r, rgb)


def _heart(cx, cy, size, rgb):
    """A small heart centred at (cx, cy): two discs + a triangle."""
    r = size // 2
    _disc(cx - r // 2, cy, r // 2, rgb)
    _disc(cx + r // 2, cy, r // 2, rgb)
    _poly([(cx - r, cy), (cx + r, cy), (cx, cy + size)], rgb)


def _background():
    # Vertical pink-to-cream gradient, drawn row by row (deterministic).
    for y in range(H):
        t = y / (H - 1)
        col = bytes((
            int(SKY_TOP[0] + (SKY_BOT[0] - SKY_TOP[0]) * t),
            int(SKY_TOP[1] + (SKY_BOT[1] - SKY_TOP[1]) * t),
            int(SKY_TOP[2] + (SKY_BOT[2] - SKY_TOP[2]) * t),
        ))
        _span(y, 0, W, col)
    # Soft sun, top right.
    _disc(880, 130, 95, SUN)
    _disc(880, 130, 62, SUN_INNER)
    # Faint polka dots.
    for (x, y, r) in [(140, 140, 14), (120, 420, 11), (900, 420, 13),
                      (240, 90, 9), (700, 80, 9), (70, 640, 11),
                      (950, 640, 9), (330, 150, 8), (620, 140, 7)]:
        _disc(x, y, r, DOT)
    # Round rug on the floor.
    _ellipse(512, 880, 430, 118, RUG_EDGE)
    _ellipse(512, 880, 418, 110, RUG)
    _ellipse(512, 880, 345, 88, RUG_INNER)


def _butterfly():
    # Little lilac butterfly hovering above the kitten's head.
    bx, by = 700, 205
    # Upper wings.
    _ellipse(bx - 38, by - 18, 36, 26, WING)
    _ellipse(bx + 38, by - 18, 36, 26, WING)
    # Lower wings.
    _ellipse(bx - 30, by + 22, 24, 18, WING_DARK)
    _ellipse(bx + 30, by + 22, 24, 18, WING_DARK)
    # Wing spots.
    _disc(bx - 38, by - 18, 9, WING_SPOT)
    _disc(bx + 38, by - 18, 9, WING_SPOT)
    # Body + antennae.
    _ellipse(bx, by, 7, 22, EYE)
    _arc(bx - 4, by - 34, 14, 14, 200, 290, 3, EYE)
    _arc(bx + 4, by - 34, 14, 14, 250, 340, 3, EYE)


def _tail():
    # Tail wrapping around the bottom of the curled-up body, peeking
    # out below and beside the body oval.
    _arc(512, 640, 268, 268, 18, 162, 60, CREAM_DEEP)
    # Orange stripes on the tail.
    _arc(512, 640, 268, 268, 30, 48, 60, PATCH)
    _arc(512, 640, 268, 268, 84, 102, 60, PATCH)
    _arc(512, 640, 268, 268, 132, 150, 60, PATCH)
    # Tail tip, cream, at the right end of the curl.
    _disc(772, 724, 32, CREAM)


def _body():
    # Curled-up sleeping body: a soft ring with a pale belly patch.
    _ellipse(512, 640, 306, 216, CREAM_EDGE)
    _ellipse(512, 640, 292, 202, CREAM)
    # Orange patch on the back, upper right.
    _ellipse(650, 520, 62, 42, PATCH)
    _ellipse(688, 545, 30, 20, PATCH)
    # Belly patch, lower middle.
    _ellipse(520, 720, 190, 105, _c(255, 253, 246))


def _head():
    cx, cy, r = 420, 585, 142
    # Ears.
    _poly([(cx - 108, cy - 78), (cx - 128, cy - 196), (cx - 12, cy - 118)],
          CREAM)
    _poly([(cx + 108, cy - 78), (cx + 128, cy - 196), (cx + 12, cy - 118)],
          CREAM)
    _poly([(cx - 92, cy - 88), (cx - 106, cy - 168), (cx - 34, cy - 112)],
          PINK)
    _poly([(cx + 92, cy - 88), (cx + 106, cy - 168), (cx + 34, cy - 112)],
          PINK)
    # Head (thin outline first so the face reads distinct from the body).
    _disc(cx, cy, r + 5, CREAM_EDGE)
    _disc(cx, cy, r, CREAM)
    # Forehead patch between the ears.
    _ellipse(cx - 6, cy - 108, 52, 30, PATCH)
    for dx in (-46, -6, 34):
        _round_rect(cx + dx - 9, cy - r + 34, cx + dx + 9, cy - r + 88,
                    8, PATCH_DARK)
    # Cream muzzle patch.
    _ellipse(cx, cy + 82, 88, 50, _c(255, 253, 246))
    # Blush.
    _ellipse(cx - 108, cy + 66, 30, 17, BLUSH)
    _ellipse(cx + 108, cy + 66, 30, 17, BLUSH)
    # Closed happy eyes: upside-down-U arcs (asleep and content).
    for ex in (cx - 62, cx + 62):
        _arc(ex, cy - 8, 26, 22, 180, 360, 7, EYE)
    # Nose + sleepy little mouth.
    _poly([(cx - 22, cy + 52), (cx + 22, cy + 52), (cx, cy + 78)], NOSE)
    _arc(cx - 20, cy + 88, 20, 20, 10, 170, 4, PATCH_DARK)
    _arc(cx + 20, cy + 88, 20, 20, 10, 170, 4, PATCH_DARK)
    # Whiskers, short and drooping with sleep.
    for side in (-1, 1):
        for k, (y0, y1) in enumerate(((cy + 46, cy + 40),
                                     (cy + 66, cy + 66),
                                     (cy + 86, cy + 96))):
            x0 = cx + side * 96
            x1 = cx + side * (158 + 6 * k)
            _line(x0, y0, x1, y1, 3, WHISKER)


def _yarn():
    # Big pink yarn ball the kitten hugs, bottom right of the head.
    bx, by, br = 640, 720, 88
    _disc(bx, by, br, YARN)
    _disc(bx - 20, by - 24, 42, YARN_LIGHT)
    # Yarn strands drawn over the highlight so the ball reads as wound yarn.
    _arc(bx, by, br, br, 200, 340, 6, YARN_DARK)
    _arc(bx, by, br, br, 20, 160, 6, YARN_DARK)
    _arc(bx + 6, by, 68, 64, 250, 60, 5, YARN_DARK)
    _arc(bx, by, 60, 66, 120, 300, 5, YARN_DARK)
    _arc(bx - 10, by + 8, 44, 48, 30, 210, 5, YARN_DARK)
    # Loose string trailing from the ball across the rug.
    _arc(830, 830, 130, 42, 200, 330, 5, YARN_DARK)
    _arc(700, 838, 60, 26, 180, 360, 5, YARN_DARK)


def _paws():
    # Two little front paws wrapped around the yarn ball (outline drawn
    # as a slightly larger rounded rect underneath, width 4).
    for (x0, y0, x1, y1) in ((522, 668, 612, 736), (560, 756, 650, 824)):
        _round_rect(x0 - 2, y0 - 2, x1 + 2, y1 + 2, 30, CREAM_EDGE)
        _round_rect(x0, y0, x1, y1, 28, CREAM)
    # Toe lines.
    for x in (552, 582, 590, 620):
        _rect(x - 1, 700, x + 2, 724, CREAM_EDGE)
    # Hind paw peeking out at the bottom of the curl.
    _round_rect(700, 800, 790, 856, 26, CREAM_EDGE)
    _round_rect(702, 802, 788, 854, 24, CREAM)
    for x in (724, 748):
        _rect(x - 1, 828, x + 2, 850, CREAM_EDGE)


def draw():
    _background()
    _butterfly()
    _tail()
    _body()
    _yarn()
    _head()
    _paws()
    # Floating hearts above the kitten.
    _heart(300, 300, 52, HEART)
    _heart(240, 390, 32, PINK)
    _heart(790, 330, 28, PINK)


def _chunk(tag, data):
    """One PNG chunk: length + type + data + CRC32 (deterministic)."""
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def _png_bytes():
    """Encode the canvas as a PNG (colour type 2, RGB, 8 bit)."""
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none, on every row
        raw += _buf[y * STRIDE:(y + 1) * STRIDE]
    out = bytearray(b"\x89PNG\r\n\x1a\n")
    out += _chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    out += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    out += _chunk(b"IEND", b"")
    return bytes(out)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    draw()
    with open(path, "wb") as f:
        f.write(_png_bytes())
    print("wrote", path)


if __name__ == "__main__":
    main()
