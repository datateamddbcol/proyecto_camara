from __future__ import annotations

from dataclasses import dataclass

import pygame


@dataclass
class GeometriaPista:
    horizonte_y: int
    fondo_y: int
    x_izq_sup: int
    x_der_sup: int
    x_izq_inf: int
    x_der_inf: int


class RoadRenderer:
    """Renderer de carretera estilo arcade con perspectiva por segmentos."""

    def __init__(
        self,
        *,
        pixels_por_metro: float,
        z_loop: float = 3600.0,
        longitud_segmento_z: float = 90.0,
        ratio_horizonte: float = 0.14,
        ratio_ancho_superior: float = 0.11,
        ratio_ancho_inferior: float = 0.78,
    ) -> None:
        self.pixels_por_metro = pixels_por_metro
        self.z_loop = z_loop
        self.longitud_segmento_z = longitud_segmento_z
        self.ratio_horizonte = ratio_horizonte
        self.ratio_ancho_superior = ratio_ancho_superior
        self.ratio_ancho_inferior = ratio_ancho_inferior

        self.color_asfalto_claro = (82, 86, 97)
        self.color_asfalto_oscuro = (66, 70, 80)
        self.color_linea_central = (244, 244, 244)
        self.color_borde = (235, 235, 235)
        self.color_hombro_rojo = (230, 70, 72)
        self.color_hombro_blanco = (242, 242, 242)
        self.factor_proyeccion = 420.0
        self.factor_meta_z = 1.6

    def crear_geometria(self, panel_rect: pygame.Rect) -> GeometriaPista:
        cx = panel_rect.centerx
        horizonte_y = panel_rect.top + int(panel_rect.height * self.ratio_horizonte)
        fondo_y = panel_rect.bottom - 6
        ancho_sup = int(panel_rect.width * self.ratio_ancho_superior)
        ancho_inf = int(panel_rect.width * self.ratio_ancho_inferior)
        return GeometriaPista(
            horizonte_y=horizonte_y,
            fondo_y=fondo_y,
            x_izq_sup=cx - ancho_sup // 2,
            x_der_sup=cx + ancho_sup // 2,
            x_izq_inf=cx - ancho_inf // 2,
            x_der_inf=cx + ancho_inf // 2,
        )

    def interpolate_edges(self, geom: GeometriaPista, y: int) -> tuple[int, int]:
        if geom.fondo_y == geom.horizonte_y:
            return geom.x_izq_inf, geom.x_der_inf
        t = (y - geom.horizonte_y) / (geom.fondo_y - geom.horizonte_y)
        t = max(0.0, min(1.0, t))
        x_izq = int(geom.x_izq_sup + (geom.x_izq_inf - geom.x_izq_sup) * t)
        x_der = int(geom.x_der_sup + (geom.x_der_inf - geom.x_der_sup) * t)
        return x_izq, x_der

    def project_y(self, geom: GeometriaPista, z: float) -> int:
        factor = 1.0 / (1.0 + z / self.factor_proyeccion)
        y = geom.horizonte_y + (geom.fondo_y - geom.horizonte_y) * factor
        return int(y)

    def loop_z(self, z_base: float, desplazamiento: float, z_loop: float | None = None) -> float:
        loop = z_loop if z_loop is not None else self.z_loop
        return (z_base - desplazamiento) % loop

    def draw(
        self,
        surface: pygame.Surface,
        panel_rect: pygame.Rect,
        scroll_px: float,
        distancia_restante_m: float,
    ) -> GeometriaPista:
        geom = self.crear_geometria(panel_rect)

        prev_clip = surface.get_clip()
        surface.set_clip(panel_rect)
        try:
            self._draw_segmented_road(surface, geom, scroll_px)
            self._draw_finish_line(surface, geom, distancia_restante_m)
        finally:
            surface.set_clip(prev_clip)
        return geom

    def _draw_segmented_road(self, surface: pygame.Surface, geom: GeometriaPista, scroll_px: float) -> None:
        desplazamiento = float(scroll_px % self.z_loop)
        fase = int(desplazamiento / self.longitud_segmento_z)
        cantidad_segmentos = max(24, int(self.z_loop / self.longitud_segmento_z))
        segmentos: list[
            tuple[int, int, list[tuple[int, int]], list[tuple[int, int]], list[tuple[int, int]], int, int]
        ] = []

        for indice in range(cantidad_segmentos):
            z0 = self.loop_z(indice * self.longitud_segmento_z, desplazamiento)
            z1 = z0 + self.longitud_segmento_z
            y0 = self.project_y(geom, z0)
            y1 = self.project_y(geom, z1)
            y_top = min(y0, y1)
            y_bottom = max(y0, y1)
            if y_bottom <= geom.horizonte_y + 2 or y_top >= geom.fondo_y:
                continue

            x_izq_top, x_der_top = self.interpolate_edges(geom, y_top)
            x_izq_bot, x_der_bot = self.interpolate_edges(geom, y_bottom)
            ancho_top = max(1, x_der_top - x_izq_top)
            ancho_bot = max(1, x_der_bot - x_izq_bot)

            hombro_top = max(2, int(ancho_top * 0.06))
            hombro_bot = max(3, int(ancho_bot * 0.06))
            poly_road = [(x_izq_top, y_top), (x_der_top, y_top), (x_der_bot, y_bottom), (x_izq_bot, y_bottom)]
            poly_left = [
                (x_izq_top - hombro_top, y_top),
                (x_izq_top, y_top),
                (x_izq_bot, y_bottom),
                (x_izq_bot - hombro_bot, y_bottom),
            ]
            poly_right = [
                (x_der_top, y_top),
                (x_der_top + hombro_top, y_top),
                (x_der_bot + hombro_bot, y_bottom),
                (x_der_bot, y_bottom),
            ]
            segmentos.append((y_bottom, indice, poly_road, poly_left, poly_right, ancho_top, ancho_bot))

        for _, indice, poly_road, poly_left, poly_right, ancho_top, ancho_bot in sorted(segmentos, key=lambda s: s[0]):
            if (indice + fase) % 2 == 0:
                color_road = self.color_asfalto_claro
                color_hombro = self.color_hombro_rojo
            else:
                color_road = self.color_asfalto_oscuro
                color_hombro = self.color_hombro_blanco

            pygame.draw.polygon(surface, color_hombro, poly_left)
            pygame.draw.polygon(surface, color_hombro, poly_right)
            pygame.draw.polygon(surface, color_road, poly_road)

            # Línea central punteada: más fina y corta al alejarse.
            if (indice + fase) % 3 == 0:
                x_izq_top, y_top = poly_road[0]
                x_der_top, _ = poly_road[1]
                x_der_bot, y_bottom = poly_road[2]
                x_izq_bot, _ = poly_road[3]
                centro_top = (x_izq_top + x_der_top) // 2
                centro_bot = (x_izq_bot + x_der_bot) // 2
                ancho_linea_top = max(2, int(ancho_top * 0.03))
                ancho_linea_bot = max(3, int(ancho_bot * 0.045))
                poly_linea = [
                    (centro_top - ancho_linea_top // 2, y_top),
                    (centro_top + ancho_linea_top // 2, y_top),
                    (centro_bot + ancho_linea_bot // 2, y_bottom),
                    (centro_bot - ancho_linea_bot // 2, y_bottom),
                ]
                pygame.draw.polygon(surface, self.color_linea_central, poly_linea)

        pygame.draw.line(surface, self.color_borde, (geom.x_izq_sup, geom.horizonte_y), (geom.x_izq_inf, geom.fondo_y), 3)
        pygame.draw.line(surface, self.color_borde, (geom.x_der_sup, geom.horizonte_y), (geom.x_der_inf, geom.fondo_y), 3)

    def _draw_finish_line(self, surface: pygame.Surface, geom: GeometriaPista, distancia_restante_m: float) -> None:
        restante = max(0.0, distancia_restante_m)
        z_meta = restante * self.pixels_por_metro * self.factor_meta_z
        y_meta = self.project_y(geom, z_meta)
        y_meta = max(geom.horizonte_y + 10, min(geom.fondo_y - 24, y_meta))
        alto = max(9, int((y_meta - geom.horizonte_y) * 0.11))

        x_izq, x_der = self.interpolate_edges(geom, y_meta + alto)
        ancho = max(20, x_der - x_izq)
        celdas = 16
        celda = max(1, ancho // celdas)
        for i in range(celdas):
            color = (240, 240, 240) if i % 2 == 0 else (42, 42, 42)
            pygame.draw.rect(surface, color, pygame.Rect(x_izq + i * celda, y_meta, celda + 1, alto + 2))

        alto_arco = max(14, int(alto * 2.2))
        x_izq_poste = x_izq + max(4, celda // 2)
        x_der_poste = x_der - max(4, celda // 2)
        y_tope = y_meta - alto_arco
        pygame.draw.line(surface, (228, 228, 233), (x_izq_poste, y_meta), (x_izq_poste, y_tope), 4)
        pygame.draw.line(surface, (228, 228, 233), (x_der_poste, y_meta), (x_der_poste, y_tope), 4)
        pygame.draw.line(surface, (236, 78, 78), (x_izq_poste, y_tope), (x_der_poste, y_tope), 5)
