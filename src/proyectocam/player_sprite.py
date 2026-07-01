from __future__ import annotations

import math
from pathlib import Path

import pygame

from .animation import Animation


class PlayerSprite:
    """Renderiza un corredor estilizado usando sprites (idle/walk/run)."""

    def __init__(
        self,
        *,
        assets_root: Path,
        tint_color: tuple[int, int, int] = (255, 255, 255),
    ) -> None:
        self.assets_root = assets_root
        self.tint_color = tint_color
        self._last_elapsed_s: float | None = None
        self._anim_clock_s = 0.0
        self._motion_level = 0.0

        # Carga automática desde assets/runners/{run,idle,walk}.
        # Si faltan imágenes, usa fallback dibujado en sprites para mantener estética deportiva.
        self.anim_run = self._load_animation(
            nombre="run",
            default_sheet_frames=10,
            fps=12.0,
            fallback_frames=self._build_fallback_runner_frames(frame_count=10, stride=1.0, idle=False),
        )
        self.anim_walk = self._load_animation(
            nombre="walk",
            default_sheet_frames=8,
            fps=8.0,
            fallback_frames=self._build_fallback_runner_frames(frame_count=8, stride=0.52, idle=False),
        )
        self.anim_idle = self._load_animation(
            nombre="idle",
            default_sheet_frames=6,
            fps=5.0,
            fallback_frames=self._build_fallback_runner_frames(frame_count=6, stride=0.15, idle=True),
        )

    def draw(
        self,
        surface: pygame.Surface,
        *,
        x_center: int,
        y_bottom: int,
        elapsed_s: float,
        speed_ratio: float,
        panel_height: int,
    ) -> None:
        speed_ratio = max(0.0, min(1.0, speed_ratio))
        dt = self._compute_dt(elapsed_s)

        # Cuando la velocidad baja a cero, vuelve gradualmente a reposo.
        objetivo_mov = speed_ratio
        rate = 6.0 if objetivo_mov > self._motion_level else 2.4
        self._motion_level += (objetivo_mov - self._motion_level) * min(1.0, rate * dt)

        if self._motion_level > 0.44:
            anim = self.anim_run
        elif self._motion_level > 0.08:
            anim = self.anim_walk
        else:
            anim = self.anim_idle

        # La velocidad de animación depende de la velocidad del jugador.
        factor_anim = 0.35 + (self._motion_level * 2.5)
        self._anim_clock_s += dt * factor_anim
        frame = anim.frame_at(self._anim_clock_s)

        # Tinte sutil para diferenciar jugador 1 y 2 sin cambiar gameplay.
        frame = self._tint(frame)

        # Escalado automático según resolución/panel y perspectiva del carril.
        target_h = max(96, int(panel_height * 0.255))
        aspect = frame.get_width() / max(1, frame.get_height())
        target_w = max(42, int(target_h * aspect))
        frame_scaled = pygame.transform.smoothscale(frame, (target_w, target_h))

        # Sombra para lectura visual y anclaje al suelo.
        shadow_w = int(target_w * 0.62)
        shadow_h = max(10, int(target_h * 0.14))
        shadow_rect = pygame.Rect(x_center - shadow_w // 2, y_bottom - shadow_h // 2 + 6, shadow_w, shadow_h)
        pygame.draw.ellipse(surface, (18, 18, 20), shadow_rect)

        rect = frame_scaled.get_rect(midbottom=(x_center, y_bottom))
        surface.blit(frame_scaled, rect)

    def _tint(self, frame: pygame.Surface) -> pygame.Surface:
        out = frame.copy()
        tint = pygame.Surface(out.get_size(), pygame.SRCALPHA)
        tint.fill((*self.tint_color, 86))
        out.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return out

    def _compute_dt(self, elapsed_s: float) -> float:
        if self._last_elapsed_s is None:
            self._last_elapsed_s = elapsed_s
            return 1.0 / 60.0
        dt = elapsed_s - self._last_elapsed_s
        self._last_elapsed_s = elapsed_s
        return max(1.0 / 240.0, min(1.0 / 20.0, dt))

    def _load_animation(
        self,
        *,
        nombre: str,
        default_sheet_frames: int,
        fps: float,
        fallback_frames: list[pygame.Surface],
    ) -> Animation:
        carpeta = self.assets_root / nombre
        tiene_assets = False
        if carpeta.exists():
            for p in carpeta.iterdir():
                if p.is_file() and p.suffix.lower() in Animation.EXTENSIONES:
                    tiene_assets = True
                    break
        if tiene_assets:
            return Animation.from_directory_or_sheet(
                carpeta,
                default_sheet_frames=default_sheet_frames,
                fps=fps,
                loop=True,
            )
        return Animation(frames=fallback_frames, fps=fps, loop=True)

    def _build_fallback_runner_frames(
        self,
        *,
        frame_count: int,
        stride: float,
        idle: bool,
    ) -> list[pygame.Surface]:
        frames: list[pygame.Surface] = []
        w, h = 96, 120
        for i in range(frame_count):
            phase = (i / max(1, frame_count)) * math.tau
            swing = math.sin(phase) * stride
            bounce = math.sin(phase * 2.0) * (1.8 if idle else 3.6 * stride + 1.2)
            frame = pygame.Surface((w, h), pygame.SRCALPHA)
            self._draw_runner_back(
                frame=frame,
                cx=w // 2,
                base_y=int(h * 0.90),
                swing=swing,
                bounce=bounce,
            )
            frames.append(frame)
        return frames

    @staticmethod
    def _pt(origin: tuple[int, int], angle: float, length: float) -> tuple[int, int]:
        return (
            int(origin[0] + math.cos(angle) * length),
            int(origin[1] + math.sin(angle) * length),
        )

    def _draw_runner_back(
        self,
        *,
        frame: pygame.Surface,
        cx: int,
        base_y: int,
        swing: float,
        bounce: float,
    ) -> None:
        # Silueta trasera deportiva.
        shoe = (236, 236, 240)
        skin = (228, 190, 164)
        short = (26, 30, 46)
        jersey = (72, 132, 226)
        calf = (232, 198, 172)

        pelvis_y = int(base_y - 36 + bounce)
        shoulder_y = int(base_y - 64 + bounce)
        neck_y = int(base_y - 78 + bounce)

        # Torso y hombros (vista trasera).
        pygame.draw.ellipse(frame, jersey, (cx - 16, shoulder_y - 8, 32, 18))
        pygame.draw.rect(frame, jersey, (cx - 13, shoulder_y + 2, 26, 28), border_radius=8)
        pygame.draw.rect(frame, short, (cx - 14, pelvis_y - 4, 28, 12), border_radius=4)
        pygame.draw.rect(frame, skin, (cx - 3, neck_y, 6, 7), border_radius=2)
        pygame.draw.circle(frame, (38, 38, 46), (cx, neck_y - 6), 9)

        # Brazos desde atrás.
        sh_l = (cx - 14, shoulder_y + 4)
        sh_r = (cx + 14, shoulder_y + 4)
        arm_len = 16
        fore_len = 13
        ang_l = -1.85 + swing * 0.62
        ang_r = -1.85 - swing * 0.62
        el_l = self._pt(sh_l, ang_l, arm_len)
        ha_l = self._pt(el_l, ang_l + 0.42, fore_len)
        el_r = self._pt(sh_r, ang_r, arm_len)
        ha_r = self._pt(el_r, ang_r - 0.42, fore_len)
        pygame.draw.line(frame, jersey, sh_l, el_l, 5)
        pygame.draw.line(frame, skin, el_l, ha_l, 4)
        pygame.draw.line(frame, jersey, sh_r, el_r, 5)
        pygame.draw.line(frame, skin, el_r, ha_r, 4)

        # Piernas alternadas.
        hip = (cx, pelvis_y + 2)
        upper = 18
        lower = 16
        ang_ll = 1.45 + swing * 0.92
        ang_lr = 1.45 - swing * 0.92
        kn_l = self._pt(hip, ang_ll, upper)
        ft_l = self._pt(kn_l, 1.2 + swing * 0.28, lower)
        kn_r = self._pt(hip, ang_lr, upper)
        ft_r = self._pt(kn_r, 1.2 - swing * 0.28, lower)
        pygame.draw.line(frame, short, hip, kn_l, 5)
        pygame.draw.line(frame, calf, kn_l, ft_l, 5)
        pygame.draw.line(frame, short, hip, kn_r, 5)
        pygame.draw.line(frame, calf, kn_r, ft_r, 5)
        pygame.draw.line(frame, shoe, (ft_l[0] - 5, ft_l[1]), (ft_l[0] + 7, ft_l[1]), 3)
        pygame.draw.line(frame, shoe, (ft_r[0] - 5, ft_r[1]), (ft_r[0] + 7, ft_r[1]), 3)
