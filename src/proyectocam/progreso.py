import cv2

FUENTE_UI = cv2.FONT_HERSHEY_TRIPLEX


class SistemaProgreso:
    def __init__(
        self,
        subida_por_movimiento: float = 1.8,
        bajada_por_segundo: float = 8.0,
    ) -> None:
        self.subida_por_movimiento = subida_por_movimiento
        self.bajada_por_segundo = bajada_por_segundo
        self.valor = 0.0

    def actualizar(self, movimiento_total: float, delta_segundos: float) -> float:
        if movimiento_total > 0.0:
            self.valor += movimiento_total * self.subida_por_movimiento * delta_segundos
        else:
            self.valor -= self.bajada_por_segundo * delta_segundos

        self.valor = max(0.0, min(100.0, self.valor))
        return self.valor


def dibujar_barra_progreso(
    frame,
    progreso: float,
    etiqueta: str = "Progreso",
    posicion: tuple[int, int] = (20, 20),
    tamano: tuple[int, int] = (360, 26),
    color: tuple[int, int, int] = (0, 220, 0),
) -> None:
    x, y = posicion
    ancho, alto = tamano
    porcentaje = max(0.0, min(100.0, progreso))
    ancho_lleno = int((porcentaje / 100.0) * ancho)

    cv2.rectangle(frame, (x, y), (x + ancho, y + alto), (70, 70, 70), 2)
    if ancho_lleno > 0:
        cv2.rectangle(frame, (x, y), (x + ancho_lleno, y + alto), color, -1)

    cv2.putText(
        frame,
        f"{etiqueta}: {porcentaje:.1f}%",
        (x, y + alto + 24),
        FUENTE_UI,
        0.7,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
