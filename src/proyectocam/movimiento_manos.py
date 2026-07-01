from dataclasses import dataclass
from math import hypot


@dataclass
class MovimientoManos:
    mano_izquierda: float
    mano_derecha: float
    total: float


@dataclass
class MovimientoManosComparado:
    bruto: MovimientoManos
    filtrado: MovimientoManos


@dataclass
class _EstadoJugador:
    mano_izquierda_previa_bruta: tuple[int, int] | None = None
    mano_derecha_previa_bruta: tuple[int, int] | None = None
    mano_izquierda_previa_suavizada: tuple[float, float] | None = None
    mano_derecha_previa_suavizada: tuple[float, float] | None = None


class MedidorMovimientoManos:
    def __init__(
        self,
        umbral_minimo_px: float = 3.0,
        factor_suavizado: float = 0.35,
    ) -> None:
        if factor_suavizado <= 0 or factor_suavizado > 1:
            raise ValueError("factor_suavizado debe estar en el rango (0, 1].")
        if umbral_minimo_px < 0:
            raise ValueError("umbral_minimo_px no puede ser negativo.")

        self.umbral_minimo_px = umbral_minimo_px
        self.factor_suavizado = factor_suavizado
        self._estado_por_jugador: dict[str, _EstadoJugador] = {}

    def sincronizar_jugadores_visibles(self, etiquetas_visibles: set[str]) -> None:
        # Si un jugador sale completamente del encuadre, se limpia su estado.
        for etiqueta in list(self._estado_por_jugador.keys()):
            if etiqueta not in etiquetas_visibles:
                del self._estado_por_jugador[etiqueta]

    def actualizar(
        self,
        etiqueta_jugador: str,
        puntos_mano: dict[str, tuple[int, int]],
    ) -> MovimientoManosComparado:
        estado = self._estado_por_jugador.setdefault(etiqueta_jugador, _EstadoJugador())

        mano_izq_actual = puntos_mano.get("Mano izquierda")
        mano_der_actual = puntos_mano.get("Mano derecha")

        mov_izq_bruto = self._distancia(estado.mano_izquierda_previa_bruta, mano_izq_actual)
        mov_der_bruto = self._distancia(estado.mano_derecha_previa_bruta, mano_der_actual)

        mano_izq_actual_suavizada = self._suavizar(
            estado.mano_izquierda_previa_suavizada,
            mano_izq_actual,
        )
        mano_der_actual_suavizada = self._suavizar(
            estado.mano_derecha_previa_suavizada,
            mano_der_actual,
        )

        mov_izq_filtrado = self._distancia(
            estado.mano_izquierda_previa_suavizada,
            mano_izq_actual_suavizada,
        )
        mov_der_filtrado = self._distancia(
            estado.mano_derecha_previa_suavizada,
            mano_der_actual_suavizada,
        )

        mov_izq_filtrado = self._aplicar_umbral(mov_izq_filtrado)
        mov_der_filtrado = self._aplicar_umbral(mov_der_filtrado)

        estado.mano_izquierda_previa_bruta = mano_izq_actual
        estado.mano_derecha_previa_bruta = mano_der_actual
        estado.mano_izquierda_previa_suavizada = mano_izq_actual_suavizada
        estado.mano_derecha_previa_suavizada = mano_der_actual_suavizada

        movimiento_bruto = MovimientoManos(
            mano_izquierda=mov_izq_bruto,
            mano_derecha=mov_der_bruto,
            total=mov_izq_bruto + mov_der_bruto,
        )
        movimiento_filtrado = MovimientoManos(
            mano_izquierda=mov_izq_filtrado,
            mano_derecha=mov_der_filtrado,
            total=mov_izq_filtrado + mov_der_filtrado,
        )

        return MovimientoManosComparado(
            bruto=movimiento_bruto,
            filtrado=movimiento_filtrado,
        )

    @staticmethod
    def _distancia(
        a: tuple[int, int] | tuple[float, float] | None,
        b: tuple[int, int] | tuple[float, float] | None,
    ) -> float:
        if a is None or b is None:
            return 0.0
        return hypot(b[0] - a[0], b[1] - a[1])

    def _suavizar(
        self,
        punto_previo_suavizado: tuple[float, float] | None,
        punto_actual: tuple[int, int] | None,
    ) -> tuple[float, float] | None:
        if punto_actual is None:
            return None
        if punto_previo_suavizado is None:
            return float(punto_actual[0]), float(punto_actual[1])

        x = (
            self.factor_suavizado * float(punto_actual[0])
            + (1 - self.factor_suavizado) * punto_previo_suavizado[0]
        )
        y = (
            self.factor_suavizado * float(punto_actual[1])
            + (1 - self.factor_suavizado) * punto_previo_suavizado[1]
        )
        return x, y

    def _aplicar_umbral(self, distancia: float) -> float:
        if distancia < self.umbral_minimo_px:
            return 0.0
        return distancia
