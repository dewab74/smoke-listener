"""Draws the diagrams in this folder. Run: python3 docs/wiring.py

Pin order is Espressif's ESP32-S3-DevKitC-1 v1.1 guide, headers J1 and J3, and
matches the labels on the board this was built with.
"""

from pathlib import Path

HERE = Path(__file__).parent
LEFT = [
    "3V3",
    "3V3",
    "RST",
    "4",
    "5",
    "6",
    "7",
    "15",
    "16",
    "17",
    "18",
    "8",
    "3",
    "46",
    "9",
    "10",
    "11",
    "12",
    "13",
    "14",
    "5Vin",
    "GND",
]
RIGHT = [
    "GND",
    "TX",
    "RX",
    "1",
    "2",
    "42",
    "41",
    "40",
    "39",
    "38",
    "37",
    "36",
    "35",
    "0",
    "45",
    "48",
    "47",
    "21",
    "20",
    "19",
    "GND",
    "GND",
]
# microphone pin, colour, colour name, header, pin number, terminal (0-5 from the left)
WIRES = [
    ("SD", "#2e9e5b", "green", LEFT, 6, 0),
    ("WS", "#2f6fd0", "blue", LEFT, 5, 1),
    ("SCK", "#e0a100", "yellow", LEFT, 4, 2),
    ("VDD", "#d63a3a", "red", LEFT, 1, 3),
    ("GND", "#222222", "black", RIGHT, 1, 4),
    ("L/R", "#8a5a3c", "brown", RIGHT, 22, 5),
]
MIC = "#2a2140"  # colour of the microphone board
WIDTH, HEIGHT, MID = 900, 1010, 450
TOP, PITCH, HALF = 400, 24, 130  # first pin, pin spacing, half the board's width


def text(x, y, words, size=16, anchor="middle", colour="#1d2329", weight="normal"):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
        f'fill="{colour}" font-weight="{weight}">{words}</text>'
    )


def rect(x, y, w, h, fill, r=4, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" {extra}/>'


def page(width, height, label, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{label}" font-family="Helvetica, Arial, sans-serif">\n'
        + rect(0, 0, width, height, "#ffffff", 12)
        + "\n"
        + "\n".join(body)
        + "\n</svg>\n"
    )


def wiring(back):
    """The board and microphone, parts side up. `back` shows the pin side, mirrored."""

    def flip(x):
        return 2 * MID - x if back else x

    def box(x, y, w, h, fill, r=4, extra=""):
        return rect(flip(x + w) if back else x, y, w, h, fill, r, extra)

    title = "In the case: pins facing you" if back else "On a desk: parts side up"
    note = (
        "Board lying in the back plate, microphone in the shell"
        if back
        else "For testing before it goes in the case"
    )
    out = [text(MID, 40, title, 26, weight="bold"), text(MID, 66, note, 16, colour="#5a6570")]

    # Microphone, with its six pins drawn in a row so the wires don't cross.
    out += [f'<circle cx="{MID}" cy="160" r="72" fill="{MIC}"/>']
    out += [text(MID, 130, "INMP441", 17, colour="#ffffff", weight="bold")]
    if back:
        out += [
            rect(MID - 24, 142, 48, 36, "#d6b45c"),
            text(MID, 204, "metal can", 13, colour="#ffffff"),
        ]
    else:
        out += [
            f'<circle cx="{MID}" cy="160" r="5" fill="#000000" stroke="#d6b45c" stroke-width="2"/>'
        ]
        out += [text(MID, 188, "sound hole", 13, colour="#ffffff")]
    out += [rect(MID - 170, 240, 340, 34, MIC)]

    # Board.
    bottom = TOP + 21 * PITCH + 24
    out += [box(MID - 70, TOP - 62, 140, 60, "#3b4148")]
    usb = [rect(x, bottom - 26, 50, 40, "#c9ccd0") for x in (MID - 62, MID + 12)]
    pcb = [rect(MID - HALF, TOP - 24, 2 * HALF, bottom - TOP + 24, "#23262b", 8)]
    out += usb + pcb if back else pcb + usb  # the ports are on the far side from the back
    if back:
        out += [text(MID, TOP + 230, "underside", 18, colour="#aeb6be")]
    else:
        out += [
            rect(MID - 62, TOP - 10, 124, 130, "#c9ccd0"),
            text(MID, TOP + 60, "ESP32-S3", 18, weight="bold"),
        ]
    out += [
        text(flip(MID + side * 37), bottom + 34, name, 15, colour="#5a6570")
        for side, name in ((-1, "USB"), (1, "COM"))
    ]
    out += [text(MID, TOP - 38, "antenna", 13, colour="#ffffff")]

    used = {(id(header), number) for _, _, _, header, number, _ in WIRES}
    for header, side in ((LEFT, -1), (RIGHT, 1)):
        for i, name in enumerate(header):
            x, y = flip(MID + side * (HALF - 14)), TOP + i * PITCH
            on = (id(header), i + 1) in used
            out += [rect(x - 7, y - 7, 14, 14, "#f2d15c" if on else "#6b727a", 2)]
            inner = side * (-1 if back else 1)
            anchor = "end" if inner > 0 else "start"
            out += [
                text(
                    x - inner * 14,
                    y + 5,
                    name,
                    13,
                    anchor,
                    "#ffffff" if on else "#8d969f",
                    "bold" if on else "normal",
                )
            ]

    for mic, colour, colour_name, header, number, slot in WIRES:
        side = -1 if header is LEFT else 1
        y = TOP + (number - 1) * PITCH
        end = MID - 140 + slot * 56
        # Outer terminals use outer lanes and higher crossings, so nothing crosses.
        depth = 3 - slot if side < 0 else slot - 4
        lane = MID + side * (HALF + 34 + 26 * depth)
        turn = 326 - 16 * depth
        start = MID + side * (HALF - 7)
        points = [(start, y), (lane, y), (lane, turn), (end, turn), (end, 274)]
        line = " ".join(f"{flip(a)},{b}" for a, b in points)
        out += [
            f'<polyline points="{line}" fill="none" stroke="{colour}" stroke-width="6" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
        ]
        out += [text(flip(end), 263, mic, 16, colour="#ffffff", weight="bold")]
        pin = header[number - 1]
        pin = f"GPIO{pin}" if pin.isdigit() else pin
        outward = side * (-1 if back else 1)
        edge = flip(MID + side * (HALF + 130))
        out += [
            text(
                edge,
                y + 5,
                f"{mic} to {pin} ({colour_name})",
                15,
                "start" if outward > 0 else "end",
                colour,
                "bold",
            )
        ]
    out += [
        text(
            MID,
            HEIGHT - 12,
            "Microphone pins sit in a different order on the real part. Go by its labels.",
            15,
            colour="#5a6570",
        )
    ]
    label = f"Wiring diagram {title.lower()}: " + ", ".join(
        f"{w[0]} to {w[3][w[4] - 1]}" for w in WIRES
    )
    return page(WIDTH, HEIGHT, label, out)


def solder():
    """Side view of the microphone board, front of the case at the top."""
    out = [text(380, 36, "Which way round to solder the microphone", 22, weight="bold")]
    out += [rect(90, 84, 235, 26, "#e4e0d6", 2), rect(435, 84, 235, 26, "#e4e0d6", 2)]
    out += [text(110, 74, "front of the case", 15, "start", "#5a6570")]
    out += [
        '<path d="M352 60 q28 14 56 0 M358 44 q22 12 44 0" fill="none" stroke="#2f6fd0" stroke-width="4"/>'
    ]
    out += [text(422, 62, "sound comes in here", 15, "start", "#2f6fd0", "bold")]
    out += [rect(180, 160, 192, 22, MIC, 2), rect(388, 160, 192, 22, MIC, 2)]
    out += ['<path d="M380 112 V158" stroke="#2f6fd0" stroke-width="4" stroke-dasharray="7 6"/>']
    out += [rect(330, 182, 100, 34, "#d6b45c"), text(380, 205, "metal can", 14)]
    for x in (245, 515):
        out += [rect(x - 5, 150, 10, 160, "#b9bcc0", 1)]
        out += [f'<path d="M{x - 18} 160 Q{x} 128 {x + 18} 160 Z" fill="#8f979f"/>']
        out += [rect(x - 20, 182, 40, 28, "#f2c81e", 2), rect(x - 17, 232, 34, 112, "#15161a", 3)]
    out += [text(170, 152, "solder on", 15, "end"), text(170, 170, "the blank side", 15, "end")]
    out += [
        text(595, 152, "keep solder and flux", 15, "start"),
        text(595, 170, "out of the tiny hole", 15, "start"),
    ]
    out += [text(205, 206, "pins on the", 15, "end"), text(205, 224, "can's side", 15, "end")]
    out += [text(380, 300, "Dupont plugs", 15)]
    return page(
        760, 365, "Side view: pins on the same side as the metal can, solder on the blank side", out
    )


for name, svg in {
    "wiring-desk.svg": wiring(back=False),
    "wiring-case.svg": wiring(back=True),
    "solder.svg": solder(),
}.items():
    (HERE / name).write_text(svg)
