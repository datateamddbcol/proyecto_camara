from __future__ import annotations

import math
from collections.abc import Callable

import pygame

from .road_renderer import GeometriaPista, RoadRenderer


class RoadObjects:
    """Sistema de objetos laterales con escala por profundidad."""

    def __init__(
        self,
        *,
        get_ad: Callable[[int], pygame.Surface],
        base_ad_size: tuple[int, int],
        z_loop: float = 6200.0,
    ) -> None:
        self.get_ad = get_ad
        self.base_ad_size = base_ad_size
        self.z_loop = z_loop
        self._tipos = ("flag", "post", "flower", "rock", "billboard", "post", "flower", "rock")

    def draw(
        self,
        surface: pygame.Surface,
        panel_rect: pygame.Rect,
        geom: GeometriaPista,
        scroll_px: float,
        road_renderer: RoadRenderer,
    ) -> None:
        desplazamiento = float(scroll_px % self.z_loop)
        clip_prev = surface.get_clip()
        surface.set_clip(panel_rect)
        try:
            slots: list[tuple[int, float, int]] = []
            for idx, z in enumerate(range(0, int(self.z_loop), 120)):
                z_looped = road_renderer.loop_z(float(z), desplazamiento, self.z_loop)
                y = road_renderer.project_y(geom, z_looped)
                if y <= geom.horizonte_y + 22 or y >= geom.fondo_y - 5:
                    continue
                slots.append((y, z_looped, idx))

            for y, z_looped, idx in sorted(slots, key=lambda item: item[0]):
                depth = (y - geom.horizonte_y) / max(1, geom.fondo_y - geom.horizonte_y)
                scale = max(0.20, min(1.12, 0.16 + depth * 1.05))
                x_left, x_right = road_renderer.interpolate_edges(geom, y)
                tipo_izq = self._tipos[idx % len(self._tipos)]
                tipo_der = self._tipos[(idx + 3) % len(self._tipos)]
                self._draw_one(
                    surface=surface,
                    panel_rect=panel_rect,
                    side="left",
                    x_edge=x_left,
                    y_base=y,
                    scale=scale,
                    obj_type=tipo_izq,
                    ad_index=idx * 2,
                    phase=(z_looped * 0.017) + (scroll_px * 0.01),
                )
                self._draw_one(
                    surface=surface,
                    panel_rect=panel_rect,
                    side="right",
                    x_edge=x_right,
                    y_base=y,
                    scale=scale,
                    obj_type=tipo_der,
                    ad_index=idx * 2 + 1,
                    phase=(z_looped * 0.019) + (scroll_px * 0.012),
                )
        finally:
            surface.set_clip(clip_prev)

    def _draw_one(
        self,
        *,
        surface: pygame.Surface,
        panel_rect: pygame.Rect,
        side: str,
        x_edge: int,
        y_base: int,
        scale: float,
        obj_type: str,
        ad_index: int,
        phase: float,
    ) -> None:
        gap = max(6, int(10 * scale))
        direction = -1 if side == "left" else 1
        x_anchor = x_edge + direction * gap

        if obj_type == "billboard":
            self._draw_billboard(surface, panel_rect, side, x_anchor, y_base, scale, ad_index)
        elif obj_type == "flag":
            self._draw_flag(surface, panel_rect, side, x_anchor, y_base, scale, phase)
        elif obj_type == "post":
            self._draw_post(surface, panel_rect, side, x_anchor, y_base, scale)
        elif obj_type == "rock":
            self._draw_rock(surface, panel_rect, side, x_anchor, y_base, scale)
        else:
            self._draw_flower(surface, panel_rect, side, x_anchor, y_base, scale, phase)

    def _draw_billboard(
        self,
        surface: pygame.Surface,
        panel_rect: pygame.Rect,
        side: str,
        x_anchor: int,
        y_base: int,
        scale: float,
        ad_index: int,
    ) -> None:
        base_w, base_h = self.base_ad_size
        w = max(20, int(base_w * scale))
        h = max(14, int(base_h * scale))
        if side == "left":
            max_w = max(0, x_anchor - panel_rect.left - 6)
            w = min(w, max_w)
            rect = pygame.Rect(x_anchor - w, y_base - h, w, h)
        else:
            max_w = max(0, panel_rect.right - x_anchor - 6)
            w = min(w, max_w)
            rect = pygame.Rect(x_anchor, y_base - h, w, h)
        if w < 18:
            return

        ad = pygame.transform.smoothscale(self.get_ad(ad_index), (w, h))
        poste_w = max(2, int(3 * scale))
        poste_h = max(8, int(14 * scale))
        pygame.draw.rect(surface, (82, 82, 90), (rect.left + 3, rect.bottom, poste_w, poste_h))
        pygame.draw.rect(surface, (82, 82, 90), (rect.right - poste_w - 3, rect.bottom, poste_w, poste_h))
        pygame.draw.rect(surface, (170, 170, 178), (rect.left - 2, rect.bottom + poste_h - 2, rect.width + 4, 2))
        surface.blit(ad, rect)
        pygame.draw.rect(surface, (35, 35, 35), rect, max(1, int(2 * scale)))

    def _draw_flag(
        self,
        surface: pygame.Surface,
        panel_rect: pygame.Rect,
        side: str,
        x_anchor: int,
        y_base: int,
        scale: float,
        phase: float,
    ) -> None:
        pole_h = max(14, int(58 * scale))
        pole_w = max(2, int(3 * scale))
        wave = int(math.sin(phase) * max(2, int(7 * scale)))
        if side == "left":
            x_pole = x_anchor - pole_w
            x_flag = x_pole - max(8, int(18 * scale))
            tri = [(x_pole, y_base - pole_h + 6), (x_flag, y_base - pole_h + 14 + wave), (x_pole, y_base - pole_h + 20)]
        else:
            x_pole = x_anchor
            x_flag = x_pole + max(8, int(18 * scale))
            tri = [(x_pole, y_base - pole_h + 6), (x_flag, y_base - pole_h + 14 + wave), (x_pole, y_base - pole_h + 20)]
        pole_rect = pygame.Rect(x_pole, y_base - pole_h, pole_w, pole_h)
        if not panel_rect.colliderect(pole_rect):
            return
        pygame.draw.rect(surface, (188, 188, 196), pole_rect)
        pygame.draw.polygon(surface, (236, 82, 82), tri)

    def _draw_post(
        self,
        surface: pygame.Surface,
        panel_rect: pygame.Rect,
        side: str,
        x_anchor: int,
        y_base: int,
        scale: float,
    ) -> None:
        h = max(12, int(34 * scale))
        w = max(2, int(4 * scale))
        x = x_anchor - w if side == "left" else x_anchor
        rect = pygame.Rect(x, y_base - h, w, h)
        if not panel_rect.colliderect(rect):
            return
        pygame.draw.rect(surface, (208, 208, 214), rect)
        reflector_w = max(2, int(6 * scale))
        reflector_h = max(2, int(4 * scale))
        if side == "left":
            ref = pygame.Rect(rect.left - reflector_w, rect.top + reflector_h, reflector_w, reflector_h)
        else:
            ref = pygame.Rect(rect.right, rect.top + reflector_h, reflector_w, reflector_h)
        pygame.draw.rect(surface, (240, 86, 86), ref)

    def _draw_rock(
        self,
        surface: pygame.Surface,
        panel_rect: pygame.Rect,
        side: str,
        x_anchor: int,
        y_base: int,
        scale: float,
    ) -> None:
        w = max(8, int(24 * scale))
        h = max(5, int(14 * scale))
        if side == "left":
            x0 = x_anchor - w
        else:
            x0 = x_anchor
        poly = [
            (x0, y_base),
            (x0 + int(w * 0.18), y_base - int(h * 0.72)),
            (x0 + int(w * 0.52), y_base - h),
            (x0 + int(w * 0.88), y_base - int(h * 0.62)),
            (x0 + w, y_base),
        ]
        if not panel_rect.collidepoint(poly[0]) and not panel_rect.collidepoint(poly[4]):
            return
        pygame.draw.polygon(surface, (112, 112, 120), poly)
        pygame.draw.polygon(surface, (154, 154, 162), [poly[1], poly[2], poly[3], (x0 + int(w * 0.42), y_base - int(h * 0.54))])

    def _draw_flower(
        self,
        surface: pygame.Surface,
        panel_rect: pygame.Rect,
        side: str,
        x_anchor: int,
        y_base: int,
        scale: float,
        phase: float,
    ) -> None:
        h = max(8, int(24 * scale))
        x_stem = x_anchor - 1 if side == "left" else x_anchor + 1
        y_top = y_base - h
        if x_stem < panel_rect.left or x_stem > panel_rect.right:
            return
        sway = int(math.sin(phase) * max(1, int(2 * scale)))
        pygame.draw.line(surface, (44, 132, 64), (x_stem, y_base), (x_stem + sway, y_top), max(1, int(2 * scale)))
        petal_r = max(2, int(5 * scale))
        center = (x_stem + sway, y_top)
        pygame.draw.circle(surface, (244, 232, 82), center, max(1, petal_r - 1))
        pygame.draw.circle(surface, (238, 106, 140), (center[0] - petal_r, center[1]), petal_r)
        pygame.draw.circle(surface, (238, 106, 140), (center[0] + petal_r, center[1]), petal_r)
        pygame.draw.circle(surface, (238, 106, 140), (center[0], center[1] - petal_r), petal_r)
        pygame.draw.circle(surface, (238, 106, 140), (center[0], center[1] + petal_r), petal_r)
