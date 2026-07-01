import time
from typing import Any

import cv2

from .deteccion_pies import (
    COLORES_JUGADOR,
    UMBRAL_PRESENCIA_LANDMARK,
    UMBRAL_VISIBILIDAD_LANDMARK,
    JugadorDetectado,
    SuavizadorPoseVisual,
    crear_pose_landmarker,
    detectar_jugadores,
    dibujar_jugadores,
    dibujar_panel_coordenadas,
)
from .fase1_webcam import mostrar_ventana_error
from .movimiento_pies import MedidorMovimientoPies
from .progreso import SistemaProgreso, dibujar_barra_progreso
from .seguimiento_jugador import ResultadoSeguimiento, SeguimientoBatallaDosJugadores

ESTADO_ESPERA = "ESPERANDO_JUGADORES"
ESTADO_CUENTA_REGRESIVA = "CUENTA_REGRESIVA"
ESTADO_PARTIDA = "PARTIDA_INICIADA"
ESTADO_FINALIZADO = "FINALIZADO"

UMBRAL_MINIMO_MOVIMIENTO_PX = 2.8
FACTOR_SUAVIZADO_COORDENADAS = 0.40
VENTANA_MOVIL_FRAMES = 4
TRACK_PERDIDA_TEMPORAL_FRAMES = 90
TRACK_CONFIRMACION_REGISTRO_FRAMES = 6
TRACK_DISTANCIA_CANDIDATO_REGISTRO_PX = 150.0
TRACK_SEPARACION_MIN_REGISTRO_J2_PX = 120.0
TRACK_DISTANCIA_MAX_ASOCIACION_PX = 220.0
TRACK_MAX_DIFERENCIA_TAMANO_RATIO = 0.60
TRACK_UMBRAL_AMBIGUEDAD_COSTO = 28.0
TRACK_DISTANCIA_CRUCE_PX = 120.0

NOMBRE_VENTANA = "Fase 2 - Batalla de baile (2 jugadores)"
ANCHO_VENTANA = 1700
ALTO_VENTANA = 1000
FUENTE_UI = cv2.FONT_HERSHEY_TRIPLEX
TIEMPO_CUENTA_REGRESIVA_SEG = 3.0
F1_KEY_CODES = {0x70, 7340032, 1113984}


def _crear_medidor_movimiento() -> MedidorMovimientoPies:
    return MedidorMovimientoPies(
        umbral_minimo_px=UMBRAL_MINIMO_MOVIMIENTO_PX,
        factor_suavizado=FACTOR_SUAVIZADO_COORDENADAS,
        ventana_movil_frames=VENTANA_MOVIL_FRAMES,
    )


def _crear_sistema_progreso() -> dict[str, SistemaProgreso]:
    return {
        "Jugador 1": SistemaProgreso(subida_por_movimiento=2.9, bajada_por_segundo=5.0),
        "Jugador 2": SistemaProgreso(subida_por_movimiento=2.9, bajada_por_segundo=5.0),
    }


def _crear_tracker() -> SeguimientoBatallaDosJugadores:
    return SeguimientoBatallaDosJugadores(
        frames_perdida_temporal=TRACK_PERDIDA_TEMPORAL_FRAMES,
        frames_confirmacion_registro=TRACK_CONFIRMACION_REGISTRO_FRAMES,
        distancia_max_candidato_registro_px=TRACK_DISTANCIA_CANDIDATO_REGISTRO_PX,
        separacion_min_registro_j2_px=TRACK_SEPARACION_MIN_REGISTRO_J2_PX,
        distancia_max_asociacion_px=TRACK_DISTANCIA_MAX_ASOCIACION_PX,
        max_diferencia_tamano_ratio=TRACK_MAX_DIFERENCIA_TAMANO_RATIO,
        umbral_ambiguedad_costo=TRACK_UMBRAL_AMBIGUEDAD_COSTO,
        distancia_cruce_px=TRACK_DISTANCIA_CRUCE_PX,
    )


def _posicion_barra_jugador(
    etiqueta: str,
    centro: tuple[int, int],
    frame_shape: tuple[int, ...],
    tamano_barra: tuple[int, int] = (280, 22),
) -> tuple[int, int]:
    alto, ancho = frame_shape[:2]
    cx, cy = centro
    barra_w, barra_h = tamano_barra

    y = max(20, min(alto - barra_h - 35, cy - 85))
    if etiqueta == "Jugador 1":
        x = cx - barra_w - 35
    else:
        x = cx + 35
    x = max(10, min(ancho - barra_w - 10, x))
    return x, y


def _dibujar_estado_partida(frame: Any, estado_juego: str) -> None:
    texto = f"Estado de la partida: {estado_juego}"
    cv2.putText(
        frame,
        texto,
        (20, 36),
        FUENTE_UI,
        0.65,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )


def _dibujar_pantalla_espera(
    frame: Any,
    jugadores_detectados: list[str],
) -> None:
    overlay = frame.copy()
    h, w = frame.shape[:2]
    x1, y1 = w // 2 - 360, h // 2 - 130
    x2, y2 = w // 2 + 360, h // 2 + 120
    cv2.rectangle(overlay, (x1, y1), (x2, y2), (15, 15, 15), -1)
    cv2.addWeighted(overlay, 0.72, frame, 0.28, 0, frame)

    cv2.putText(
        frame,
        "Esperando jugadores",
        (x1 + 30, y1 + 55),
        FUENTE_UI,
        1.0,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )

    lista = ", ".join(jugadores_detectados) if jugadores_detectados else "Ninguno"
    cv2.putText(
        frame,
        f"Jugadores detectados: {lista}",
        (x1 + 30, y1 + 95),
        FUENTE_UI,
        0.62,
        (200, 200, 200),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "Presiona ESPACIO para comenzar",
        (x1 + 30, y1 + 140),
        FUENTE_UI,
        0.75,
        (0, 255, 255),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "R = Reiniciar registro",
        (x1 + 30, y1 + 180),
        FUENTE_UI,
        0.58,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )


def _dibujar_cuenta_regresiva(frame: Any, segundos_restantes: int) -> None:
    texto = str(segundos_restantes)
    h, w = frame.shape[:2]
    size, _ = cv2.getTextSize(texto, FUENTE_UI, 4.0, 6)
    x = (w - size[0]) // 2
    y = (h + size[1]) // 2
    cv2.putText(
        frame,
        texto,
        (x, y),
        FUENTE_UI,
        4.0,
        (0, 255, 255),
        6,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "Preparense...",
        (w // 2 - 170, y + 55),
        FUENTE_UI,
        0.9,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )


def _dibujar_debug(
    frame: Any,
    fps: float,
    resultado_tracking: ResultadoSeguimiento,
    movimiento_por_jugador: dict[str, dict[str, float]],
) -> None:
    y = frame.shape[0] - 170
    cv2.putText(
        frame,
        (
            "J1 bruto/filtrado/usado: "
            f"{movimiento_por_jugador['Jugador 1']['bruto']:.2f} / "
            f"{movimiento_por_jugador['Jugador 1']['filtrado']:.2f} / "
            f"{movimiento_por_jugador['Jugador 1']['usado']:.2f}"
        ),
        (10, y),
        FUENTE_UI,
        0.50,
        COLORES_JUGADOR["Jugador 1"],
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        (
            "J2 bruto/filtrado/usado: "
            f"{movimiento_por_jugador['Jugador 2']['bruto']:.2f} / "
            f"{movimiento_por_jugador['Jugador 2']['filtrado']:.2f} / "
            f"{movimiento_por_jugador['Jugador 2']['usado']:.2f}"
        ),
        (10, y + 28),
        FUENTE_UI,
        0.50,
        COLORES_JUGADOR["Jugador 2"],
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        (
            f"Umbral mov: {UMBRAL_MINIMO_MOVIMIENTO_PX:.1f}px | "
            f"Ventana: {VENTANA_MOVIL_FRAMES} | "
            f"Conf min vis/pres: {UMBRAL_VISIBILIDAD_LANDMARK:.2f}/{UMBRAL_PRESENCIA_LANDMARK:.2f}"
        ),
        (10, y + 56),
        FUENTE_UI,
        0.48,
        (220, 220, 220),
        1,
        cv2.LINE_AA,
    )

    estado_j1 = resultado_tracking.estados["Jugador 1"].descripcion
    estado_j2 = resultado_tracking.estados["Jugador 2"].descripcion
    cv2.putText(
        frame,
        f"Estado J1: {estado_j1}",
        (420, 45),
        FUENTE_UI,
        0.54,
        COLORES_JUGADOR["Jugador 1"],
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        f"Estado J2: {estado_j2}",
        (420, 75),
        FUENTE_UI,
        0.54,
        COLORES_JUGADOR["Jugador 2"],
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        f"FPS: {fps:.1f}",
        (frame.shape[1] - 170, 32),
        FUENTE_UI,
        0.8,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )


def ejecutar_fase2_deteccion_pies(
    fuente_entrada: int | str = 0,
    reproducir_video_en_bucle: bool = True,
) -> None:
    modo_video = isinstance(fuente_entrada, str)
    camara = cv2.VideoCapture(fuente_entrada)
    if not camara.isOpened():
        if modo_video:
            mostrar_ventana_error(f"No se pudo abrir el video: {fuente_entrada}")
        else:
            mostrar_ventana_error("Verifica permisos o que no este en uso.")
        return

    camara.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    camara.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    cv2.namedWindow(NOMBRE_VENTANA, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(NOMBRE_VENTANA, ANCHO_VENTANA, ALTO_VENTANA)

    try:
        pose_landmarker = crear_pose_landmarker(max_poses=4)
    except RuntimeError as exc:
        camara.release()
        mostrar_ventana_error(str(exc))
        return

    ultimo_timestamp = 0
    tiempo_anterior = time.perf_counter()
    medidor_movimiento = _crear_medidor_movimiento()
    sistema_progreso = _crear_sistema_progreso()
    tracker = _crear_tracker()
    suavizador_pose = SuavizadorPoseVisual(factor_suavizado=FACTOR_SUAVIZADO_COORDENADAS)

    estado_juego = ESTADO_ESPERA
    jugadores_bloqueados: set[str] = set()
    ultimos_centros_bloqueados: dict[str, tuple[int, int]] = {}
    inicio_cuenta_regresiva: float | None = None
    mostrar_metricas = False
    frames_bloqueado_sin_activos = 0

    try:
        while True:
            ok, frame = camara.read()
            if not ok:
                if modo_video and reproducir_video_en_bucle:
                    camara.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ok, frame = camara.read()
                    if not ok:
                        mostrar_ventana_error("No se pudo reiniciar el video en bucle.")
                        break
                else:
                    if modo_video:
                        mostrar_ventana_error("No se pudo leer un frame del video.")
                    else:
                        mostrar_ventana_error("No se pudo leer un frame de la camara.")
                    break

            tiempo_actual = time.perf_counter()
            delta_segundos = max(tiempo_actual - tiempo_anterior, 1e-6)
            tiempo_anterior = tiempo_actual

            timestamp_ms = int(time.perf_counter() * 1000)
            if timestamp_ms <= ultimo_timestamp:
                timestamp_ms = ultimo_timestamp + 1
            ultimo_timestamp = timestamp_ms

            detecciones = detectar_jugadores(
                landmarker=pose_landmarker,
                frame_bgr=frame,
                timestamp_ms=timestamp_ms,
                max_jugadores=4,
            )

            resultado_tracking = tracker.actualizar(detecciones)
            jugadores_suavizados: dict[str, JugadorDetectado] = {}
            for etiqueta, jugador in resultado_tracking.jugadores_activos:
                jugadores_suavizados[etiqueta] = suavizador_pose.suavizar_jugador(etiqueta, jugador, frame.shape)

            if estado_juego == ESTADO_ESPERA and resultado_tracking.registro_bloqueado and not jugadores_suavizados:
                frames_bloqueado_sin_activos += 1
            else:
                frames_bloqueado_sin_activos = 0

            if estado_juego == ESTADO_ESPERA and frames_bloqueado_sin_activos > 120:
                tracker = _crear_tracker()
                medidor_movimiento = _crear_medidor_movimiento()
                sistema_progreso = _crear_sistema_progreso()
                suavizador_pose = SuavizadorPoseVisual(factor_suavizado=FACTOR_SUAVIZADO_COORDENADAS)
                jugadores_bloqueados = set()
                ultimos_centros_bloqueados = {}
                frames_bloqueado_sin_activos = 0
                resultado_tracking = tracker.actualizar(detecciones)

            if estado_juego == ESTADO_PARTIDA:
                jugadores_etiquetados = [
                    (etiqueta, jugadores_suavizados[etiqueta])
                    for etiqueta in ("Jugador 1", "Jugador 2")
                    if etiqueta in jugadores_bloqueados and etiqueta in jugadores_suavizados
                ]
            elif estado_juego == ESTADO_CUENTA_REGRESIVA:
                jugadores_etiquetados = [
                    (etiqueta, jugadores_suavizados[etiqueta])
                    for etiqueta in ("Jugador 1", "Jugador 2")
                    if etiqueta in jugadores_bloqueados and etiqueta in jugadores_suavizados
                ]
            else:
                jugadores_etiquetados = [
                    (etiqueta, jugadores_suavizados[etiqueta])
                    for etiqueta in ("Jugador 1", "Jugador 2")
                    if etiqueta in jugadores_suavizados
                ]

            dibujar_jugadores(frame, jugadores_etiquetados)
            if mostrar_metricas:
                dibujar_panel_coordenadas(frame, jugadores_etiquetados)

            etiquetas_visibles_mov = (
                {etiqueta for etiqueta, _ in jugadores_etiquetados}
                if estado_juego == ESTADO_PARTIDA
                else set()
            )
            medidor_movimiento.sincronizar_jugadores_visibles(etiquetas_visibles_mov)
            suavizador_pose.limpiar_etiquetas_inactivas(set(jugadores_suavizados.keys()))

            movimiento_por_jugador = {
                "Jugador 1": {"bruto": 0.0, "filtrado": 0.0, "usado": 0.0},
                "Jugador 2": {"bruto": 0.0, "filtrado": 0.0, "usado": 0.0},
            }
            progreso_por_jugador = {
                "Jugador 1": sistema_progreso["Jugador 1"].valor,
                "Jugador 2": sistema_progreso["Jugador 2"].valor,
            }

            if estado_juego == ESTADO_PARTIDA:
                for etiqueta in jugadores_bloqueados:
                    jugador = jugadores_suavizados.get(etiqueta)
                    if jugador is None:
                        movimiento = {"usado": 0.0}
                    else:
                        ultimos_centros_bloqueados[etiqueta] = jugador.centro
                        resultado_mov = medidor_movimiento.actualizar(etiqueta, jugador.puntos_pie)
                        movimiento_por_jugador[etiqueta]["bruto"] = resultado_mov.bruto.total
                        movimiento_por_jugador[etiqueta]["filtrado"] = resultado_mov.filtrado.total
                        movimiento_por_jugador[etiqueta]["usado"] = resultado_mov.suavizado.total
                        movimiento = movimiento_por_jugador[etiqueta]

                    progreso_por_jugador[etiqueta] = sistema_progreso[etiqueta].actualizar(
                        movimiento_total=movimiento["usado"],
                        delta_segundos=delta_segundos,
                    )

                for etiqueta in ("Jugador 1", "Jugador 2"):
                    if etiqueta not in jugadores_bloqueados:
                        continue
                    centro_actual = (
                        jugadores_suavizados[etiqueta].centro
                        if etiqueta in jugadores_suavizados
                        else ultimos_centros_bloqueados.get(etiqueta)
                    )
                    if centro_actual is None:
                        continue
                    pos_barra = _posicion_barra_jugador(etiqueta, centro_actual, frame.shape)
                    dibujar_barra_progreso(
                        frame,
                        progreso_por_jugador[etiqueta],
                        etiqueta=etiqueta,
                        posicion=pos_barra,
                        tamano=(280, 22),
                        color=COLORES_JUGADOR[etiqueta],
                    )

            _dibujar_estado_partida(frame, estado_juego)

            if estado_juego == ESTADO_ESPERA:
                jugadores_detectados = [
                    etiqueta for etiqueta in ("Jugador 1", "Jugador 2") if etiqueta in jugadores_suavizados
                ]
                _dibujar_pantalla_espera(frame, jugadores_detectados)
            elif estado_juego == ESTADO_CUENTA_REGRESIVA and inicio_cuenta_regresiva is not None:
                transcurrido = time.perf_counter() - inicio_cuenta_regresiva
                restante = int(TIEMPO_CUENTA_REGRESIVA_SEG - transcurrido + 0.999)
                if restante <= 0:
                    estado_juego = ESTADO_PARTIDA
                    inicio_cuenta_regresiva = None
                    medidor_movimiento = _crear_medidor_movimiento()
                    sistema_progreso = _crear_sistema_progreso()
                else:
                    _dibujar_cuenta_regresiva(frame, restante)
                    cv2.putText(
                        frame,
                        "R = Reiniciar batalla",
                        (frame.shape[1] // 2 - 120, frame.shape[0] - 25),
                        FUENTE_UI,
                        0.55,
                        (255, 255, 255),
                        1,
                        cv2.LINE_AA,
                    )
            elif estado_juego == ESTADO_PARTIDA:
                cv2.putText(
                    frame,
                    "R = Reiniciar batalla",
                    (frame.shape[1] // 2 - 120, frame.shape[0] - 25),
                    FUENTE_UI,
                    0.55,
                    (255, 255, 255),
                    1,
                    cv2.LINE_AA,
                )
            elif estado_juego == ESTADO_FINALIZADO:
                cv2.putText(
                    frame,
                    "Estado finalizado reservado para futuras fases",
                    (frame.shape[1] // 2 - 300, frame.shape[0] - 25),
                    FUENTE_UI,
                    0.70,
                    (255, 255, 255),
                    2,
                    cv2.LINE_AA,
                )

            fps = 1.0 / delta_segundos
            if mostrar_metricas:
                _dibujar_debug(frame, fps, resultado_tracking, movimiento_por_jugador)
            else:
                cv2.putText(
                    frame,
                    "F1 = Mostrar metricas tecnicas",
                    (frame.shape[1] - 420, frame.shape[0] - 20),
                    FUENTE_UI,
                    0.48,
                    (220, 220, 220),
                    1,
                    cv2.LINE_AA,
                )

            cv2.imshow(NOMBRE_VENTANA, frame)
            tecla = cv2.waitKeyEx(1)
            tecla_baja = tecla & 0xFF

            if tecla == 27:
                break
            if tecla in F1_KEY_CODES or tecla_baja == 0x70:
                mostrar_metricas = not mostrar_metricas
                continue
            if tecla_baja in (ord("r"), ord("R")):
                estado_juego = ESTADO_ESPERA
                tracker = _crear_tracker()
                medidor_movimiento = _crear_medidor_movimiento()
                sistema_progreso = _crear_sistema_progreso()
                suavizador_pose = SuavizadorPoseVisual(factor_suavizado=FACTOR_SUAVIZADO_COORDENADAS)
                jugadores_bloqueados = set()
                ultimos_centros_bloqueados = {}
                inicio_cuenta_regresiva = None
                frames_bloqueado_sin_activos = 0
                continue
            if tecla_baja == 32 and estado_juego == ESTADO_ESPERA:
                jugadores_detectados = {
                    etiqueta
                    for etiqueta in ("Jugador 1", "Jugador 2")
                    if (
                        etiqueta in jugadores_suavizados
                        and resultado_tracking.estados[etiqueta].activo
                        and len(jugadores_suavizados[etiqueta].puntos_pie) >= 3
                    )
                }
                if jugadores_detectados:
                    estado_juego = ESTADO_CUENTA_REGRESIVA
                    jugadores_bloqueados = set(jugadores_detectados)
                    for etiqueta in jugadores_bloqueados:
                        ultimos_centros_bloqueados[etiqueta] = jugadores_suavizados[etiqueta].centro
                    inicio_cuenta_regresiva = time.perf_counter()
    finally:
        pose_landmarker.close()

    camara.release()
    cv2.destroyAllWindows()
