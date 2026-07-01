import cv2
import numpy as np


def mostrar_ventana_error(mensaje: str) -> None:
    nombre_ventana = "Error de camara"
    imagen = np.zeros((220, 760, 3), dtype=np.uint8)

    cv2.putText(
        imagen,
        "No se pudo abrir la camara predeterminada.",
        (20, 90),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (0, 0, 255),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        imagen,
        mensaje,
        (20, 130),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        imagen,
        "Presiona ESC para cerrar.",
        (20, 170),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (200, 200, 200),
        1,
        cv2.LINE_AA,
    )

    while True:
        cv2.imshow(nombre_ventana, imagen)
        tecla = cv2.waitKey(30) & 0xFF
        if tecla == 27:  # ESC
            break
        if cv2.getWindowProperty(nombre_ventana, cv2.WND_PROP_VISIBLE) < 1:
            break

    cv2.destroyWindow(nombre_ventana)


def ejecutar_fase1_webcam() -> None:
    """Abre la webcam y muestra video en tiempo real hasta presionar ESC."""
    camara = cv2.VideoCapture(0)
    if not camara.isOpened():
        mostrar_ventana_error("Verifica permisos o que no este en uso.")
        return

    nombre_ventana = "Fase 1 - Webcam en tiempo real"

    while True:
        ok, frame = camara.read()
        if not ok:
            mostrar_ventana_error("No se pudo leer un frame de la camara.")
            break

        cv2.imshow(nombre_ventana, frame)
        tecla = cv2.waitKey(1) & 0xFF
        if tecla == 27:  # ESC
            break

    camara.release()
    cv2.destroyAllWindows()
