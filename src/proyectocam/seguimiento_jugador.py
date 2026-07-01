from dataclasses import dataclass

from .deteccion_pies import JugadorDetectado


@dataclass
class EstadoJugador:
    descripcion: str
    activo: bool


@dataclass
class ResultadoSeguimiento:
    jugadores_activos: list[tuple[str, JugadorDetectado]]
    estados: dict[str, EstadoJugador]
    registro_bloqueado: bool


@dataclass
class _SlotJugador:
    etiqueta: str
    registrado: bool = False
    identidad_bloqueada: bool = False
    centro: tuple[int, int] | None = None
    velocidad: tuple[float, float] = (0.0, 0.0)
    tamano_ref: float = 0.0
    frames_perdidos: int = 0
    estado: str = "SIN_REGISTRO"
    jugador_actual: JugadorDetectado | None = None


class SeguimientoBatallaDosJugadores:
    """Tracking persistente para maximo dos jugadores sin intercambio de identidad."""

    def __init__(
        self,
        frames_perdida_temporal: int = 90,
        frames_retenidos_sin_deteccion: int = 6,
        frames_confirmacion_registro: int = 6,
        distancia_max_candidato_registro_px: float = 150.0,
        separacion_min_registro_j2_px: float = 120.0,
        distancia_max_asociacion_px: float = 220.0,
        tamano_peso_costo: float = 80.0,
        max_diferencia_tamano_ratio: float = 0.60,
        umbral_ambiguedad_costo: float = 28.0,
        distancia_cruce_px: float = 120.0,
        umbral_reutilizacion_identidad: float = 0.45,
    ) -> None:
        self.frames_perdida_temporal = frames_perdida_temporal
        self.frames_retenidos_sin_deteccion = max(0, int(frames_retenidos_sin_deteccion))
        self.frames_confirmacion_registro = frames_confirmacion_registro
        self.distancia_max_candidato_registro_px = distancia_max_candidato_registro_px
        self.separacion_min_registro_j2_px = separacion_min_registro_j2_px
        self.distancia_max_asociacion_px = distancia_max_asociacion_px
        self.tamano_peso_costo = tamano_peso_costo
        self.max_diferencia_tamano_ratio = max_diferencia_tamano_ratio
        self.umbral_ambiguedad_costo = umbral_ambiguedad_costo
        self.distancia_cruce_px = distancia_cruce_px
        self.umbral_reutilizacion_identidad = umbral_reutilizacion_identidad

        self._slots: list[_SlotJugador] = [
            _SlotJugador(etiqueta="Jugador 1"),
            _SlotJugador(etiqueta="Jugador 2"),
        ]
        self.registro_bloqueado = False

        self._candidato_registro: JugadorDetectado | None = None
        self._frames_candidato_registro = 0

    def reset(self) -> None:
        self._slots = [
            _SlotJugador(etiqueta="Jugador 1"),
            _SlotJugador(etiqueta="Jugador 2"),
        ]
        self.registro_bloqueado = False
        self._candidato_registro = None
        self._frames_candidato_registro = 0

    def actualizar(self, detecciones: list[JugadorDetectado]) -> ResultadoSeguimiento:
        detecciones_ordenadas = list(detecciones)
        detecciones_ordenadas.sort(key=lambda d: d.tamano_aprox, reverse=True)

        # 1) Prioriza recuperar identidades ya registradas antes de abrir registros nuevos.
        detecciones_restantes = self._actualizar_slots_registrados(detecciones_ordenadas)

        # 2) Registro secuencial: primero Jugador 1, luego Jugador 2.
        if not self.registro_bloqueado:
            detecciones_restantes = self._registrar_jugadores(detecciones_restantes)
            self.registro_bloqueado = all(slot.registrado for slot in self._slots)
            if self.registro_bloqueado:
                # A partir de aqui las identidades quedan fijas hasta reset().
                for slot in self._slots:
                    slot.identidad_bloqueada = True

        jugadores_activos: list[tuple[str, JugadorDetectado]] = []
        estados: dict[str, EstadoJugador] = {}
        for slot in self._slots:
            activo = slot.jugador_actual is not None
            if activo and slot.jugador_actual is not None:
                jugadores_activos.append((slot.etiqueta, slot.jugador_actual))
            estados[slot.etiqueta] = EstadoJugador(descripcion=slot.estado, activo=activo)

        return ResultadoSeguimiento(
            jugadores_activos=jugadores_activos,
            estados=estados,
            registro_bloqueado=self.registro_bloqueado,
        )

    def _registrar_jugadores(self, detecciones: list[JugadorDetectado]) -> list[JugadorDetectado]:
        restantes = list(detecciones)

        # Si hay una identidad registrada perdida, no abrir nuevos registros todavia.
        if any(slot.registrado and slot.jugador_actual is None for slot in self._slots):
            return restantes

        indice_slot = self._indice_siguiente_slot_sin_registro()
        if indice_slot is None:
            return restantes

        deteccion = self._seleccionar_candidato_registro(indice_slot, restantes)
        if deteccion is None:
            self._candidato_registro = None
            self._frames_candidato_registro = 0
            self._slots[indice_slot].estado = "Esperando registro estable"
            return restantes

        if self._candidato_registro is None:
            self._candidato_registro = deteccion
            self._frames_candidato_registro = 1
        else:
            if _distancia(self._candidato_registro.centro, deteccion.centro) <= self.distancia_max_candidato_registro_px:
                self._candidato_registro = deteccion
                self._frames_candidato_registro += 1
            else:
                self._candidato_registro = deteccion
                self._frames_candidato_registro = 1

        slot = self._slots[indice_slot]
        slot.estado = f"Confirmando registro ({self._frames_candidato_registro}/{self.frames_confirmacion_registro})"
        if self._frames_candidato_registro >= self.frames_confirmacion_registro and self._candidato_registro is not None:
            slot.registrado = True
            slot.identidad_bloqueada = False
            slot.centro = self._candidato_registro.centro
            slot.tamano_ref = self._candidato_registro.tamano_aprox
            slot.jugador_actual = self._candidato_registro
            slot.frames_perdidos = 0
            slot.estado = "ACTIVO (registrado)"

            score_sim = self._similitud_max_con_slots_registrados(
                self._candidato_registro,
                excluir_etiqueta=slot.etiqueta,
            )
            print(
                f"[ReID] NUEVA_IDENTIDAD slot={slot.etiqueta} "
                f"score={score_sim:.3f}"
            )

            self._candidato_registro = None
            self._frames_candidato_registro = 0

        return restantes

    def _indice_siguiente_slot_sin_registro(self) -> int | None:
        for i, slot in enumerate(self._slots):
            if not slot.registrado:
                return i
        return None

    def _seleccionar_candidato_registro(
        self,
        indice_slot: int,
        detecciones: list[JugadorDetectado],
    ) -> JugadorDetectado | None:
        if not detecciones:
            return None
        if indice_slot == 0:
            return detecciones[0]

        # Para registrar Jugador 2 exige separacion espacial con Jugador 1.
        slot_j1 = self._slots[0]
        if slot_j1.centro is None:
            return None
        for deteccion in detecciones:
            if _distancia(deteccion.centro, slot_j1.centro) >= self.separacion_min_registro_j2_px:
                return deteccion
        return None

    def _actualizar_slots_registrados(self, detecciones: list[JugadorDetectado]) -> list[JugadorDetectado]:
        slots_registrados = [slot for slot in self._slots if slot.registrado]
        if not slots_registrados:
            return list(detecciones)

        # Siempre intenta reasociar slots registrados, incluso si llevan muchos frames perdidos.
        # Esto permite recuperar identidad original inmediatamente al reaparecer.
        asignaciones = self._resolver_asignaciones(slots_registrados, detecciones)
        usados: set[int] = set()

        for slot in slots_registrados:
            deteccion = asignaciones.get(slot.etiqueta)
            if deteccion is not None:
                self._aplicar_deteccion(slot, deteccion)
                usados.add(id(deteccion))
            else:
                self._marcar_perdida(slot)

        return [det for det in detecciones if id(det) not in usados]

    def _resolver_asignaciones(
        self,
        slots: list[_SlotJugador],
        detecciones: list[JugadorDetectado],
    ) -> dict[str, JugadorDetectado]:
        if not slots:
            return {}
        if not detecciones:
            return {}

        if len(slots) == 1:
            mejor = self._mejor_deteccion_para_slot(slots[0], detecciones)
            return {slots[0].etiqueta: mejor} if mejor is not None else {}

        slot_a, slot_b = slots[0], slots[1]
        if len(detecciones) == 1:
            det = detecciones[0]
            costo_a = self._costo(slot_a, det)
            costo_b = self._costo(slot_b, det)
            if costo_a is None and costo_b is None:
                return {}
            if costo_b is None or (costo_a is not None and costo_a <= costo_b):
                return {slot_a.etiqueta: det}
            return {slot_b.etiqueta: det}

        det_0 = detecciones[0]
        det_1 = detecciones[1]

        costo_00 = self._costo(slot_a, det_0)
        costo_11 = self._costo(slot_b, det_1)
        costo_01 = self._costo(slot_a, det_1)
        costo_10 = self._costo(slot_b, det_0)

        total_directo = self._sumar_costos(costo_00, costo_11)
        total_cruzado = self._sumar_costos(costo_01, costo_10)

        # Si hay cruce ambiguo, no reasignar para evitar intercambio de identidad.
        if (
            total_directo is not None
            and total_cruzado is not None
            and abs(total_directo - total_cruzado) < self.umbral_ambiguedad_costo
            and _distancia(det_0.centro, det_1.centro) < self.distancia_cruce_px
        ):
            for slot in slots:
                slot.estado = "CRUCE AMBIGUO - identidad congelada"
            return {}

        if total_directo is None and total_cruzado is None:
            return {}
        if total_cruzado is None or (total_directo is not None and total_directo <= total_cruzado):
            asignaciones: dict[str, JugadorDetectado] = {}
            if costo_00 is not None:
                asignaciones[slot_a.etiqueta] = det_0
            if costo_11 is not None:
                asignaciones[slot_b.etiqueta] = det_1
            return asignaciones
        asignaciones = {}
        if costo_01 is not None:
            asignaciones[slot_a.etiqueta] = det_1
        if costo_10 is not None:
            asignaciones[slot_b.etiqueta] = det_0
        return asignaciones

    def _mejor_deteccion_para_slot(
        self,
        slot: _SlotJugador,
        detecciones: list[JugadorDetectado],
    ) -> JugadorDetectado | None:
        mejor_det: JugadorDetectado | None = None
        mejor_costo: float | None = None
        for det in detecciones:
            costo = self._costo(slot, det)
            if costo is None:
                continue
            if mejor_costo is None or costo < mejor_costo:
                mejor_costo = costo
                mejor_det = det
        return mejor_det

    def _costo(self, slot: _SlotJugador, deteccion: JugadorDetectado) -> float | None:
        score_reid = self._similitud_slot_deteccion(slot, deteccion)
        if slot.frames_perdidos > 0 and score_reid < self.umbral_reutilizacion_identidad:
            return None

        centro_ref = self._centro_predicho(slot)
        distancia = _distancia(centro_ref, deteccion.centro)
        if distancia > self._distancia_max_asociacion_slot(slot):
            return None

        if slot.tamano_ref <= 1.0:
            diferencia_tamano = 0.0
        else:
            diferencia_tamano = abs(deteccion.tamano_aprox - slot.tamano_ref) / slot.tamano_ref
            # Al perder temporalmente un jugador, relaja gradualmente la restriccion de escala
            # para facilitar la recuperacion cuando reaparece parcialmente.
            max_ratio_slot = self.max_diferencia_tamano_ratio + min(0.45, float(slot.frames_perdidos) * 0.04)
            if diferencia_tamano > max_ratio_slot:
                # Evita mezclar la identidad con personas de escala muy distinta.
                return None

        peso_distancia = max(0.35, 1.0 - float(slot.frames_perdidos) * 0.012)
        return distancia * peso_distancia + diferencia_tamano * self.tamano_peso_costo

    def _centro_predicho(self, slot: _SlotJugador) -> tuple[int, int]:
        if slot.centro is None:
            return 0, 0
        return (
            int(slot.centro[0] + slot.velocidad[0]),
            int(slot.centro[1] + slot.velocidad[1]),
        )

    def _aplicar_deteccion(self, slot: _SlotJugador, deteccion: JugadorDetectado) -> None:
        frames_perdidos_prev = slot.frames_perdidos
        score_reid = self._similitud_slot_deteccion(slot, deteccion)

        if slot.centro is None:
            slot.velocidad = (0.0, 0.0)
        else:
            nueva_vel_x = float(deteccion.centro[0] - slot.centro[0])
            nueva_vel_y = float(deteccion.centro[1] - slot.centro[1])
            # EMA de velocidad para mantener continuidad al cruzarse.
            slot.velocidad = (
                0.5 * nueva_vel_x + 0.5 * slot.velocidad[0],
                0.5 * nueva_vel_y + 0.5 * slot.velocidad[1],
            )

        slot.centro = deteccion.centro
        if slot.tamano_ref <= 1.0:
            slot.tamano_ref = deteccion.tamano_aprox
        else:
            slot.tamano_ref = 0.8 * slot.tamano_ref + 0.2 * deteccion.tamano_aprox
        slot.jugador_actual = deteccion
        slot.frames_perdidos = 0
        slot.estado = "ACTIVO"

        if frames_perdidos_prev > 0:
            print(
                f"[ReID] IDENTIDAD_REUTILIZADA slot={slot.etiqueta} "
                f"score={score_reid:.3f} "
                f"frames_perdidos={frames_perdidos_prev}"
            )

    def _marcar_perdida(self, slot: _SlotJugador) -> None:
        slot.frames_perdidos += 1

        # Mantiene la ultima pose durante pocos frames para amortiguar perdidas breves de landmarks.
        if slot.frames_perdidos > self.frames_retenidos_sin_deteccion:
            slot.jugador_actual = None

        # Mantiene continuidad espacial para facilitar recuperacion de identidad.
        if slot.centro is not None:
            slot.centro = self._centro_predicho(slot)
        slot.velocidad = (slot.velocidad[0] * 0.90, slot.velocidad[1] * 0.90)
        if slot.frames_perdidos <= self.frames_retenidos_sin_deteccion:
            slot.estado = (
                f"PERDIDO BREVE (manteniendo pose) "
                f"({slot.frames_perdidos}/{self.frames_retenidos_sin_deteccion})"
            )
        elif slot.frames_perdidos <= self.frames_perdida_temporal:
            slot.estado = f"PERDIDO TEMPORAL ({slot.frames_perdidos}/{self.frames_perdida_temporal})"
        else:
            slot.estado = "PERDIDO TEMPORAL PROLONGADO (identidad bloqueada)"

    def _distancia_max_asociacion_slot(self, slot: _SlotJugador) -> float:
        # Al perderse, amplia gradualmente la ventana de recuperacion sin liberar identidad.
        if slot.frames_perdidos <= 0:
            return self.distancia_max_asociacion_px
        margen_extra = min(700.0, float(slot.frames_perdidos) * 12.0)
        return self.distancia_max_asociacion_px + margen_extra

    def _similitud_slot_deteccion(self, slot: _SlotJugador, deteccion: JugadorDetectado) -> float:
        if slot.centro is None:
            return 0.0

        centro_ref = self._centro_predicho(slot)
        distancia = _distancia(centro_ref, deteccion.centro)
        dist_max = max(1.0, self._distancia_max_asociacion_slot(slot))
        sim_dist = self._clamp01(1.0 - (distancia / dist_max))

        if slot.tamano_ref <= 1.0:
            sim_tamano = 1.0
        else:
            diferencia_tamano = abs(deteccion.tamano_aprox - slot.tamano_ref) / slot.tamano_ref
            max_ratio_slot = self.max_diferencia_tamano_ratio + min(0.45, float(slot.frames_perdidos) * 0.04)
            sim_tamano = self._clamp01(1.0 - (diferencia_tamano / max(1e-6, max_ratio_slot)))

        peso_dist = max(0.35, 1.0 - float(slot.frames_perdidos) * 0.012)
        peso_tam = 1.0 - peso_dist
        return self._clamp01(sim_dist * peso_dist + sim_tamano * peso_tam)

    def _similitud_max_con_slots_registrados(
        self,
        deteccion: JugadorDetectado,
        excluir_etiqueta: str | None = None,
    ) -> float:
        mejores: list[float] = []
        for slot in self._slots:
            if not slot.registrado:
                continue
            if excluir_etiqueta is not None and slot.etiqueta == excluir_etiqueta:
                continue
            if slot.centro is None:
                continue
            mejores.append(self._similitud_slot_deteccion(slot, deteccion))
        if not mejores:
            return 0.0
        return max(mejores)

    @staticmethod
    def _clamp01(valor: float) -> float:
        return max(0.0, min(1.0, valor))

    @staticmethod
    def _sumar_costos(a: float | None, b: float | None) -> float | None:
        if a is None and b is None:
            return None
        return (a or 0.0) + (b or 0.0)


def _distancia(a: tuple[int, int], b: tuple[int, int]) -> float:
    dx = float(b[0] - a[0])
    dy = float(b[1] - a[1])
    return (dx * dx + dy * dy) ** 0.5
