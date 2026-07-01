import argparse


def saludar(nombre: str = "mundo") -> str:
    """Retorna un saludo simple para validar la base del proyecto."""
    return f"Hola, {nombre}!"


def main() -> None:
    from .fase2_deteccion_pies import ejecutar_fase2_deteccion_pies
    from .visual_batalla_pygame import ejecutar_visual_batalla_pygame

    parser = argparse.ArgumentParser(description="Proyecto CAM - videojuego de carreras")
    parser.add_argument(
        "--video",
        dest="video_path",
        type=str,
        default=None,
        help="Ruta de video para ejecutar el pipeline legado de vision (Fase 2).",
    )
    parser.add_argument(
        "--visual-only",
        action="store_true",
        help="Compatibilidad: ejecuta el juego de Pygame (modo principal).",
    )
    parser.add_argument(
        "--fase2",
        action="store_true",
        help="Ejecuta explicitamente el pipeline legado OpenCV/MediaPipe.",
    )
    args = parser.parse_args()

    # Punto de entrada principal: videojuego Pygame.
    # La camara se activa dentro del juego con la tecla C (SistemaEntradaConfigurable).
    if args.video_path:
        ejecutar_fase2_deteccion_pies(fuente_entrada=args.video_path, reproducir_video_en_bucle=True)
    elif args.fase2:
        ejecutar_fase2_deteccion_pies()
    else:
        ejecutar_visual_batalla_pygame()


if __name__ == "__main__":
    main()
