# test_render.py — Minimaler Ursina-Render-Test (ohne Projekt-Code)

from ursina import Ursina, Entity, color, EditorCamera, Text


app = Ursina(
    title="Ursina Render Test",
    borderless=False,
    vsync=True,
)

window_bg = Entity(
    model="quad",
    scale=(2.2, 1.4),
    color=color.rgb(25, 28, 34),
    z=20,
)

# Klare Primärfarben zum Prüfen auf Kanalvertauschung (RGB vs. BGR) und Shader-Zustand
Entity(model="cube", position=(-2.4, 0, 0), color=color.red)
Entity(model="cube", position=(0.0, 0, 0), color=color.green)
Entity(model="cube", position=(2.4, 0, 0), color=color.blue)
Entity(model="sphere", position=(0.0, 1.8, 0), scale=0.8, color=color.white)

Text(
    text="Rot | Gruen | Blau (ohne Render-Mode-Wechsel pruefen)",
    origin=(0, 0),
    position=(0, 0.42),
    scale=1.0,
    color=color.white,
)

EditorCamera()
app.run()