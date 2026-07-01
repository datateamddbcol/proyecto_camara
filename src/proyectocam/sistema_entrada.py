from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from typing import Any

import pygame


MODO_TECLADO = "TECLADO"
MODO_CAMARA = "CAMARA"

# Overlay de texto tecnico en ventana OpenCV de depuracion (oculto por defecto).
MOSTRAR_OVERLAY_DEBUG_CAMARA = False


@dataclass
class DebugPipelineCamara:
    estado_camara: str = "ERROR"
    personas_detectadas: int = 0
    jugador1_registrado: bool = False
    jugador2_registrado: bool = False
    jugador1_desconectado: bool = False
    jugador2_desconectado: bool = False
    movimiento_pie_izquierdo: float = 0.0
    movimiento_pie_derecho: float = 0.0
    movimiento_pie_izquierdo_j2: float = 0.0
    movimiento_pie_derecho_j2: float = 0.0
    velocidad_j1: float = 0.0
    velocidad_j2: float = 0.0


@dataclass
class ParametrosDetectorCarrera:
    # Altura minima de movimiento por pie para considerar un paso potencial.
    altura_minima_movimiento_px: float = 4.5
    # Tiempo minimo entre pasos alternados validos.
    tiempo_min_entre_pasos_s: float = 0.12
    # Tiempo maximo para seguir considerando continuidad de carrera.
    tiempo_max_entre_pasos_s: float = 0.85
    # Ganancia global del detector de patron.
    sensibilidad: float = 1.0
    # Limite maximo de velocidad/intensidad enviada al juego.
    velocidad_max: float = 1.0


@dataclass
class EstadoDetectorCarrera:
    ultimo_pie_dominante: int = 0  # 0=ninguno, 1=izq, 2=der
    ultimo_paso_s: float = 0.0
    confianza_patron: float = 0.0
    pasos_izq: int = 0
    pasos_der: int = 0
    cadencias_hz: deque[float] | None = None
    intervalos_s: deque[float] | None = None


class SistemaEntradaConfigurable:
    """
    Adaptador de entrada para el juego.
    Reutiliza el pipeline original de fase2_deteccion_pies como fuente de verdad.
    """

    def __init__(self) -> None:
        self._modo = MODO_TECLADO
        self._velocidad_j1 = 0.0
        self._velocidad_j2 = 0.0
        self._texto_estado = "Modo actual: Teclado"

        self._cv2: Any | None = None
        self._captura: Any | None = None
        self._landmarker: Any | None = None
        self._detectar_jugadores_fn: Any | None = None
        self._dibujar_jugadores_fn: Any | None = None
        self._suavizador_pose: Any | None = None
        self._tracker: Any | None = None
        self._medidor: Any | None = None

        self._nombre_ventana_debug = "Debug Camara - Proyectocam"
        self._ultimo_timestamp_ms = 0
        self._contador_frames_camara = 0

        self._debug_pipeline = DebugPipelineCamara()
        self._parametros_carrera = ParametrosDetectorCarrera()
        self._estado_carrera: dict[str, EstadoDetectorCarrera] = {
            "Jugador 1": EstadoDetectorCarrera(cadencias_hz=deque(maxlen=10), intervalos_s=deque(maxlen=10)),
            "Jugador 2": EstadoDetectorCarrera(cadencias_hz=deque(maxlen=10), intervalos_s=deque(maxlen=10)),
        }

    @property
    def modo_actual_texto(self) -> str:
        return "Teclado" if self._modo == MODO_TECLADO else "Cámara"

    @property
    def texto_estado(self) -> str:
        return self._texto_estado

    def obtener_debug_pipeline(self) -> DebugPipelineCamara:
        return self._debug_pipeline

    def cambiar_a_teclado(self) -> None:
        self._modo = MODO_TECLADO
        self._texto_estado = "Modo actual: Teclado"
        self._debug_pipeline.estado_camara = "ERROR"
        self._liberar_camara()

    def cambiar_a_camara(self) -> bool:
        if self._inicializar_camara():
            self._modo = MODO_CAMARA
            self._texto_estado = "Modo actual: Cámara"
            print("Camera mode enabled")
            return True
        self.cambiar_a_teclado()
        return False

    def actualizar(self, teclas: Any) -> None:
        if self._modo == MODO_TECLADO:
            self._actualizar_desde_teclado(teclas)
            return
        if not self._actualizar_desde_camara():
            self.cambiar_a_teclado()
            self._texto_estado = "Modo actual: Teclado (camara no disponible)"
            self._actualizar_desde_teclado(teclas)

    def obtener_velocidad_jugador1(self) -> float:
        return self._velocidad_j1

    def obtener_velocidad_jugador2(self) -> float:
        return self._velocidad_j2

    def cerrar(self) -> None:
        self._liberar_camara()

    def _actualizar_desde_teclado(self, teclas: Any) -> None:
        self._velocidad_j1 = 1.0 if teclas[pygame.K_w] else 0.0
        self._velocidad_j2 = 1.0 if teclas[pygame.K_UP] else 0.0

    def _actualizar_desde_camara(self) -> bool:
        try:
            if self._captura is None or self._landmarker is None:
                self._debug_pipeline.estado_camara = "ERROR"
                return False
            if not self._captura.isOpened():
                print("Camera disconnected")
                self._debug_pipeline.estado_camara = "ERROR"
                return False

            ret, frame = self._captura.read()
            if not ret or frame is None:
                print("Camera disconnected")
                self._debug_pipeline.estado_camara = "ERROR"
                return False

            self._contador_frames_camara += 1
            if self._contador_frames_camara % 20 == 0:
                print("Camera frame received")
            self._debug_pipeline.estado_camara = "OK"

            timestamp_ms = int(time.perf_counter() * 1000.0)
            if timestamp_ms <= self._ultimo_timestamp_ms:
                timestamp_ms = self._ultimo_timestamp_ms + 1
            self._ultimo_timestamp_ms = timestamp_ms

            # Pipeline original: detectar -> trackear -> suavizar -> movimiento.
            detecciones = self._detectar_jugadores_fn(
                self._landmarker,
                frame,
                timestamp_ms,
                max_jugadores=4,
            )
            resultado_tracking = self._tracker.actualizar(detecciones)

            jugadores_suavizados: dict[str, Any] = {}
            for etiqueta, jugador in resultado_tracking.jugadores_activos:
                jugadores_suavizados[etiqueta] = self._suavizador_pose.suavizar_jugador(etiqueta, jugador, frame.shape)
            self._suavizador_pose.limpiar_etiquetas_inactivas(set(jugadores_suavizados.keys()))
            self._medidor.sincronizar_jugadores_visibles(set(jugadores_suavizados.keys()))

            vel_j1_obj = 0.0
            vel_j2_obj = 0.0
            mov_izq_j1 = 0.0
            mov_der_j1 = 0.0
            mov_izq_j2 = 0.0
            mov_der_j2 = 0.0

            for etiqueta, jugador in jugadores_suavizados.items():
                resultado_mov = self._medidor.actualizar(etiqueta, jugador.puntos_pie)
                print(
                    f"[ENTRADA] "
                    f"Total={resultado_mov.suavizado.total:.2f}"
                )
                # Adaptacion minima: consume directamente el detector de patron del medidor.
                intensidad = resultado_mov.suavizado.total
                if etiqueta == "Jugador 1":
                    mov_izq_j1 = resultado_mov.suavizado.pie_izquierdo
                    mov_der_j1 = resultado_mov.suavizado.pie_derecho
                    vel_j1_obj = intensidad
                elif etiqueta == "Jugador 2":
                    mov_izq_j2 = resultado_mov.suavizado.pie_izquierdo
                    mov_der_j2 = resultado_mov.suavizado.pie_derecho
                    vel_j2_obj = intensidad

            estado_j1 = resultado_tracking.estados.get("Jugador 1")
            estado_j2 = resultado_tracking.estados.get("Jugador 2")
            activo_j1 = bool(estado_j1.activo) if estado_j1 else False
            activo_j2 = bool(estado_j2.activo) if estado_j2 else False
            hay_mov_real_j1 = (mov_izq_j1 + mov_der_j1) > 0.0
            hay_mov_real_j2 = (mov_izq_j2 + mov_der_j2) > 0.0

            # La capa de entrada ya no retiene velocidad residual:
            # cuando no hay movimiento/track activo, envia 0 inmediatamente
            # y el frenado temporal lo resuelve la fisica del juego.
            # Unifica la ruta de frenado:
            # - jugador perdido
            # - jugador visible pero sin movimiento real de pies
            # Ambos casos deben enviar exactamente 0 para que el juego use
            # la misma desaceleracion fisica.
            if activo_j1 and hay_mov_real_j1:
                self._velocidad_j1 = vel_j1_obj
            else:
                self._velocidad_j1 = 0.0
            if activo_j2 and hay_mov_real_j2:
                self._velocidad_j2 = vel_j2_obj
            else:
                self._velocidad_j2 = 0.0
            if self._velocidad_j1 < 0.01:
                self._velocidad_j1 = 0.0
            if self._velocidad_j2 < 0.01:
                self._velocidad_j2 = 0.0
            velocidad = self._velocidad_j1
            print(
                f"[JUEGO] "
                f"Velocidad={velocidad:.2f}"
            )
            velocidad = self._velocidad_j2
            print(
                f"[JUEGO] "
                f"Velocidad={velocidad:.2f}"
            )

            reg_j1 = self._slot_registrado("Jugador 1")
            reg_j2 = self._slot_registrado("Jugador 2")
            self._debug_pipeline.personas_detectadas = len(detecciones)
            self._debug_pipeline.jugador1_registrado = reg_j1
            self._debug_pipeline.jugador2_registrado = reg_j2
            self._debug_pipeline.jugador1_desconectado = reg_j1 and not activo_j1
            self._debug_pipeline.jugador2_desconectado = reg_j2 and not activo_j2
            self._debug_pipeline.movimiento_pie_izquierdo = mov_izq_j1
            self._debug_pipeline.movimiento_pie_derecho = mov_der_j1
            self._debug_pipeline.movimiento_pie_izquierdo_j2 = mov_izq_j2
            self._debug_pipeline.movimiento_pie_derecho_j2 = mov_der_j2
            self._debug_pipeline.velocidad_j1 = self._velocidad_j1
            self._debug_pipeline.velocidad_j2 = self._velocidad_j2

            frame_debug = frame.copy()
            if self._dibujar_jugadores_fn is not None:
                jugadores_etiquetados = [(etiqueta, jugador) for etiqueta, jugador in jugadores_suavizados.items()]
                self._dibujar_jugadores_fn(frame_debug, jugadores_etiquetados)

            if MOSTRAR_OVERLAY_DEBUG_CAMARA:
                lineas = [
                    f"Estado camara: {self._debug_pipeline.estado_camara}",
                    f"Personas detectadas: {self._debug_pipeline.personas_detectadas}",
                    f"Jugador 1 registrado: {'Si' if reg_j1 else 'No'}",
                    f"Jugador 2 registrado: {'Si' if reg_j2 else 'No'}",
                    f"Mov pie izq J1/J2: {mov_izq_j1:.2f} / {mov_izq_j2:.2f}",
                    f"Mov pie der J1/J2: {mov_der_j1:.2f} / {mov_der_j2:.2f}",
                    f"Velocidad enviada J1/J2: {self._velocidad_j1:.2f} / {self._velocidad_j2:.2f}",
                ]
                y = 28
                for linea in lineas:
                    self._cv2.putText(
                        frame_debug,
                        linea,
                        (12, y),
                        self._cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (0, 255, 255),
                        2,
                        self._cv2.LINE_AA,
                    )
                    y += 26

            self._cv2.imshow(self._nombre_ventana_debug, frame_debug)
            self._cv2.waitKey(1)
            return True
        except Exception as exc:
            print(f"[Camera] Error en procesamiento de frame: {exc}")
            self._debug_pipeline.estado_camara = "ERROR"
            return False

    @staticmethod
    def _clamp(valor: float, minimo: float, maximo: float) -> float:
        return max(minimo, min(maximo, valor))

    @staticmethod
    def _promedio(valores: deque[float]) -> float:
        if not valores:
            return 0.0
        return sum(valores) / len(valores)

    def _movimiento_a_velocidad_patron(
        self,
        *,
        etiqueta: str,
        mov_izq: float,
        mov_der: float,
        ahora_s: float,
    ) -> float:
        """
        Detecta patron de carrera en sitio (skipping/brincos alternados).
        No depende de desplazamiento global, solo de alternancia + cadencia de pies.
        """
        p = self._parametros_carrera
        estado = self._estado_carrera.setdefault(
            etiqueta,
            EstadoDetectorCarrera(cadencias_hz=deque(maxlen=10), intervalos_s=deque(maxlen=10)),
        )

        # Filtra microvibraciones/jitter y ajustes de postura.
        izq = max(0.0, float(mov_izq) - p.altura_minima_movimiento_px)
        der = max(0.0, float(mov_der) - p.altura_minima_movimiento_px)
        total = izq + der
        if total <= 0.25:
            estado.confianza_patron = max(0.0, estado.confianza_patron - 0.08)
            return 0.0

        # Dominancia de pie para detectar alternancia real.
        diff = izq - der
        dominante = 0
        if abs(diff) >= max(0.8, total * 0.18):
            dominante = 1 if diff > 0 else 2

        if dominante != 0 and dominante != estado.ultimo_pie_dominante:
            if estado.ultimo_paso_s <= 0.0:
                estado.ultimo_paso_s = ahora_s
                estado.ultimo_pie_dominante = dominante
                estado.confianza_patron = min(1.0, estado.confianza_patron + 0.10)
            else:
                dt = ahora_s - estado.ultimo_paso_s
                # Un paso valido exige alternancia + ventana temporal razonable.
                if dt >= p.tiempo_min_entre_pasos_s:
                    if dt <= p.tiempo_max_entre_pasos_s:
                        estado.cadencias_hz.append(1.0 / max(dt, 1e-6))
                        estado.intervalos_s.append(dt)
                    estado.ultimo_paso_s = ahora_s
                    estado.ultimo_pie_dominante = dominante
                    if dominante == 1:
                        estado.pasos_izq += 1
                    else:
                        estado.pasos_der += 1
                    estado.confianza_patron = min(1.0, estado.confianza_patron + 0.14)
        elif dominante == 0:
            estado.confianza_patron = max(0.0, estado.confianza_patron - 0.03)

        # Si se corta la secuencia de pasos, reduce confianza.
        if estado.ultimo_paso_s > 0.0 and (ahora_s - estado.ultimo_paso_s) > p.tiempo_max_entre_pasos_s:
            estado.confianza_patron = max(0.0, estado.confianza_patron - 0.18)

        # Requiere alternancia de ambos pies; un solo pie no debe mover al personaje.
        pasos_totales = max(1, estado.pasos_izq + estado.pasos_der)
        balance_pies = min(estado.pasos_izq, estado.pasos_der) / pasos_totales

        cadencia_hz = self._promedio(estado.cadencias_hz)
        cadencia_norm = self._clamp((cadencia_hz - 1.4) / (4.6 - 1.4), 0.0, 1.0)
        amplitud_norm = self._clamp(total / (p.altura_minima_movimiento_px * 4.0), 0.0, 1.0)

        # Regularidad de zancadas: penaliza intervalos demasiado irregulares.
        if len(estado.intervalos_s) >= 3:
            media_dt = self._promedio(estado.intervalos_s)
            var = sum((dt - media_dt) ** 2 for dt in estado.intervalos_s) / len(estado.intervalos_s)
            std = var**0.5
            regularidad = self._clamp(1.0 - (std / max(media_dt, 1e-6)), 0.0, 1.0)
        else:
            regularidad = 0.35

        velocidad_base = (0.45 * cadencia_norm) + (0.35 * amplitud_norm) + (0.20 * regularidad)
        velocidad = velocidad_base * balance_pies * estado.confianza_patron * p.sensibilidad
        return self._clamp(velocidad, 0.0, p.velocidad_max)

    def _inicializar_camara(self) -> bool:
        try:
            import cv2

            from .deteccion_pies import SuavizadorPoseVisual, crear_pose_landmarker, detectar_jugadores, dibujar_jugadores
            from .fase2_deteccion_pies import (
                FACTOR_SUAVIZADO_COORDENADAS,
                _crear_medidor_movimiento,
                _crear_tracker,
            )
        except Exception as exc:
            print(f"[Camera] ERROR importando pipeline original: {exc}")
            return False

        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            print("ERROR: Camera could not be opened")
            try:
                cap.release()
            except Exception:
                pass
            return False

        try:
            landmarker = crear_pose_landmarker(max_poses=4)
        except Exception as exc:
            print(f"[Camera] ERROR inicializando MediaPipe: {exc}")
            try:
                cap.release()
                cv2.destroyAllWindows()
            except Exception:
                pass
            return False

        self._cv2 = cv2
        self._captura = cap
        self._landmarker = landmarker
        self._detectar_jugadores_fn = detectar_jugadores
        self._dibujar_jugadores_fn = dibujar_jugadores
        self._tracker = _crear_tracker()
        self._medidor = _crear_medidor_movimiento()
        self._suavizador_pose = SuavizadorPoseVisual(factor_suavizado=FACTOR_SUAVIZADO_COORDENADAS)

        self._velocidad_j1 = 0.0
        self._velocidad_j2 = 0.0
        self._ultimo_timestamp_ms = 0
        self._contador_frames_camara = 0
        self._estado_carrera = {
            "Jugador 1": EstadoDetectorCarrera(cadencias_hz=deque(maxlen=10), intervalos_s=deque(maxlen=10)),
            "Jugador 2": EstadoDetectorCarrera(cadencias_hz=deque(maxlen=10), intervalos_s=deque(maxlen=10)),
        }
        self._debug_pipeline = DebugPipelineCamara(estado_camara="OK")
        print("Camera initialized")
        return True

    def _liberar_camara(self) -> None:
        if self._captura is not None:
            try:
                self._captura.release()
                print("Camera disconnected")
            except Exception:
                pass
        if self._landmarker is not None:
            try:
                self._landmarker.close()
            except Exception:
                pass
        if self._cv2 is not None:
            try:
                self._cv2.destroyAllWindows()
            except Exception:
                pass

        self._captura = None
        self._landmarker = None
        self._detectar_jugadores_fn = None
        self._dibujar_jugadores_fn = None
        self._suavizador_pose = None
        self._tracker = None
        self._medidor = None
        self._cv2 = None

    def _slot_registrado(self, etiqueta: str) -> bool:
        if self._tracker is None:
            return False
        slots = getattr(self._tracker, "_slots", [])
        for slot in slots:
            if getattr(slot, "etiqueta", "") == etiqueta:
                return bool(getattr(slot, "registrado", False))
        return False
