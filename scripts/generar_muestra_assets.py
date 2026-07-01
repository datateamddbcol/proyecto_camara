from __future__ import annotations

import math
from pathlib import Path

import pygame


ANCHO = 1600
ALTO = 980
BG = (245, 246, 249)
TXT = (34, 38, 48)


def texto(superficie: pygame.Surface, font: pygame.font.Font, txt: str, x: int, y: int) -> None:
    superficie.blit(font.render(txt, True, TXT), (x, y))


def dibujar_bandera(surface: pygame.Surface, x: int, y_base: int, escala: float, derecha: bool) -> None:
    pole_h = int(95 * escala)
    pole_w = max(3, int(6 * escala))
    pygame.draw.rect(surface, (160, 164, 172), (x, y_base - pole_h, pole_w, pole_h))
    width = int(56 * escala)
    top = y_base - pole_h + int(12 * escala)
    wave = int(8 * escala)
    if derecha:
        poly = [(x + pole_w, top), (x + pole_w + width, top + wave), (x + pole_w, top + int(24 * escala))]
    else:
        poly = [(x, top), (x - width, top + wave), (x, top + int(24 * escala))]
    pygame.draw.polygon(surface, (236, 78, 78), poly)
    pygame.draw.polygon(surface, (250, 236, 236), [poly[0], ((poly[0][0] + poly[1][0]) // 2, poly[0][1] + 4), poly[2]])


def dibujar_valla(surface: pygame.Surface, x: int, y: int, w: int, h: int, titulo: str, color: tuple[int, int, int]) -> None:
    rect = pygame.Rect(x, y, w, h)
    pygame.draw.rect(surface, color, rect, border_radius=6)
    pygame.draw.rect(surface, (30, 30, 34), rect, 3, border_radius=6)
    pygame.draw.rect(surface, (88, 88, 94), (x + 8, y + h, 6, 24))
    pygame.draw.rect(surface, (88, 88, 94), (x + w - 14, y + h, 6, 24))
    f = pygame.font.SysFont("arial", 24, bold=True)
    t = f.render(titulo, True, (248, 248, 248))
    surface.blit(t, t.get_rect(center=rect.center))


def dibujar_poste(surface: pygame.Surface, x: int, y: int, h: int) -> None:
    pygame.draw.rect(surface, (208, 208, 214), (x, y - h, 6, h))
    pygame.draw.rect(surface, (240, 86, 86), (x + 6, y - h + 12, 10, 6))


def dibujar_roca(surface: pygame.Surface, x: int, y: int, w: int, h: int) -> None:
    poly = [(x, y), (x + int(w * 0.18), y - int(h * 0.68)), (x + int(w * 0.52), y - h), (x + int(w * 0.9), y - int(h * 0.62)), (x + w, y)]
    pygame.draw.polygon(surface, (112, 112, 120), poly)
    pygame.draw.polygon(surface, (154, 154, 162), [poly[1], poly[2], poly[3], (x + int(w * 0.44), y - int(h * 0.55))])


def dibujar_flor(surface: pygame.Surface, x: int, y: int, s: float) -> None:
    h = int(34 * s)
    pygame.draw.line(surface, (44, 132, 64), (x, y), (x, y - h), max(2, int(3 * s)))
    r = max(3, int(6 * s))
    c = (x, y - h)
    pygame.draw.circle(surface, (244, 232, 82), c, max(2, r - 1))
    pygame.draw.circle(surface, (238, 106, 140), (c[0] - r, c[1]), r)
    pygame.draw.circle(surface, (238, 106, 140), (c[0] + r, c[1]), r)
    pygame.draw.circle(surface, (238, 106, 140), (c[0], c[1] - r), r)
    pygame.draw.circle(surface, (238, 106, 140), (c[0], c[1] + r), r)


def dibujar_runner_frame(surface: pygame.Surface, rect: pygame.Rect, i: int) -> None:
    t = (i / 8.0) * math.tau
    swing = math.sin(t) * 0.9
    cx = rect.centerx
    base_y = rect.bottom - 10
    color = (36, 118, 230)
    skin = (240, 204, 172)
    pygame.draw.ellipse(surface, (35, 35, 40), (cx - 18, base_y - 2, 36, 10))
    torso = pygame.Rect(cx - 10, base_y - 48, 20, 24)
    pygame.draw.rect(surface, color, torso, border_radius=6)
    pygame.draw.rect(surface, (28, 32, 44), (cx - 9, base_y - 24, 18, 8), border_radius=3)
    pygame.draw.circle(surface, skin, (cx, base_y - 58), 8)
    pygame.draw.circle(surface, (38, 38, 44), (cx, base_y - 63), 5)

    hip = (cx, base_y - 16)
    shl = (cx - 8, base_y - 42)
    shr = (cx + 8, base_y - 42)

    def pt(o: tuple[int, int], ang: float, ln: float) -> tuple[int, int]:
        return int(o[0] + math.cos(ang) * ln), int(o[1] + math.sin(ang) * ln)

    al = -1.8 + swing * 0.7
    ar = -1.8 - swing * 0.7
    el = pt(shl, al, 12)
    er = pt(shr, ar, 12)
    hl = pt(el, al + 0.4, 10)
    hr = pt(er, ar - 0.4, 10)
    pygame.draw.line(surface, skin, shl, el, 3)
    pygame.draw.line(surface, skin, el, hl, 3)
    pygame.draw.line(surface, skin, shr, er, 3)
    pygame.draw.line(surface, skin, er, hr, 3)

    ll = 1.45 + swing * 0.85
    lr = 1.45 - swing * 0.85
    kl = pt(hip, ll, 12)
    kr = pt(hip, lr, 12)
    fl = pt(kl, 1.2 + swing * 0.25, 11)
    fr = pt(kr, 1.2 - swing * 0.25, 11)
    pygame.draw.line(surface, color, hip, kl, 4)
    pygame.draw.line(surface, color, kl, fl, 4)
    pygame.draw.line(surface, color, hip, kr, 4)
    pygame.draw.line(surface, color, kr, fr, 4)

    pygame.draw.line(surface, (235, 235, 235), (fl[0] - 3, fl[1]), (fl[0] + 5, fl[1]), 2)
    pygame.draw.line(surface, (235, 235, 235), (fr[0] - 3, fr[1]), (fr[0] + 5, fr[1]), 2)


def main() -> None:
    pygame.init()
    pygame.font.init()
    canvas = pygame.Surface((ANCHO, ALTO))
    canvas.fill(BG)

    titulo = pygame.font.SysFont("arial", 44, bold=True)
    subt = pygame.font.SysFont("arial", 28, bold=True)
    mini = pygame.font.SysFont("arial", 20)

    texto(canvas, titulo, "Preview de assets estilo arcade", 42, 28)

    # Fila 1
    texto(canvas, subt, "Banderas", 40, 110)
    dibujar_bandera(canvas, 70, 260, 1.0, derecha=True)
    dibujar_bandera(canvas, 130, 260, 0.9, derecha=False)
    dibujar_bandera(canvas, 190, 260, 1.1, derecha=True)

    texto(canvas, subt, "Vallas publicitarias", 320, 110)
    dibujar_valla(canvas, 330, 155, 150, 78, "DANCE", (70, 132, 236))
    dibujar_valla(canvas, 500, 155, 150, 78, "POWER", (232, 82, 82))
    dibujar_valla(canvas, 670, 155, 150, 78, "MOVE", (98, 170, 90))

    texto(canvas, subt, "Postes", 900, 110)
    dibujar_poste(canvas, 930, 260, 80)
    dibujar_poste(canvas, 980, 260, 66)
    dibujar_poste(canvas, 1030, 260, 92)

    # Fila 2
    texto(canvas, subt, "Rocas", 40, 340)
    dibujar_roca(canvas, 60, 470, 60, 36)
    dibujar_roca(canvas, 132, 468, 74, 42)
    dibujar_roca(canvas, 222, 472, 48, 28)
    dibujar_roca(canvas, 280, 470, 66, 38)

    texto(canvas, subt, "Flores", 420, 340)
    for i in range(6):
        dibujar_flor(canvas, 440 + i * 42, 475 + (i % 2) * 6, 0.9 + (i % 3) * 0.1)

    texto(canvas, subt, "Runner (8 frames)", 40, 560)
    strip_x = 44
    strip_y = 615
    frame_w = 90
    frame_h = 140
    for i in range(8):
        fr = pygame.Rect(strip_x + i * (frame_w + 12), strip_y, frame_w, frame_h)
        pygame.draw.rect(canvas, (232, 235, 240), fr, border_radius=8)
        pygame.draw.rect(canvas, (194, 200, 210), fr, 2, border_radius=8)
        dibujar_runner_frame(canvas, fr, i)
        texto(canvas, mini, str(i + 1), fr.x + 4, fr.y + 4)

    texto(canvas, mini, "Preview de assets - estilo arcade", 40, 935)

    out = Path(__file__).resolve().parents[1] / "assets" / "preview"
    out.mkdir(parents=True, exist_ok=True)
    archivo = out / "muestra_assets_arcade.png"
    pygame.image.save(canvas, str(archivo))
    print(str(archivo))
    pygame.quit()


if __name__ == "__main__":
    main()
