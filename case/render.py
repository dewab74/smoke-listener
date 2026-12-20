# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["pyvista"]
# ///
"""Draws the pictures in renders/. build.sh runs this."""

import sys
from pathlib import Path

import pyvista as pv

STL, OUT = Path(sys.argv[1]), Path(sys.argv[2])
LOOK = {  # colour, metalness
    "shell": ("#f1efea", 0),
    "plate": ("#5f7488", 0),
    "board-pcb": ("#23262b", 0),
    "board-metal": ("#c9ccd0", 1),
    "board-black": ("#15161a", 0),
    "mic-pcb": ("#1f6b46", 0),
    "mic-metal": ("#d6b45c", 1),
    "mic-black": ("#15161a", 0),
    "screws": ("#b9bcc0", 1),
}
PARTS = {name: pv.read(STL / f"{name}.stl") for name in LOOK}


def picture(
    name, eye, look_at, up=(0, 0, 1), zoom=1.0, size=(1400, 1050), lift=None, cut=False, hide=()
):
    p = pv.Plotter(off_screen=True, window_size=size, lighting="none")
    p.set_background("#ffffff", top="#dfe5ea")
    p.enable_anti_aliasing("ssaa")
    for part, (colour, metal) in LOOK.items():
        if part in hide:
            continue
        mesh = PARTS[part].translate((0, 0, (lift or {}).get(part, 0)))
        if cut:
            mesh = mesh.clip_closed_surface(normal=(-1, 0, 0), origin=(0.6, 0, 0))
        mesh = mesh.compute_normals(split_vertices=True, feature_angle=30)
        p.add_mesh(
            mesh,
            color=colour,
            smooth_shading=True,
            ambient=0.25,
            diffuse=0.75,
            specular=0.15 + 0.4 * metal,
        )
    p.camera_position = [eye, look_at, up]
    p.reset_camera()
    p.camera.zoom(zoom)
    p.add_light(pv.Light(light_type="headlight", intensity=0.55))
    p.add_light(pv.Light(position=(0.5, 1, 1.5), light_type="camera light", intensity=0.6))
    p.enable_ssao(radius=8, bias=0.4, kernel_size=128)
    p.screenshot(OUT / f"{name}.png")
    p.close()


MIDDLE = (0, 42, 17)
BOARD = ("board-pcb", "board-metal", "board-black")
MIC = ("mic-pcb", "mic-metal", "mic-black")
APART = {"shell": 75, **dict.fromkeys(MIC, 48), **dict.fromkeys(BOARD, 18), "screws": -18}
picture("front", (75, -60, 150), MIDDLE, up=(0, 1, 0), zoom=1.25, size=(1000, 1300))
picture("back", (-70, -50, -130), MIDDLE, up=(0, 1, 0), zoom=1.25, size=(1000, 1300))
picture("cutaway", (150, 42, 30), MIDDLE, zoom=1.35, size=(1500, 800), cut=True)
picture("exploded", (190, -110, 95), MIDDLE, zoom=1.35, size=(1100, 1400), lift=APART)
picture(
    "plate",
    (45, -20, 150),
    MIDDLE,
    up=(0, 1, 0),
    zoom=1.3,
    size=(1000, 1300),
    hide=("shell", "screws", *MIC),
)
