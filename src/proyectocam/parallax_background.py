from __future__ import annotations

import pygame


class ParallaxBackground:
    """Fondo por capas con parallax para pistas arcade."""

    def __init__(self) -> None:
        self.vel_montanas = 0.05
        self.vel_bosque = 0.12
        self.vel_arboles = 0.24

    def draw(self, surface: pygame.Surface, panel_rect: pygame.Rect, scroll_px: float) -> None:
        clip_prev = surface.get_clip()
        surface.set_clip(panel_rect)
        try:
            self._draw_sky(surface, panel_rect)
            self._draw_mountains(surface, panel_rect, scroll_px)
            self._draw_forest(surface, panel_rect, scroll_px)
            self._draw_near_trees(surface, panel_rect, scroll_px)
        finally:
            surface.set_clip(clip_prev)

    def _draw_sky(self, surface: pygame.Surface, panel_rect: pygame.Rect) -> None:
        for i in range(panel_rect.height):
            t = i / max(1, panel_rect.height)
            r = int(88 - 52 * t)
            g = int(170 - 88 * t)
            b = int(244 - 130 * t)
            pygame.draw.line(
                surface,
                (max(0, r), max(0, g), max(0, b)),
                (panel_rect.left, panel_rect.top + i),
                (panel_rect.right, panel_rect.top + i),
            )

    def _draw_mountains(self, surface: pygame.Surface, panel_rect: pygame.Rect, scroll_px: float) -> None:
        base_y = panel_rect.top + int(panel_rect.height * 0.40)
        spacing = 250
        amplitud = spacing * 2
        offset = -int(scroll_px * self.vel_montanas) % amplitud
        start_x = panel_rect.left - amplitud + offset
        idx = 0

        for x in range(start_x, panel_rect.right + amplitud, spacing):
            alto = 75 + (idx % 3) * 16
            ancho = 170 + (idx % 2) * 26
            pico_x = x + ancho // 2
            poly = [(x, base_y), (pico_x, base_y - alto), (x + ancho, base_y)]
            pygame.draw.polygon(surface, (96, 122, 154), poly)

            nieve = [
                (pico_x, base_y - alto),
                (pico_x - 20, base_y - alto + 30),
                (pico_x + 20, base_y - alto + 30),
            ]
            pygame.draw.polygon(surface, (224, 230, 239), nieve)
            idx += 1

    def _draw_forest(self, surface: pygame.Surface, panel_rect: pygame.Rect, scroll_px: float) -> None:
        base_y = panel_rect.top + int(panel_rect.height * 0.54)
        spacing = 72
        period = spacing * 5
        offset = -int(scroll_px * self.vel_bosque) % period
        start_x = panel_rect.left - period + offset
        idx = 0

        for x in range(start_x, panel_rect.right + period, spacing):
            h = 44 + (idx % 4) * 8
            w = 30 + (idx % 3) * 6
            pygame.draw.polygon(
                surface,
                (20, 86, 40),
                [(x, base_y), (x + w // 2, base_y - h), (x + w, base_y)],
            )
            pygame.draw.polygon(
                surface,
                (24, 96, 48),
                [(x + 4, base_y - 8), (x + w // 2, base_y - h - 10), (x + w - 4, base_y - 8)],
            )
            idx += 1

    def _draw_near_trees(self, surface: pygame.Surface, panel_rect: pygame.Rect, scroll_px: float) -> None:
        base_y = panel_rect.top + int(panel_rect.height * 0.66)
        spacing = 110
        period = spacing * 4
        offset = -int(scroll_px * self.vel_arboles) % period
        start_x = panel_rect.left - period + offset
        idx = 0

        for x in range(start_x, panel_rect.right + period, spacing):
            h = 84 + (idx % 3) * 10
            copa_w = 54 + (idx % 2) * 8
            tronco_h = 24
            tronco_w = 8

            pygame.draw.rect(
                surface,
                (74, 43, 24),
                pygame.Rect(x + copa_w // 2 - tronco_w // 2, base_y - tronco_h, tronco_w, tronco_h),
            )
            pygame.draw.polygon(
                surface,
                (24, 102, 46),
                [(x, base_y - tronco_h), (x + copa_w // 2, base_y - h), (x + copa_w, base_y - tronco_h)],
            )
            pygame.draw.polygon(
                surface,
                (28, 114, 54),
                [
                    (x + 6, base_y - tronco_h - 10),
                    (x + copa_w // 2, base_y - h - 14),
                    (x + copa_w - 6, base_y - tronco_h - 10),
                ],
            )
            idx += 1
