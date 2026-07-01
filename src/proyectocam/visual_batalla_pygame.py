from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import pygame

from .parallax_background import ParallaxBackground
from .player_sprite import PlayerSprite
from .road_renderer import GeometriaPista, RoadRenderer
from .road_objects import RoadObjects
from .sistema_entrada import SistemaEntradaConfigurable

FPS = 60
ANCHO_VENTANA = 1400
ALTO_VENTANA = 800
DIVISION_X = ANCHO_VENTANA // 2

COLOR_FONDO = (12, 16, 28)
COLOR_CESPED = (42, 118, 56)
COLOR_JUGADOR_1 = (30, 124, 240)
COLOR_JUGADOR_2 = (218, 50, 50)
COLOR_TEXTO = (245, 245, 245)
COLOR_PANEL = (8, 16, 40)
COLOR_PANEL_BORDE = (115, 145, 210)

ESTADO_ESPERA = "ESPERANDO_JUGADORES"
ESTADO_CUENTA_REGRESIVA = "CUENTA_REGRESIVA"
ESTADO_CARRERA = "CARRERA"
ESTADO_GANADOR = "GANADOR"

DISTANCIA_META_M = 100.0
VELOCIDAD_MAX_M_S = 13.0
ACELERACION_M_S2 = 22.0
DESACELERACION_M_S2 = 9.0
PIXELS_POR_METRO = 45.0

DURACION_CUENTA_REGRESIVA_SEG = 4.0  # 3,2,1,YA
DURACION_PANTALLA_GANADOR_SEG = 4.0

RUTA_ASSETS_ADS = Path(__file__).resolve().parents[2] / "assets" / "ads"
RUTA_ASSETS_RUNNERS = Path(__file__).resolve().parents[2] / "assets" / "runners"
EXTENSIONES_ADS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}

# Interfaz de depuracion (oculta por defecto, sin eliminar codigo).
DEBUG_HUD_DEFAULT = False


@dataclass
class EstadoCorredor:
    nombre: str
    color: tuple[int, int, int]
    distancia_m: float = 0.0
    velocidad_m_s: float = 0.0
    scroll_px: float = 0.0


class CatalogoAds:
    """Carga anuncios desde assets/ads con fallback."""

    def __init__(self, carpeta_ads: Path, tamano_ads: tuple[int, int]) -> None:
        self.carpeta_ads = carpeta_ads
        self.tamano_ads = tamano_ads
        self.imagenes = self._cargar_ads()

    def obtener(self, indice: int) -> pygame.Surface:
        if not self.imagenes:
            return self._crear_ad_fallback("TU MARCA")
        return self.imagenes[indice % len(self.imagenes)]

    def _cargar_ads(self) -> list[pygame.Surface]:
        if not self.carpeta_ads.exists():
            return [self._crear_ad_fallback("TU MARCA")]

        rutas = [
            ruta
            for ruta in sorted(self.carpeta_ads.iterdir())
            if ruta.is_file() and ruta.suffix.lower() in EXTENSIONES_ADS
        ]
        if not rutas:
            return [self._crear_ad_fallback("TU MARCA")]

        imagenes: list[pygame.Surface] = []
        for ruta in rutas:
            try:
                imagen = pygame.image.load(str(ruta)).convert()
                imagen = pygame.transform.smoothscale(imagen, self.tamano_ads)
                imagenes.append(imagen)
            except pygame.error:
                continue

        return imagenes if imagenes else [self._crear_ad_fallback("TU MARCA")]

    def _crear_ad_fallback(self, texto: str) -> pygame.Surface:
        ancho, alto = self.tamano_ads
        surface = pygame.Surface((ancho, alto))
        surface.fill((240, 240, 240))
        pygame.draw.rect(surface, (28, 28, 28), surface.get_rect(), 3)
        fuente = pygame.font.SysFont("arial", 22, bold=True)
        render = fuente.render(texto, True, (20, 20, 20))
        rect = render.get_rect(center=(ancho // 2, alto // 2))
        surface.blit(render, rect)
        return surface


def _formatear_tiempo(segundos: float) -> str:
    total = max(0, int(segundos))
    minutos = total // 60
    seg = total % 60
    return f"{minutos:02d}:{seg:02d}"


def _dibujar_pista(
    superficie: pygame.Surface,
    panel_rect: pygame.Rect,
    scroll_px: float,
    distancia_restante_m: float,
    road_renderer: RoadRenderer,
    parallax_bg: ParallaxBackground,
) -> GeometriaPista:
    parallax_bg.draw(superficie, panel_rect, scroll_px)
    pygame.draw.rect(superficie, COLOR_CESPED, (panel_rect.left, panel_rect.top + 170, panel_rect.width, panel_rect.height - 170))
    return road_renderer.draw(superficie, panel_rect, scroll_px, distancia_restante_m)


def _dibujar_objetos_laterales(
    superficie: pygame.Surface,
    panel_rect: pygame.Rect,
    geometria: GeometriaPista,
    scroll_px: float,
    road_objects: RoadObjects,
    road_renderer: RoadRenderer,
) -> None:
    road_objects.draw(superficie, panel_rect, geometria, scroll_px, road_renderer)


def _dibujar_corredor(
    superficie: pygame.Surface,
    geometria: GeometriaPista,
    corredor: EstadoCorredor,
    player_sprite: PlayerSprite,
    tiempo_anim_s: float,
    panel_rect: pygame.Rect,
) -> None:
    base_x = (geometria.x_izq_inf + geometria.x_der_inf) // 2
    base_y = geometria.fondo_y - 18
    ratio_velocidad = min(1.0, corredor.velocidad_m_s / VELOCIDAD_MAX_M_S)
    # Render del jugador desacoplado en PlayerSprite (pipeline de animaciones).
    player_sprite.draw(
        superficie,
        x_center=base_x,
        y_bottom=base_y,
        elapsed_s=tiempo_anim_s,
        speed_ratio=ratio_velocidad,
        panel_height=panel_rect.height,
    )


def _dibujar_hud_jugador(
    superficie: pygame.Surface,
    panel_rect: pygame.Rect,
    corredor: EstadoCorredor,
    tiempo_carrera_seg: float,
    fuente_titulo: pygame.font.Font,
    fuente_texto: pygame.font.Font,
) -> None:
    restante = max(0.0, DISTANCIA_META_M - corredor.distancia_m)

    texto_nombre = fuente_titulo.render(corredor.nombre, True, corredor.color)
    superficie.blit(texto_nombre, (panel_rect.left + 24, panel_rect.top + 20))

    linea_1 = fuente_texto.render(f"Distancia: {corredor.distancia_m:05.1f} m", True, COLOR_TEXTO)
    linea_2 = fuente_texto.render(f"Restante: {restante:05.1f} m", True, COLOR_TEXTO)
    linea_3 = fuente_texto.render(f"Temporizador: {_formatear_tiempo(tiempo_carrera_seg)}", True, COLOR_TEXTO)
    superficie.blit(linea_1, (panel_rect.left + 24, panel_rect.top + 64))
    superficie.blit(linea_2, (panel_rect.left + 24, panel_rect.top + 92))
    superficie.blit(linea_3, (panel_rect.left + 24, panel_rect.top + 120))

    # Barra de progreso a meta.
    progreso = max(0.0, min(1.0, corredor.distancia_m / DISTANCIA_META_M))
    bar_x = panel_rect.left + 24
    bar_y = panel_rect.top + 145
    bar_w = panel_rect.width - 48
    bar_h = 14
    pygame.draw.rect(superficie, (25, 28, 40), pygame.Rect(bar_x, bar_y, bar_w, bar_h), border_radius=7)
    pygame.draw.rect(superficie, corredor.color, pygame.Rect(bar_x, bar_y, int(bar_w * progreso), bar_h), border_radius=7)
    pygame.draw.rect(superficie, COLOR_PANEL_BORDE, pygame.Rect(bar_x, bar_y, bar_w, bar_h), 2, border_radius=7)


def _dibujar_cuenta_regresiva(superficie: pygame.Surface, t_desde_inicio: float, fuente_grande: pygame.font.Font) -> None:
    if t_desde_inicio < 1.0:
        texto = "3"
    elif t_desde_inicio < 2.0:
        texto = "2"
    elif t_desde_inicio < 3.0:
        texto = "1"
    else:
        texto = "¡YA!"

    t_local = t_desde_inicio % 1.0
    escala = 1.0 + 0.25 * (1.0 - t_local)
    color = (255, 245, 120)
    render = fuente_grande.render(texto, True, color)
    w = max(1, int(render.get_width() * escala))
    h = max(1, int(render.get_height() * escala))
    render = pygame.transform.smoothscale(render, (w, h))
    rect = render.get_rect(center=(ANCHO_VENTANA // 2, ALTO_VENTANA // 2))
    superficie.blit(render, rect)


def _dibujar_banner_estado(
    superficie: pygame.Surface,
    texto: str,
    fuente: pygame.font.Font,
    color: tuple[int, int, int] = (255, 255, 255),
) -> None:
    render = fuente.render(texto, True, color)
    rect = render.get_rect(center=(ANCHO_VENTANA // 2, 34))
    superficie.blit(render, rect)


def _reiniciar_partida(jugadores: dict[str, EstadoCorredor]) -> None:
    for corredor in jugadores.values():
        corredor.distancia_m = 0.0
        corredor.velocidad_m_s = 0.0
        corredor.scroll_px = 0.0


def ejecutar_visual_batalla_pygame() -> None:
    pygame.init()
    pygame.display.set_caption("Modo visual - Carrera 1v1")
    pantalla = pygame.display.set_mode((ANCHO_VENTANA, ALTO_VENTANA))
    reloj = pygame.time.Clock()

    fuente_titulo = pygame.font.SysFont("arial", 38, bold=True)
    fuente_texto = pygame.font.SysFont("arial", 28)
    fuente_debug = pygame.font.SysFont("arial", 20)
    fuente_banner = pygame.font.SysFont("arial", 36, bold=True)
    fuente_countdown = pygame.font.SysFont("arial", 140, bold=True)
    fuente_winner = pygame.font.SysFont("arial", 68, bold=True)
    catalogo_ads = CatalogoAds(RUTA_ASSETS_ADS, tamano_ads=(120, 70))
    road_renderer = RoadRenderer(pixels_por_metro=PIXELS_POR_METRO)
    road_objects = RoadObjects(
        get_ad=catalogo_ads.obtener,
        base_ad_size=catalogo_ads.tamano_ads,
    )
    parallax_bg = ParallaxBackground()
    # Cada jugador usa el mismo pipeline de assets:
    # assets/runners/run, assets/runners/idle, assets/runners/walk
    player_j1 = PlayerSprite(
        assets_root=RUTA_ASSETS_RUNNERS,
        tint_color=COLOR_JUGADOR_1,
    )
    player_j2 = PlayerSprite(
        assets_root=RUTA_ASSETS_RUNNERS,
        tint_color=COLOR_JUGADOR_2,
    )
    sistema_entrada = SistemaEntradaConfigurable()
    sistema_entrada.cambiar_a_teclado()

    jugadores = {
        "Jugador 1": EstadoCorredor(nombre="Jugador 1", color=COLOR_JUGADOR_1),
        "Jugador 2": EstadoCorredor(nombre="Jugador 2", color=COLOR_JUGADOR_2),
    }

    estado_juego = ESTADO_ESPERA
    t_estado_inicio = time.perf_counter()
    t_carrera_inicio = 0.0
    ganador: str | None = None
    debug_hud = DEBUG_HUD_DEFAULT

    en_ejecucion = True
    while en_ejecucion:
        dt = reloj.tick(FPS) / 1000.0
        ahora = time.perf_counter()

        teclas = pygame.key.get_pressed()
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                en_ejecucion = False
            elif evento.type == pygame.KEYDOWN:
                if evento.key == pygame.K_F1:
                    en_ejecucion = False
                elif evento.key == pygame.K_F3:
                    debug_hud = not debug_hud
                elif evento.key == pygame.K_t:
                    sistema_entrada.cambiar_a_teclado()
                elif evento.key == pygame.K_c:
                    sistema_entrada.cambiar_a_camara()
                elif estado_juego == ESTADO_ESPERA and evento.key == pygame.K_SPACE:
                    _reiniciar_partida(jugadores)
                    estado_juego = ESTADO_CUENTA_REGRESIVA
                    t_estado_inicio = ahora

        # La carrera consume solo velocidades de la interfaz de entrada unificada.
        sistema_entrada.actualizar(teclas)
        input_vel_j1 = sistema_entrada.obtener_velocidad_jugador1()
        input_vel_j2 = sistema_entrada.obtener_velocidad_jugador2()

        if estado_juego == ESTADO_CUENTA_REGRESIVA:
            if (ahora - t_estado_inicio) >= DURACION_CUENTA_REGRESIVA_SEG:
                estado_juego = ESTADO_CARRERA
                t_carrera_inicio = ahora

        if estado_juego == ESTADO_CARRERA:
            for nombre, intensidad in [("Jugador 1", input_vel_j1), ("Jugador 2", input_vel_j2)]:
                corredor = jugadores[nombre]
                if intensidad > 0.01:
                    corredor.velocidad_m_s = min(
                        VELOCIDAD_MAX_M_S,
                        corredor.velocidad_m_s + ACELERACION_M_S2 * intensidad * dt,
                    )
                else:
                    corredor.velocidad_m_s = max(
                        0.0,
                        corredor.velocidad_m_s - DESACELERACION_M_S2 * dt,
                    )

                corredor.distancia_m += corredor.velocidad_m_s * dt
                corredor.scroll_px += corredor.velocidad_m_s * PIXELS_POR_METRO * dt

            if jugadores["Jugador 1"].distancia_m >= DISTANCIA_META_M or jugadores["Jugador 2"].distancia_m >= DISTANCIA_META_M:
                if jugadores["Jugador 1"].distancia_m >= DISTANCIA_META_M and jugadores["Jugador 2"].distancia_m >= DISTANCIA_META_M:
                    ganador = (
                        "Jugador 1"
                        if jugadores["Jugador 1"].distancia_m >= jugadores["Jugador 2"].distancia_m
                        else "Jugador 2"
                    )
                elif jugadores["Jugador 1"].distancia_m >= DISTANCIA_META_M:
                    ganador = "Jugador 1"
                else:
                    ganador = "Jugador 2"

                estado_juego = ESTADO_GANADOR
                t_estado_inicio = ahora

        if estado_juego == ESTADO_GANADOR:
            if (ahora - t_estado_inicio) >= DURACION_PANTALLA_GANADOR_SEG:
                _reiniciar_partida(jugadores)
                estado_juego = ESTADO_ESPERA
                t_estado_inicio = ahora
                ganador = None

        tiempo_carrera = (ahora - t_carrera_inicio) if estado_juego in (ESTADO_CARRERA, ESTADO_GANADOR) else 0.0

        pantalla.fill(COLOR_FONDO)
        panel_izq = pygame.Rect(0, 0, DIVISION_X, ALTO_VENTANA)
        panel_der = pygame.Rect(DIVISION_X, 0, DIVISION_X, ALTO_VENTANA)

        pista_izq = _dibujar_pista(
            pantalla,
            panel_izq,
            jugadores["Jugador 1"].scroll_px,
            max(0.0, DISTANCIA_META_M - jugadores["Jugador 1"].distancia_m),
            road_renderer,
            parallax_bg,
        )
        pista_der = _dibujar_pista(
            pantalla,
            panel_der,
            jugadores["Jugador 2"].scroll_px,
            max(0.0, DISTANCIA_META_M - jugadores["Jugador 2"].distancia_m),
            road_renderer,
            parallax_bg,
        )
        _dibujar_objetos_laterales(
            pantalla,
            panel_izq,
            pista_izq,
            jugadores["Jugador 1"].scroll_px,
            road_objects,
            road_renderer,
        )
        _dibujar_objetos_laterales(
            pantalla,
            panel_der,
            pista_der,
            jugadores["Jugador 2"].scroll_px,
            road_objects,
            road_renderer,
        )

        _dibujar_corredor(pantalla, pista_izq, jugadores["Jugador 1"], player_j1, ahora, panel_izq)
        _dibujar_corredor(pantalla, pista_der, jugadores["Jugador 2"], player_j2, ahora, panel_der)
        _dibujar_hud_jugador(pantalla, panel_izq, jugadores["Jugador 1"], tiempo_carrera, fuente_titulo, fuente_texto)
        _dibujar_hud_jugador(pantalla, panel_der, jugadores["Jugador 2"], tiempo_carrera, fuente_titulo, fuente_texto)
        pygame.draw.line(pantalla, (110, 110, 125), (DIVISION_X, 0), (DIVISION_X, ALTO_VENTANA), 4)
        if debug_hud:
            texto_modo = fuente_texto.render(f"Modo actual: {sistema_entrada.modo_actual_texto}", True, COLOR_TEXTO)
            rect_modo = texto_modo.get_rect(center=(ANCHO_VENTANA // 2, 74))
            pantalla.blit(texto_modo, rect_modo)

        if sistema_entrada.modo_actual_texto == "Cámara":
            dbg = sistema_entrada.obtener_debug_pipeline()
            if debug_hud:
                lineas_debug = [
                    f"Estado de camara: {dbg.estado_camara}",
                    f"Personas detectadas: {dbg.personas_detectadas}",
                    f"Jugador 1 registrado: {'Si' if dbg.jugador1_registrado else 'No'}",
                    f"Jugador 2 registrado: {'Si' if dbg.jugador2_registrado else 'No'}",
                    f"Movimiento pie izquierdo: {dbg.movimiento_pie_izquierdo:.2f}",
                    f"Movimiento pie derecho: {dbg.movimiento_pie_derecho:.2f}",
                    f"Velocidad enviada J1: {dbg.velocidad_j1:.2f}",
                    f"Velocidad enviada J2: {dbg.velocidad_j2:.2f}",
                ]
                if dbg.jugador1_desconectado:
                    lineas_debug.append("Jugador 1 desconectado")
                if dbg.jugador2_desconectado:
                    lineas_debug.append("Jugador 2 desconectado")
                y_dbg = 106
                for linea in lineas_debug:
                    render_dbg = fuente_debug.render(linea, True, (250, 250, 180))
                    pantalla.blit(render_dbg, (ANCHO_VENTANA // 2 - 180, y_dbg))
                    y_dbg += 20
            else:
                if (not dbg.jugador1_registrado) or dbg.jugador1_desconectado:
                    aviso = fuente_debug.render("Esperando jugador...", True, (235, 235, 200))
                    rect = aviso.get_rect(center=(panel_izq.centerx, 55))
                    pantalla.blit(aviso, rect)
                if (not dbg.jugador2_registrado) or dbg.jugador2_desconectado:
                    aviso = fuente_debug.render("Esperando jugador...", True, (235, 235, 200))
                    rect = aviso.get_rect(center=(panel_der.centerx, 55))
                    pantalla.blit(aviso, rect)

        if estado_juego == ESTADO_ESPERA:
            _dibujar_banner_estado(
                pantalla,
                "Presiona ESPACIO para comenzar",
                fuente_banner,
            )
        elif estado_juego == ESTADO_CUENTA_REGRESIVA:
            _dibujar_cuenta_regresiva(pantalla, ahora - t_estado_inicio, fuente_countdown)
        elif estado_juego == ESTADO_CARRERA:
            _dibujar_banner_estado(pantalla, "CARRERA EN CURSO - Meta 100m", fuente_banner, (255, 255, 180))
        elif estado_juego == ESTADO_GANADOR and ganador is not None:
            overlay = pygame.Surface((ANCHO_VENTANA, ALTO_VENTANA), pygame.SRCALPHA)
            overlay.fill((10, 10, 15, 130))
            pantalla.blit(overlay, (0, 0))
            texto = f"{ganador} gana!"
            render = fuente_winner.render(texto, True, jugadores[ganador].color)
            rect = render.get_rect(center=(ANCHO_VENTANA // 2, ALTO_VENTANA // 2))
            pantalla.blit(render, rect)

        pygame.display.flip()

    sistema_entrada.cerrar()
    pygame.quit()
