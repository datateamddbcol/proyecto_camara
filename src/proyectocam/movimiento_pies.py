from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import time


@dataclass
class MovimientoPies:
    pie_izquierdo: float
    pie_derecho: float
    total: float


@dataclass
class MovimientoPiesComparado:
    bruto: MovimientoPies
    filtrado: MovimientoPies
    suavizado: MovimientoPies


@dataclass
class _EstadoJugador:
    pie_izquierdo_previo_suavizado: tuple[float, float] | None = None
    pie_derecho_previo_suavizado: tuple[float, float] | None = None
    historial_filtrado_izq: deque[float] | None = None
    historial_filtrado_der: deque[float] | None = None
    estado_pie_izq: "_EstadoPiePatron" | None = None
    estado_pie_der: "_EstadoPiePatron" | None = None
    ultimo_pie_paso: str | None = None
    ultimo_paso_s: float = 0.0
    cadencias_registradas: deque[float] | None = None
    velocidad_suavizada: float = 0.0
    ultimo_update_s: float = 0.0


@dataclass
class _EstadoPiePatron:
    y_previo: float | None = None
    baseline_y: float | None = None
    levantado: bool = False
    altura_actual: float = 0.0
    altura_filtrada: float = 0.0
    altura_pico: float = 0.0


class MedidorMovimientoPies:
    def __init__(
        self,
        umbral_minimo_px: float = 2.8,
        factor_suavizado: float = 0.30,
        ventana_movil_frames: int = 6,
        altura_minima_levantada_px: float = 8.0,
        altura_umbral_paso_px: float = 6.0,
        altura_umbral_reposo_px: float = 2.5,
        tiempo_min_entre_pasos_s: float = 0.15,
        tiempo_max_entre_pasos_s: float = 0.75,
        sensibilidad_cadencia: float = 0.8,
        velocidad_maxima: float = 1.0,
        factor_suavizado_velocidad: float = 0.25,
    ) -> None:
        if factor_suavizado <= 0 or factor_suavizado > 1:
            raise ValueError("factor_suavizado debe estar en el rango (0, 1].")
        if umbral_minimo_px < 0:
            raise ValueError("umbral_minimo_px no puede ser negativo.")
        if ventana_movil_frames < 1:
            raise ValueError("ventana_movil_frames debe ser mayor o igual a 1.")
        if altura_minima_levantada_px <= 0:
            raise ValueError("altura_minima_levantada_px debe ser mayor que 0.")
        if altura_umbral_paso_px <= 0:
            raise ValueError("altura_umbral_paso_px debe ser mayor que 0.")
        if altura_umbral_reposo_px < 0:
            raise ValueError("altura_umbral_reposo_px no puede ser negativa.")
        if altura_umbral_reposo_px >= altura_umbral_paso_px:
            raise ValueError("altura_umbral_reposo_px debe ser menor que altura_umbral_paso_px.")
        if tiempo_min_entre_pasos_s <= 0:
            raise ValueError("tiempo_min_entre_pasos_s debe ser mayor que 0.")
        if tiempo_max_entre_pasos_s <= tiempo_min_entre_pasos_s:
            raise ValueError("tiempo_max_entre_pasos_s debe ser mayor que tiempo_min_entre_pasos_s.")
        if sensibilidad_cadencia <= 0:
            raise ValueError("sensibilidad_cadencia debe ser mayor que 0.")
        if velocidad_maxima <= 0:
            raise ValueError("velocidad_maxima debe ser mayor que 0.")
        if factor_suavizado_velocidad <= 0 or factor_suavizado_velocidad > 1:
            raise ValueError("factor_suavizado_velocidad debe estar en el rango (0, 1].")

        self.umbral_minimo_px = umbral_minimo_px
        self.factor_suavizado = factor_suavizado
        self.ventana_movil_frames = ventana_movil_frames
        self.altura_minima_levantada_px = altura_minima_levantada_px
        self.altura_umbral_paso_px = altura_umbral_paso_px
        self.altura_umbral_reposo_px = altura_umbral_reposo_px
        self.tiempo_min_entre_pasos_s = tiempo_min_entre_pasos_s
        self.tiempo_max_entre_pasos_s = tiempo_max_entre_pasos_s
        self.sensibilidad_cadencia = sensibilidad_cadencia
        self.velocidad_maxima = velocidad_maxima
        self.factor_suavizado_velocidad = factor_suavizado_velocidad

        self._factor_baseline_y_apoyado = 0.015
        self._umbral_vel_vertical_px_min = 0.75
        self._cadencia_hz_min = 1.2
        self._cadencia_hz_max = 4.8
        # Respuesta de velocidad: arranque inmediato suave, aceleracion progresiva y frenado rapido.
        self._velocidad_inicial_paso = self._clamp(self.velocidad_maxima * 0.16, 0.08, self.velocidad_maxima)
        self._aceleracion_max_por_s = self.velocidad_maxima * 2.6
        self._desaceleracion_max_por_s = self.velocidad_maxima / 1.2
        self._estado_por_jugador: dict[str, _EstadoJugador] = {}

    def sincronizar_jugadores_visibles(self, etiquetas_visibles: set[str]) -> None:
        for etiqueta in list(self._estado_por_jugador.keys()):
            if etiqueta not in etiquetas_visibles:
                del self._estado_por_jugador[etiqueta]

    def actualizar(
        self,
        etiqueta_jugador: str,
        puntos_pie: dict[str, tuple[int, int]],
    ) -> MovimientoPiesComparado:
        ahora_s = time.perf_counter()
        estado = self._estado_por_jugador.setdefault(
            etiqueta_jugador,
            _EstadoJugador(
                historial_filtrado_izq=deque(maxlen=self.ventana_movil_frames),
                historial_filtrado_der=deque(maxlen=self.ventana_movil_frames),
                estado_pie_izq=_EstadoPiePatron(),
                estado_pie_der=_EstadoPiePatron(),
                cadencias_registradas=deque(maxlen=10),
            ),
        )

        pie_izq_actual = self._posicion_pie_izquierdo(puntos_pie)
        pie_der_actual = self._posicion_pie_derecho(puntos_pie)

        pie_izq_actual_suavizado = self._suavizar(estado.pie_izquierdo_previo_suavizado, pie_izq_actual)
        pie_der_actual_suavizado = self._suavizar(estado.pie_derecho_previo_suavizado, pie_der_actual)

        mov_izq_bruto, mov_izq_filtrado, paso_izq, altura_paso_izq = self._procesar_estado_pie(
            estado.estado_pie_izq,
            pie_izq_actual_suavizado,
            etiqueta_pie="IZQ",
        )
        mov_der_bruto, mov_der_filtrado, paso_der, altura_paso_der = self._procesar_estado_pie(
            estado.estado_pie_der,
            pie_der_actual_suavizado,
            etiqueta_pie="DER",
        )

        estado.historial_filtrado_izq.append(mov_izq_filtrado)
        estado.historial_filtrado_der.append(mov_der_filtrado)
        mov_izq_filtrado_prom = self._promedio(estado.historial_filtrado_izq)
        mov_der_filtrado_prom = self._promedio(estado.historial_filtrado_der)

        self._registrar_paso_si_valido(
            estado=estado,
            pie_izq=paso_izq,
            pie_der=paso_der,
            altura_evento_izq=altura_paso_izq,
            altura_evento_der=altura_paso_der,
            ahora_s=ahora_s,
        )
        hay_movimiento_actual = (mov_izq_filtrado_prom + mov_der_filtrado_prom) > 0.0
        intensidad_total = self._calcular_intensidad_carrera(
            estado=estado,
            ahora_s=ahora_s,
            hay_movimiento_actual=hay_movimiento_actual,
        )

        estado.pie_izquierdo_previo_suavizado = pie_izq_actual_suavizado
        estado.pie_derecho_previo_suavizado = pie_der_actual_suavizado

        bruto = MovimientoPies(
            pie_izquierdo=mov_izq_bruto,
            pie_derecho=mov_der_bruto,
            total=mov_izq_bruto + mov_der_bruto,
        )
        filtrado = MovimientoPies(
            pie_izquierdo=mov_izq_filtrado_prom,
            pie_derecho=mov_der_filtrado_prom,
            total=mov_izq_filtrado_prom + mov_der_filtrado_prom,
        )
        suavizado = MovimientoPies(
            pie_izquierdo=mov_izq_filtrado_prom,
            pie_derecho=mov_der_filtrado_prom,
            total=intensidad_total,
        )
        intensidad_pie_izq = mov_izq_filtrado_prom
        intensidad_pie_der = mov_der_filtrado_prom
        print(
            f"[MOVIMIENTO] "
            f"Izq={intensidad_pie_izq:.2f} "
            f"Der={intensidad_pie_der:.2f} "
            f"Total={intensidad_total:.2f}"
        )

        return MovimientoPiesComparado(bruto=bruto, filtrado=filtrado, suavizado=suavizado)

    def _suavizar(
        self,
        punto_previo_suavizado: tuple[float, float] | None,
        punto_actual: tuple[float, float] | None,
    ) -> tuple[float, float] | None:
        if punto_actual is None:
            return None
        if punto_previo_suavizado is None:
            return punto_actual

        x = self.factor_suavizado * punto_actual[0] + (1 - self.factor_suavizado) * punto_previo_suavizado[0]
        y = self.factor_suavizado * punto_actual[1] + (1 - self.factor_suavizado) * punto_previo_suavizado[1]
        return x, y

    def _aplicar_umbral(self, distancia: float) -> float:
        if distancia < self.umbral_minimo_px:
            return 0.0
        return distancia

    @staticmethod
    def _promedio(valores: deque[float]) -> float:
        if not valores:
            return 0.0
        return sum(valores) / len(valores)

    @staticmethod
    def _clamp(valor: float, minimo: float, maximo: float) -> float:
        return max(minimo, min(maximo, valor))

    def _procesar_estado_pie(
        self,
        estado_pie: _EstadoPiePatron | None,
        punto_actual: tuple[float, float] | None,
        etiqueta_pie: str = "?",
    ) -> tuple[float, float, bool, float]:
        etiqueta_log = f"[PIE {etiqueta_pie}]"

        if estado_pie is None:
            print(
                f"{etiqueta_log}\n"
                f"baseline=None\n"
                f"y=None\n"
                f"lift={0.0:.2f}\n"
                f"dy={0.0:.2f}\n"
                f"en_subida=False\n"
                f"evento=False"
            )
            return 0.0, 0.0, False, 0.0

        if punto_actual is None:
            estado_pie.y_previo = None
            estado_pie.levantado = False
            estado_pie.altura_actual = 0.0
            estado_pie.altura_pico = 0.0
            estado_pie.altura_filtrada *= 0.65
            lift_filtrado = self._aplicar_umbral(estado_pie.altura_filtrada)
            baseline_txt = f"{estado_pie.baseline_y:.2f}" if estado_pie.baseline_y is not None else "None"
            print(
                f"{etiqueta_log}\n"
                f"baseline={baseline_txt}\n"
                f"y=None\n"
                f"lift={lift_filtrado:.2f}\n"
                f"dy={0.0:.2f}\n"
                f"en_subida={estado_pie.levantado}\n"
                f"evento=False"
            )
            return 0.0, lift_filtrado, False, 0.0

        y = float(punto_actual[1])
        if estado_pie.baseline_y is None:
            estado_pie.baseline_y = y

        dy = 0.0 if estado_pie.y_previo is None else (y - estado_pie.y_previo)
        estado_pie.y_previo = y

        if not estado_pie.levantado:
            estado_pie.baseline_y = (
                (1.0 - self._factor_baseline_y_apoyado) * estado_pie.baseline_y
                + self._factor_baseline_y_apoyado * y
            )

        lift_bruto = max(0.0, estado_pie.baseline_y - y)
        estado_pie.altura_filtrada = (
            (1.0 - self.factor_suavizado) * estado_pie.altura_filtrada
            + self.factor_suavizado * lift_bruto
        )
        lift_filtrado = self._aplicar_umbral(estado_pie.altura_filtrada)
        estado_pie.altura_actual = lift_filtrado

        paso_detectado = False
        altura_evento = 0.0
        umbral_subida = max(self.altura_umbral_paso_px, self.altura_umbral_reposo_px + 0.5)

        if not estado_pie.levantado:
            condicion_subida_dy = dy < -self._umbral_vel_vertical_px_min
            condicion_subida_lift = lift_filtrado > umbral_subida
            if condicion_subida_dy and condicion_subida_lift:
                estado_pie.levantado = True
                estado_pie.altura_pico = lift_filtrado
                print(f"{etiqueta_log} ENTRA SUBIDA")
            elif etiqueta_pie == "DER":
                print(
                    f"{etiqueta_log} NO_ENTRA_SUBIDA "
                    f"dy={dy:.2f}<{ -self._umbral_vel_vertical_px_min:.2f}?={condicion_subida_dy} "
                    f"lift={lift_filtrado:.2f}>{umbral_subida:.2f}?={condicion_subida_lift}"
                )
        else:
            estado_pie.altura_pico = max(estado_pie.altura_pico, lift_filtrado)
            condicion_cierre_dy = dy > self._umbral_vel_vertical_px_min
            if condicion_cierre_dy:
                print(f"{etiqueta_log} CIERRA SUBIDA")
                if estado_pie.altura_pico >= self.altura_minima_levantada_px:
                    paso_detectado = True
                    altura_evento = estado_pie.altura_pico
                    print(f"{etiqueta_log} EVENTO PASO")
                else:
                    print("[PASO RECHAZADO] altura insuficiente")
                estado_pie.levantado = False
                estado_pie.altura_pico = 0.0
            elif etiqueta_pie == "DER":
                print(
                    f"{etiqueta_log} NO_CIERRA_SUBIDA "
                    f"dy={dy:.2f}>{self._umbral_vel_vertical_px_min:.2f}?={condicion_cierre_dy} "
                    f"pico={estado_pie.altura_pico:.2f} min_paso={self.altura_minima_levantada_px:.2f}"
                )

        baseline_txt = f"{estado_pie.baseline_y:.2f}" if estado_pie.baseline_y is not None else "None"
        print(
            f"{etiqueta_log}\n"
            f"baseline={baseline_txt}\n"
            f"y={y:.2f}\n"
            f"lift={lift_filtrado:.2f}\n"
            f"dy={dy:.2f}\n"
            f"en_subida={estado_pie.levantado}\n"
            f"evento={paso_detectado}"
        )
        return lift_bruto, lift_filtrado, paso_detectado, altura_evento

    def _registrar_paso_si_valido(
        self,
        *,
        estado: _EstadoJugador,
        pie_izq: bool,
        pie_der: bool,
        altura_evento_izq: float,
        altura_evento_der: float,
        ahora_s: float,
    ) -> None:
        print(
            f"[REGISTRO] candidatos "
            f"izq={pie_izq}({altura_evento_izq:.2f}) "
            f"der={pie_der}({altura_evento_der:.2f}) "
            f"ultimo={estado.ultimo_pie_paso} "
            f"t_ultimo={estado.ultimo_paso_s:.6f}"
        )

        # Eventos simultaneos son ambiguos para alternancia estricta.
        if pie_izq and pie_der:
            print("[PASO RECHAZADO] simultaneo izq+der")
            return

        pie_evento: str | None = None
        if pie_izq:
            pie_evento = "izq"
        elif pie_der:
            pie_evento = "der"
        if pie_evento is None:
            return
        altura_evento = altura_evento_izq if pie_evento == "izq" else altura_evento_der

        if estado.ultimo_pie_paso is None or estado.ultimo_paso_s <= 0.0:
            print(f"[REGISTRO] primer evento pie={pie_evento}")
            estado.ultimo_pie_paso = pie_evento
            estado.ultimo_paso_s = ahora_s
            return

        # Debe alternar estricto: izq->der->izq->der...
        if pie_evento == estado.ultimo_pie_paso:
            print(
                f"[PASO RECHAZADO] mismo pie "
                f"evento={pie_evento} "
                f"ultimo={estado.ultimo_pie_paso}"
            )
            return

        intervalo = ahora_s - estado.ultimo_paso_s
        if intervalo < self.tiempo_min_entre_pasos_s:
            print(
                f"[PASO RECHAZADO] intervalo corto "
                f"evento={pie_evento} dt={intervalo:.3f} "
                f"min={self.tiempo_min_entre_pasos_s:.3f}"
            )
            return

        if intervalo > self.tiempo_max_entre_pasos_s:
            print(
                f"[PASO RECHAZADO] intervalo largo "
                f"evento={pie_evento} dt={intervalo:.3f} "
                f"max={self.tiempo_max_entre_pasos_s:.3f}"
            )
            if estado.cadencias_registradas is not None:
                estado.cadencias_registradas.clear()
            estado.ultimo_pie_paso = pie_evento
            estado.ultimo_paso_s = ahora_s
            return

        cadencia = 1.0 / max(intervalo, 1e-6)
        print(f"[PASO] Pie={pie_evento} Altura={altura_evento:.2f}")
        print(f"[CADENCIA] {cadencia:.2f}")
        if estado.cadencias_registradas is not None:
            estado.cadencias_registradas.append(cadencia)
        estado.ultimo_pie_paso = pie_evento
        estado.ultimo_paso_s = ahora_s

    def _calcular_intensidad_carrera(
        self,
        *,
        estado: _EstadoJugador,
        ahora_s: float,
        hay_movimiento_actual: bool,
    ) -> float:
        dt_frame = 1.0 / 60.0
        if estado.ultimo_update_s > 0.0:
            dt_frame = self._clamp(ahora_s - estado.ultimo_update_s, 1e-3, 0.25)
        estado.ultimo_update_s = ahora_s

        cadencia_hz = 0.0
        regularidad = 1.0
        balance = 1.0
        amplitud_norm = 0.0
        velocidad_objetivo = 0.0

        if estado.cadencias_registradas is None:
            print(
                f"[INTENSIDAD] "
                f"cadencia={cadencia_hz:.2f} "
                f"regularidad={regularidad:.2f} "
                f"balance={balance:.2f} "
                f"amplitud={amplitud_norm:.2f} "
                f"resultado={0.0:.2f}"
            )
            return 0.0

        # Si el detector ya no reporta movimiento en este frame,
        # corta la intensidad inmediatamente y delega el frenado temporal
        # al sistema de fisica del juego.
        if not hay_movimiento_actual:
            estado.velocidad_suavizada = 0.0
            print(
                f"[INTENSIDAD] "
                f"cadencia={cadencia_hz:.2f} "
                f"regularidad={regularidad:.2f} "
                f"balance={balance:.2f} "
                f"amplitud={amplitud_norm:.2f} "
                f"resultado={estado.velocidad_suavizada:.2f}"
            )
            return estado.velocidad_suavizada

        ventana_paso_reciente_s = min(self.tiempo_max_entre_pasos_s, 0.35)
        paso_reciente = (
            estado.ultimo_paso_s > 0.0
            and (ahora_s - estado.ultimo_paso_s) <= ventana_paso_reciente_s
        )

        # Primer paso: arranque inmediato con una velocidad base.
        if paso_reciente and not estado.cadencias_registradas:
            velocidad_objetivo = self._velocidad_inicial_paso
        elif paso_reciente and estado.cadencias_registradas:
            cadencia_hz = self._promedio(estado.cadencias_registradas)
            if len(estado.cadencias_registradas) >= 2:
                media_cadencia = cadencia_hz
                var = (
                    sum((cad - media_cadencia) ** 2 for cad in estado.cadencias_registradas)
                    / len(estado.cadencias_registradas)
                )
                std = var**0.5
                regularidad = self._clamp(1.0 - (std / max(media_cadencia, 1e-6)), 0.0, 1.0)
            cadencia_norm = self._clamp(
                (cadencia_hz - self._cadencia_hz_min) / (self._cadencia_hz_max - self._cadencia_hz_min),
                0.0,
                1.0,
            )
            velocidad_objetivo = self._clamp(
                cadencia_norm * self.sensibilidad_cadencia,
                0.0,
                self.velocidad_maxima,
            )
            velocidad_objetivo = max(velocidad_objetivo, self._velocidad_inicial_paso)

        # Subida progresiva (sin saltos bruscos) con limite de aceleracion.
        if velocidad_objetivo > estado.velocidad_suavizada:
            # Si aun no hay cadencia, prioriza arranque inmediato en el primer paso.
            if not estado.cadencias_registradas and paso_reciente:
                estado.velocidad_suavizada = max(estado.velocidad_suavizada, velocidad_objetivo)
            else:
                incremento_max = self._aceleracion_max_por_s * dt_frame
                estado.velocidad_suavizada = min(
                    velocidad_objetivo,
                    estado.velocidad_suavizada + incremento_max,
                )
        # Bajada rapida y estable: frena hasta detenerse aproximadamente en ~2s.
        elif velocidad_objetivo < estado.velocidad_suavizada:
            decremento_max = self._desaceleracion_max_por_s * dt_frame
            estado.velocidad_suavizada = max(
                velocidad_objetivo,
                estado.velocidad_suavizada - decremento_max,
            )

        if estado.velocidad_suavizada < 0.01:
            estado.velocidad_suavizada = 0.0
        print(
            f"[INTENSIDAD] "
            f"cadencia={cadencia_hz:.2f} "
            f"regularidad={regularidad:.2f} "
            f"balance={balance:.2f} "
            f"amplitud={amplitud_norm:.2f} "
            f"resultado={estado.velocidad_suavizada:.2f}"
        )
        return estado.velocidad_suavizada

    def _posicion_pie_izquierdo(
        self,
        puntos_pie: dict[str, tuple[int, int]],
    ) -> tuple[float, float] | None:
        puntos_validos = [
            puntos_pie.get("Tobillo izquierdo"),
            puntos_pie.get("Talon izquierdo"),
            puntos_pie.get("Indice pie izquierdo"),
        ]
        return self._promedio_puntos(puntos_validos)

    def _posicion_pie_derecho(
        self,
        puntos_pie: dict[str, tuple[int, int]],
    ) -> tuple[float, float] | None:
        puntos_validos = [
            puntos_pie.get("Tobillo derecho"),
            puntos_pie.get("Talon derecho"),
            puntos_pie.get("Indice pie derecho"),
        ]
        return self._promedio_puntos(puntos_validos)

    @staticmethod
    def _promedio_puntos(
        puntos: list[tuple[int, int] | None],
    ) -> tuple[float, float] | None:
        puntos_presentes = [punto for punto in puntos if punto is not None]
        if len(puntos_presentes) < 2:
            # Requiere al menos 2 landmarks de pie para evitar ruido por detecciones aisladas.
            return None

        x = sum(punto[0] for punto in puntos_presentes) / len(puntos_presentes)
        y = sum(punto[1] for punto in puntos_presentes) / len(puntos_presentes)
        return x, y
 