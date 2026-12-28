# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""MediaPipe Hand Landmarker en modo en directo. @spec REQ-02, REQ-14"""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from types import ModuleType

import cv2

# MediaPipe los importa para dibujar gráficas y grabar sonido, que aquí no se usan. Con unos vacíos
# carga en medio segundo en vez de dos, y no hay que repartir otras diez librerías. @spec RNF-06
for _unused in ("matplotlib", "matplotlib.pyplot", "sounddevice"):
    sys.modules.setdefault(_unused, ModuleType(_unused))

import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

from ..application.ports import Frame, OnHand
from ..domain.geometry import ImagePoint, WorldPoint
from ..domain.hand import Handedness, HandObservation
from ..domain.result import Err, Ok, Result

NO_MODEL = "Falta el modelo de la mano. Vuelve a instalar SR Clicker."
BAD_MODEL = "No se puede cargar el modelo de la mano. Vuelve a instalar SR Clicker."
# Lo que lanza MediaPipe según su código de error; TimeoutError y FileNotFoundError son OSError.
_MEDIAPIPE_ERRORS = (OSError, ValueError, RuntimeError, IndexError)
REJECTED = "El modelo de la mano ha rechazado la imagen. Vuelve a activar para reintentarlo."


class MediaPipeHandTracker:
    """Sin mano preferente sigue una sola, que es más rápido: buscar una segunda que no está
    obliga a revisar la imagen entera en cada fotograma.

    La confianza baja la descarta MediaPipe con `confidence`. @spec REQ-02
    """

    def __init__(
        self, model: Path, preferred: Handedness | None = None, confidence: float = 0.5
    ) -> None:
        self._model, self._preferred, self._confidence = model, preferred, confidence
        self._landmarker: vision.HandLandmarker | None = None
        self._on_hand: OnHand | None = None
        self._lock = threading.Lock()
        self._captured: dict[int, float] = {}  # instante de captura de lo que está en camino
        self._last_ms = -1

    def start(self, on_hand: OnHand) -> Result[None]:
        self._on_hand = on_hand
        result: Result[None] = Ok(None)
        try:
            # Los bytes y no la ruta: MediaPipe falla con rutas que llevan acentos.
            data = self._model.read_bytes()
        except OSError as error:
            result = Err(NO_MODEL, error)
        else:
            result = self._load(data)
        return result

    def _load(self, data: bytes) -> Result[None]:
        result: Result[None] = Ok(None)
        try:
            options = vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_buffer=data),
                running_mode=vision.RunningMode.LIVE_STREAM,
                num_hands=1 if self._preferred is None else 2,
                min_hand_detection_confidence=self._confidence,
                min_hand_presence_confidence=self._confidence,
                min_tracking_confidence=self._confidence,
                result_callback=self._answer,
            )
            self._landmarker = vision.HandLandmarker.create_from_options(options)
        except _MEDIAPIPE_ERRORS as error:
            result = Err(BAD_MODEL, error)
        return result

    def submit(self, frame: Frame) -> Result[None]:
        """La imagen va sin espejo: invertida, MediaPipe confunde derecha e izquierda."""
        result: Result[None] = Ok(None)
        with self._lock:
            ms = max(self._last_ms + 1, int(frame.captured_at * 1000))
            self._last_ms = ms
            self._captured = {k: v for k, v in self._captured.items() if ms - k < 1000}
            self._captured[ms] = frame.captured_at
        try:
            if self._landmarker is not None:
                rgb = cv2.cvtColor(frame.image, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                self._landmarker.detect_async(image, ms)
        except _MEDIAPIPE_ERRORS as error:
            result = Err(REJECTED, error)
        return result

    def stop(self) -> None:
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None

    def _answer(self, found: vision.HandLandmarkerResult, _image: mp.Image, ms: int) -> None:
        with self._lock:
            captured_at = self._captured.pop(ms, None)
        if captured_at is not None and self._on_hand is not None:
            self._on_hand(choose_hand(found, self._preferred), captured_at)


def choose_hand(
    found: vision.HandLandmarkerResult, preferred: Handedness | None
) -> HandObservation | None:
    """La preferente, o la primera si da igual. Nunca salta a la otra. @spec REQ-14"""
    hands = [
        HandObservation(
            tuple(ImagePoint(p.x, p.y) for p in points),
            tuple(WorldPoint(p.x, p.y, p.z) for p in world),
            Handedness.LEFT if side[0].category_name == "Left" else Handedness.RIGHT,
            side[0].score,
        )
        for points, world, side in zip(
            found.hand_landmarks, found.hand_world_landmarks, found.handedness
        )
    ]
    wanted = [h for h in hands if preferred in (None, h.handedness)]
    # Con dos iguales, la más segura: es raro y dura poco.
    return max(wanted, key=lambda h: h.confidence) if preferred and wanted else next(iter(wanted), None)
