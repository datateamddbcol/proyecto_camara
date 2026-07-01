from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.request import urlretrieve

import cv2
import mediapipe as mp
from mediapipe.tasks.python.core import base_options as base_options_module
from mediapipe.tasks.python.vision import pose_landmarker
from mediapipe.tasks.python.vision.core import vision_task_running_mode as running_mode_module


_MODELO_POSE_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
)

MIN_POSE_DETECTION_CONFIDENCE = 0.50
MIN_POSE_PRESENCE_CONFIDENCE = 0.45
MIN_POSE_TRACKING_CONFIDENCE = 0.55

UMBRAL_VISIBILIDAD_LANDMARK = 0.40
UMBRAL_PRESENCIA_LANDMARK = 0.40
FACTOR_SUAVIZADO_POSE_DEFAULT = 0.35

LANDMARKS_CABEZA = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
CONEXIONES_ESQUELETO = [
    (11, 12),
    (11, 13),
    (13, 15),
    (12, 14),
    (14, 16),
    (11, 23),
    (12, 24),
    (23, 24),
    (23, 25),
    (25, 27),
    (27, 29),
    (29, 31),
    (24, 26),
    (26, 28),
    (28, 30),
    (30, 32),
]

PUNTOS_PIE = [
    ("Tobillo izquierdo", 27),
    ("Tobillo derecho", 28),
    ("Talon izquierdo", 29),
    ("Talon derecho", 30),
    ("Indice pie izquierdo", 31),
    ("Indice pie derecho", 32),
]

COLORES_JUGADOR = {"Jugador 1": (255, 0, 0), "Jugador 2": (0, 0, 255)}
FUENTE_UI = cv2.FONT_HERSHEY_TRIPLEX


@dataclass
class LandmarkSuavizado:
    x: float
    y: float
    visibility: float | None = None
    presence: float | None = None


@dataclass
class JugadorDetectado:
    landmarks: list[Any]
    centro: tuple[int, int]
    posicion_etiqueta: tuple[int, int]
    puntos_pie: dict[str, tuple[int, int]]
    confianzas_pie: dict[str, float]
    tamano_aprox: float


class SuavizadorPoseVisual:
    def __init__(self, factor_suavizado: float = FACTOR_SUAVIZADO_POSE_DEFAULT) -> None:
        if factor_suavizado <= 0 or factor_suavizado > 1:
            raise ValueError("factor_suavizado debe estar en el rango (0, 1].")
        self.factor_suavizado = factor_suavizado
        self._estado_por_jugador: dict[str, list[LandmarkSuavizado]] = {}

    def limpiar_etiquetas_inactivas(self, etiquetas_visibles: set[str]) -> None:
        for etiqueta in list(self._estado_por_jugador.keys()):
            if etiqueta not in etiquetas_visibles:
                del self._estado_por_jugador[etiqueta]

    def suavizar_jugador(
        self,
        etiqueta: str,
        jugador: JugadorDetectado,
        frame_shape: tuple[int, ...],
    ) -> JugadorDetectado:
        previos = self._estado_por_jugador.get(etiqueta)
        suavizados: list[LandmarkSuavizado] = []
        for indice, landmark in enumerate(jugador.landmarks):
            vis_actual = _valor_landmark(landmark, "visibility")
            pre_actual = _valor_landmark(landmark, "presence")
            if previos and indice < len(previos):
                previo = previos[indice]
                x = self.factor_suavizado * float(landmark.x) + (1 - self.factor_suavizado) * previo.x
                y = self.factor_suavizado * float(landmark.y) + (1 - self.factor_suavizado) * previo.y
                vis = _suavizar_opcional(vis_actual, previo.visibility, self.factor_suavizado)
                pre = _suavizar_opcional(pre_actual, previo.presence, self.factor_suavizado)
            else:
                x = float(landmark.x)
                y = float(landmark.y)
                vis = vis_actual
                pre = pre_actual
            suavizados.append(LandmarkSuavizado(x=x, y=y, visibility=vis, presence=pre))

        self._estado_por_jugador[etiqueta] = suavizados
        return crear_jugador_desde_landmarks(suavizados, frame_shape)


def _suavizar_opcional(actual: float | None, previo: float | None, factor: float) -> float | None:
    if actual is None and previo is None:
        return None
    if actual is None:
        return previo
    if previo is None:
        return actual
    return factor * actual + (1 - factor) * previo


def _valor_landmark(landmark: Any, nombre: str) -> float | None:
    valor = getattr(landmark, nombre, None)
    if valor is None:
        return None
    return float(valor)


def _ruta_modelo_pose() -> Path:
    return Path(__file__).resolve().parents[2] / "models" / "pose_landmarker_lite.task"


def _asegurar_modelo_pose() -> Path:
    ruta_modelo = _ruta_modelo_pose()
    if ruta_modelo.exists():
        return ruta_modelo

    ruta_modelo.parent.mkdir(parents=True, exist_ok=True)
    try:
        urlretrieve(_MODELO_POSE_URL, ruta_modelo)
    except Exception as exc:
        raise RuntimeError(
            "No se pudo descargar el modelo de MediaPipe Pose. "
            "Verifica tu conexion a internet e intenta nuevamente."
        ) from exc

    return ruta_modelo


def _confianza_landmark(landmark: Any) -> float:
    vis = _valor_landmark(landmark, "visibility")
    pre = _valor_landmark(landmark, "presence")
    valores = [v for v in [vis, pre] if v is not None]
    if not valores:
        return 1.0
    return min(valores)


def _landmark_valido(landmark: Any) -> bool:
    vis = _valor_landmark(landmark, "visibility")
    pre = _valor_landmark(landmark, "presence")

    # Evita descartar landmarks "rescatables":
    # cuando ambos scores existen, se invalida solo si los dos son bajos.
    if vis is not None and pre is not None:
        if vis < UMBRAL_VISIBILIDAD_LANDMARK and pre < UMBRAL_PRESENCIA_LANDMARK:
            return False
        return True

    # Si solo existe uno de los dos indicadores, se mantiene criterio estricto.
    if vis is not None and vis < UMBRAL_VISIBILIDAD_LANDMARK:
        return False
    if pre is not None and pre < UMBRAL_PRESENCIA_LANDMARK:
        return False
    return True


def _landmark_a_pixel(landmark: Any, ancho: int, alto: int) -> tuple[int, int]:
    x = int(float(landmark.x) * ancho)
    y = int(float(landmark.y) * alto)
    x = max(0, min(ancho - 1, x))
    y = max(0, min(alto - 1, y))
    return x, y


def _pose_tamano_aprox(landmarks: list[Any], ancho: int, alto: int) -> float:
    xs: list[float] = []
    ys: list[float] = []
    for landmark in landmarks:
        if _landmark_valido(landmark):
            xs.append(float(landmark.x))
            ys.append(float(landmark.y))

    if len(xs) < 6:
        return 0.0

    ancho_pose = (max(xs) - min(xs)) * ancho
    alto_pose = (max(ys) - min(ys)) * alto
    return max(ancho_pose * alto_pose, 0.0)


def _pose_centro(landmarks: list[Any], ancho: int, alto: int) -> tuple[int, int]:
    xs: list[int] = []
    ys: list[int] = []
    for landmark in landmarks:
        if _landmark_valido(landmark):
            x, y = _landmark_a_pixel(landmark, ancho, alto)
            xs.append(x)
            ys.append(y)

    if not xs or not ys:
        return ancho // 2, alto // 2
    return (min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2


def _posicion_etiqueta_cabeza(landmarks: list[Any], ancho: int, alto: int) -> tuple[int, int]:
    candidatos_x: list[int] = []
    candidatos_y: list[int] = []
    for indice in LANDMARKS_CABEZA:
        if indice >= len(landmarks):
            continue
        landmark = landmarks[indice]
        if not _landmark_valido(landmark):
            continue
        x, y = _landmark_a_pixel(landmark, ancho, alto)
        candidatos_x.append(x)
        candidatos_y.append(y)

    if candidatos_x and candidatos_y:
        x_etiqueta = int(sum(candidatos_x) / len(candidatos_x))
        y_etiqueta = max(min(candidatos_y) - 25, 20)
    else:
        x_etiqueta, y_centro = _pose_centro(landmarks, ancho, alto)
        y_etiqueta = max(y_centro - 80, 20)

    x_etiqueta = min(max(x_etiqueta, 20), max(ancho - 20, 20))
    return x_etiqueta, y_etiqueta


def _extraer_puntos_pie(
    landmarks: list[Any],
    ancho: int,
    alto: int,
) -> tuple[dict[str, tuple[int, int]], dict[str, float]]:
    puntos: dict[str, tuple[int, int]] = {}
    confianzas: dict[str, float] = {}
    for nombre, indice in PUNTOS_PIE:
        if indice >= len(landmarks):
            continue
        landmark = landmarks[indice]
        if not _landmark_valido(landmark):
            continue
        puntos[nombre] = _landmark_a_pixel(landmark, ancho, alto)
        confianzas[nombre] = _confianza_landmark(landmark)
    return puntos, confianzas


def crear_jugador_desde_landmarks(
    landmarks: list[Any],
    frame_shape: tuple[int, ...],
) -> JugadorDetectado:
    alto, ancho = frame_shape[:2]
    puntos_pie, confianzas_pie = _extraer_puntos_pie(landmarks, ancho, alto)
    return JugadorDetectado(
        landmarks=landmarks,
        centro=_pose_centro(landmarks, ancho, alto),
        posicion_etiqueta=_posicion_etiqueta_cabeza(landmarks, ancho, alto),
        puntos_pie=puntos_pie,
        confianzas_pie=confianzas_pie,
        tamano_aprox=_pose_tamano_aprox(landmarks, ancho, alto),
    )


def crear_pose_landmarker(max_poses: int = 1) -> Any:
    ruta_modelo = _asegurar_modelo_pose()
    base_options = base_options_module.BaseOptions(model_asset_path=str(ruta_modelo))
    options = pose_landmarker.PoseLandmarkerOptions(
        base_options=base_options,
        running_mode=running_mode_module.VisionTaskRunningMode.VIDEO,
        num_poses=max_poses,
        min_pose_detection_confidence=MIN_POSE_DETECTION_CONFIDENCE,
        min_pose_presence_confidence=MIN_POSE_PRESENCE_CONFIDENCE,
        min_tracking_confidence=MIN_POSE_TRACKING_CONFIDENCE,
    )
    return pose_landmarker.PoseLandmarker.create_from_options(options)


def detectar_jugadores(
    landmarker: Any,
    frame_bgr: Any,
    timestamp_ms: int,
    max_jugadores: int = 1,
) -> list[JugadorDetectado]:
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    imagen_mp = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
    resultado = landmarker.detect_for_video(imagen_mp, timestamp_ms)

    if not resultado.pose_landmarks:
        return []

    # Tolerancias configurables para deduplicacion de poses de la misma persona.
    tolerancias = {
        "centro_px": 90.0,
        "tamano_ratio": 0.35,
        "hombros_ratio": 0.32,
        "caderas_ratio": 0.35,
        "altura_ratio": 0.30,
        "landmarks_px": 42.0,
        "min_criterios_duplicado": 4,
    }

    alto, ancho = frame_bgr.shape[:2]

    def _distancia_puntos(a: tuple[float, float] | None, b: tuple[float, float] | None) -> float:
        if a is None or b is None:
            return 10**9
        dx = float(a[0] - b[0])
        dy = float(a[1] - b[1])
        return (dx * dx + dy * dy) ** 0.5

    def _dist_landmarks(landmarks: list[Any], idx_a: int, idx_b: int) -> float | None:
        if idx_a >= len(landmarks) or idx_b >= len(landmarks):
            return None
        la = landmarks[idx_a]
        lb = landmarks[idx_b]
        if not _landmark_valido(la) or not _landmark_valido(lb):
            return None
        xa, ya = _landmark_a_pixel(la, ancho, alto)
        xb, yb = _landmark_a_pixel(lb, ancho, alto)
        dx = float(xa - xb)
        dy = float(ya - yb)
        return (dx * dx + dy * dy) ** 0.5

    def _altura_cuerpo_px(landmarks: list[Any]) -> float | None:
        ys: list[int] = []
        for lm in landmarks:
            if _landmark_valido(lm):
                _, y = _landmark_a_pixel(lm, ancho, alto)
                ys.append(y)
        if len(ys) < 6:
            return None
        return float(max(ys) - min(ys))

    def _landmarks_principales_px(landmarks: list[Any]) -> dict[int, tuple[float, float]]:
        indices = [11, 12, 23, 24, 27, 28, 29, 30, 31, 32]
        puntos: dict[int, tuple[float, float]] = {}
        for idx in indices:
            if idx >= len(landmarks):
                continue
            lm = landmarks[idx]
            if not _landmark_valido(lm):
                continue
            x, y = _landmark_a_pixel(lm, ancho, alto)
            puntos[idx] = (float(x), float(y))
        return puntos

    def _ratio_diff(a: float | None, b: float | None) -> float:
        if a is None or b is None:
            return 10**9
        base = max(abs(a), abs(b), 1.0)
        return abs(a - b) / base

    def _proximidad_promedio_landmarks(
        puntos_a: dict[int, tuple[float, float]],
        puntos_b: dict[int, tuple[float, float]],
    ) -> float:
        comunes = [idx for idx in puntos_a.keys() if idx in puntos_b]
        if len(comunes) < 4:
            return 10**9
        distancias = [_distancia_puntos(puntos_a[idx], puntos_b[idx]) for idx in comunes]
        return sum(distancias) / len(distancias)

    def _extraer_metricas(jugador: JugadorDetectado) -> dict[str, Any]:
        landmarks = jugador.landmarks
        return {
            "centro": (float(jugador.centro[0]), float(jugador.centro[1])),
            "tamano": float(jugador.tamano_aprox),
            "hombros": _dist_landmarks(landmarks, 11, 12),
            "caderas": _dist_landmarks(landmarks, 23, 24),
            "altura": _altura_cuerpo_px(landmarks),
            "puntos_principales": _landmarks_principales_px(landmarks),
            "calidad": float(len(_landmarks_principales_px(landmarks))) + float(jugador.tamano_aprox) / 10000.0,
        }

    def _es_misma_persona(m_a: dict[str, Any], m_b: dict[str, Any]) -> bool:
        criterios = 0
        if _distancia_puntos(m_a["centro"], m_b["centro"]) <= tolerancias["centro_px"]:
            criterios += 1
        if _ratio_diff(m_a["tamano"], m_b["tamano"]) <= tolerancias["tamano_ratio"]:
            criterios += 1
        if _ratio_diff(m_a["hombros"], m_b["hombros"]) <= tolerancias["hombros_ratio"]:
            criterios += 1
        if _ratio_diff(m_a["caderas"], m_b["caderas"]) <= tolerancias["caderas_ratio"]:
            criterios += 1
        if _ratio_diff(m_a["altura"], m_b["altura"]) <= tolerancias["altura_ratio"]:
            criterios += 1
        if (
            _proximidad_promedio_landmarks(m_a["puntos_principales"], m_b["puntos_principales"])
            <= tolerancias["landmarks_px"]
        ):
            criterios += 1
        return criterios >= int(tolerancias["min_criterios_duplicado"])

    jugadores_brutos = [crear_jugador_desde_landmarks(landmarks, frame_bgr.shape) for landmarks in resultado.pose_landmarks]
    jugadores_validos = [jugador for jugador in jugadores_brutos if jugador.tamano_aprox > 0]

    # 1) Deduplicar primero poses que representan a la misma persona.
    unicos: list[tuple[JugadorDetectado, dict[str, Any]]] = []
    for jugador in jugadores_validos:
        metricas = _extraer_metricas(jugador)
        indice_duplicado: int | None = None
        for i, (_, metricas_existente) in enumerate(unicos):
            if _es_misma_persona(metricas, metricas_existente):
                indice_duplicado = i
                break
        if indice_duplicado is None:
            unicos.append((jugador, metricas))
        else:
            # Mantiene la pose con mejor calidad para esa persona.
            jugador_actual, metricas_actual = unicos[indice_duplicado]
            if metricas["calidad"] > metricas_actual["calidad"]:
                unicos[indice_duplicado] = (jugador, metricas)
            else:
                unicos[indice_duplicado] = (jugador_actual, metricas_actual)

    jugadores = [jugador for jugador, _ in unicos]

    # 2) Ordenar despues de deduplicar.
    jugadores.sort(key=lambda jugador: jugador.tamano_aprox, reverse=True)

    # 3) Entregar solo personas unicas al tracker.
    return jugadores[:max_jugadores]


def _dibujar_etiqueta(frame: Any, texto: str, posicion: tuple[int, int], color: tuple[int, int, int]) -> None:
    x, y = posicion
    fuente = FUENTE_UI
    escala = 0.7
    grosor = 2
    (w, h), _ = cv2.getTextSize(texto, fuente, escala, grosor)
    x1, y1 = max(x - w // 2 - 8, 0), max(y - h - 12, 0)
    x2, y2 = min(x + w // 2 + 8, frame.shape[1] - 1), min(y + 8, frame.shape[0] - 1)

    cv2.rectangle(frame, (x1, y1), (x2, y2), (20, 20, 20), -1)
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
    cv2.putText(frame, texto, (x - w // 2, y - 6), fuente, escala, color, grosor, cv2.LINE_AA)


def _dibujar_esqueleto(frame: Any, landmarks: list[Any], color: tuple[int, int, int]) -> None:
    alto, ancho = frame.shape[:2]
    for indice_a, indice_b in CONEXIONES_ESQUELETO:
        if indice_a >= len(landmarks) or indice_b >= len(landmarks):
            continue

        punto_a = landmarks[indice_a]
        punto_b = landmarks[indice_b]
        if not _landmark_valido(punto_a) or not _landmark_valido(punto_b):
            continue

        xa, ya = _landmark_a_pixel(punto_a, ancho, alto)
        xb, yb = _landmark_a_pixel(punto_b, ancho, alto)
        cv2.line(frame, (xa, ya), (xb, yb), color, 2, cv2.LINE_AA)


def dibujar_jugadores(frame: Any, jugadores_etiquetados: list[tuple[str, JugadorDetectado]]) -> None:
    for etiqueta, jugador in jugadores_etiquetados:
        color = COLORES_JUGADOR.get(etiqueta, (255, 255, 255))
        _dibujar_esqueleto(frame, jugador.landmarks, color)
        _dibujar_etiqueta(frame, etiqueta, jugador.posicion_etiqueta, color)

        # Se resaltan visualmente los landmarks que participan en el calculo de movimiento.
        for nombre, _ in PUNTOS_PIE:
            if nombre not in jugador.puntos_pie:
                continue

            x, y = jugador.puntos_pie[nombre]
            confianza = jugador.confianzas_pie.get(nombre, 0.0)
            cv2.circle(frame, (x, y), 11, (0, 255, 255), 2)  # Participa en movimiento
            cv2.circle(frame, (x, y), 7, color, -1)
            cv2.putText(
                frame,
                f"{confianza:.2f}",
                (x + 8, y - 8),
                FUENTE_UI,
                0.45,
                (0, 255, 255),
                2,
                cv2.LINE_AA,
            )


def dibujar_panel_coordenadas(frame: Any, jugadores_etiquetados: list[tuple[str, JugadorDetectado]]) -> None:
    y = 90
    for etiqueta, jugador in jugadores_etiquetados:
        color = COLORES_JUGADOR.get(etiqueta, (255, 255, 255))
        cv2.putText(frame, etiqueta, (10, y), FUENTE_UI, 0.6, color, 2, cv2.LINE_AA)
        y += 24

        for nombre, _ in PUNTOS_PIE:
            valor = jugador.puntos_pie.get(nombre, ("-", "-"))
            confianza = jugador.confianzas_pie.get(nombre)
            confianza_txt = f"{confianza:.2f}" if confianza is not None else "-"
            texto = f"{nombre}: {valor} | conf={confianza_txt}"
            cv2.putText(frame, texto, (16, y), FUENTE_UI, 0.50, color, 1, cv2.LINE_AA)
            y += 20

        y += 10
