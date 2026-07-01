from __future__ import annotations

from pathlib import Path

import pygame


class Animation:
    """Animación reutilizable basada en frames."""

    # Extensiones válidas para assets de animación.
    EXTENSIONES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}

    def __init__(self, frames: list[pygame.Surface], fps: float = 10.0, loop: bool = True) -> None:
        if not frames:
            raise ValueError("Animation requiere al menos un frame.")
        self.frames = frames
        self.fps = max(0.01, fps)
        self.loop = loop
        self.duracion = len(frames) / self.fps

    def frame_at(self, elapsed_s: float) -> pygame.Surface:
        """Retorna el frame correspondiente al tiempo indicado."""
        if self.loop:
            t = elapsed_s % self.duracion
        else:
            t = min(max(elapsed_s, 0.0), self.duracion)
        idx = int(t * self.fps)
        idx = min(len(self.frames) - 1, max(0, idx))
        return self.frames[idx]

    @classmethod
    def from_directory_or_sheet(
        cls,
        animation_dir: Path,
        *,
        default_sheet_frames: int,
        fps: float,
        loop: bool = True,
    ) -> "Animation":
        """
        Carga frames desde directorio:
        - Si hay múltiples imágenes -> frame-by-frame.
        - Si hay una sola imagen -> intenta tratarla como sprite sheet horizontal.
        """
        if animation_dir.exists():
            rutas = sorted(
                p
                for p in animation_dir.iterdir()
                if p.is_file() and p.suffix.lower() in cls.EXTENSIONES
            )
            if len(rutas) > 1:
                frames = [pygame.image.load(str(p)).convert_alpha() for p in rutas]
                return cls(frames=frames, fps=fps, loop=loop)
            if len(rutas) == 1:
                sheet = pygame.image.load(str(rutas[0])).convert_alpha()
                frames = cls._split_sheet(sheet, default_sheet_frames)
                return cls(frames=frames, fps=fps, loop=loop)

        # Fallback mínimo para no romper el render si faltan assets.
        fallback = pygame.Surface((48, 64), pygame.SRCALPHA)
        pygame.draw.rect(fallback, (255, 255, 255), fallback.get_rect(), border_radius=6)
        pygame.draw.rect(fallback, (30, 30, 34), fallback.get_rect(), 2, border_radius=6)
        return cls(frames=[fallback], fps=fps, loop=loop)

    @staticmethod
    def _split_sheet(sheet: pygame.Surface, frame_count: int) -> list[pygame.Surface]:
        # Si la hoja no parece divisible, devuelve un solo frame.
        frame_count = max(1, frame_count)
        sw, sh = sheet.get_size()
        if frame_count <= 1 or sw < frame_count or sw % frame_count != 0:
            return [sheet.copy()]

        fw = sw // frame_count
        frames: list[pygame.Surface] = []
        for i in range(frame_count):
            src = pygame.Rect(i * fw, 0, fw, sh)
            frame = pygame.Surface((fw, sh), pygame.SRCALPHA)
            frame.blit(sheet, (0, 0), src)
            frames.append(frame)
        return frames
