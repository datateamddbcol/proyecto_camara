import time

import cv2
import mediapipe as mp


mp_pose = mp.solutions.pose

TARGET_POINTS = [
    ("Tobillo izquierdo", mp_pose.PoseLandmark.LEFT_ANKLE, (0, 255, 0)),
    ("Tobillo derecho", mp_pose.PoseLandmark.RIGHT_ANKLE, (0, 200, 255)),
    ("Talon izquierdo", mp_pose.PoseLandmark.LEFT_HEEL, (255, 0, 0)),
    ("Talon derecho", mp_pose.PoseLandmark.RIGHT_HEEL, (255, 0, 255)),
]


def draw_point(frame, landmark, label, color):
    height, width = frame.shape[:2]
    x = int(landmark.x * width)
    y = int(landmark.y * height)

    cv2.circle(frame, (x, y), 8, color, -1)
    cv2.circle(frame, (x, y), 12, (255, 255, 255), 2)
    cv2.putText(
        frame,
        label,
        (x + 10, y - 10),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        color,
        2,
        cv2.LINE_AA,
    )


def main():
    camera = cv2.VideoCapture(0)
    if not camera.isOpened():
        raise RuntimeError("No se pudo abrir la webcam.")

    previous_time = time.perf_counter()

    with mp_pose.Pose(
        static_image_mode=False,
        model_complexity=1,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    ) as pose:
        while True:
            ok, frame = camera.read()
            if not ok:
                break

            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = pose.process(rgb_frame)

            if result.pose_landmarks:
                landmarks = result.pose_landmarks.landmark
                for label, point, color in TARGET_POINTS:
                    landmark = landmarks[point.value]
                    if landmark.visibility >= 0.5:
                        draw_point(frame, landmark, label, color)

            current_time = time.perf_counter()
            elapsed = max(current_time - previous_time, 1e-6)
            fps = 1.0 / elapsed
            previous_time = current_time

            cv2.putText(
                frame,
                f"FPS: {fps:.1f}",
                (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )

            cv2.imshow("Prototipo deteccion de pies", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q")):
                break

    camera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
