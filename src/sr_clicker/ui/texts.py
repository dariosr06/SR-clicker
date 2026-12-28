# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Cómo se llama cada cosa en la ventana. @spec REQ-10, REQ-18"""

from __future__ import annotations

from collections import Counter

from ..domain.gestures import Bindings, Finger, FingerAction

FINGERS = {Finger.THUMB: "Pulgar", Finger.MIDDLE: "Corazón", Finger.PINKY: "Meñique"}
ACTIONS: dict[FingerAction | None, str] = {
    None: "Nada",
    FingerAction.LEFT_CLICK: "Clic izquierdo",
    FingerAction.DOUBLE_CLICK: "Doble clic",
    FingerAction.RIGHT_CLICK: "Clic derecho",
    FingerAction.MIDDLE_CLICK: "Botón central",
}
MIDDLE_WARNING = "Con el corazón es más fácil que otro gesto, como teclear, parezca que señalas."
HELP = "Cómo se usa"
SCROLL, SCROLL_HOW = "Desplazar", "Cierra el puño con la palma hacia la cámara y súbelo o bájalo."
TASK_VIEW, TASK_VIEW_HOW = "Ver las ventanas", "Índice y meñique, enseñando el dorso de la mano."


def scroll_way(inverted: bool) -> str:
    """Hacia dónde va la página. @spec REQ-19"""
    where = "bajas por la página, como al arrastrarla en el móvil" if inverted else "subes por la página"
    return f"Al subir el puño, {where}."


def describe(bindings: Bindings) -> str:
    """«Pulgar: clic izquierdo», una línea por dedo que hace algo."""
    used = [f"{name}: {ACTIONS[bindings[f]].lower()}" for f, name in FINGERS.items() if bindings.get(f)]
    return "\n".join(used) or "Ningún dedo hace clic."


def advice(bindings: Bindings) -> str:
    """Lo que conviene saber de esa elección. Nada de esto la impide."""
    count = Counter(action for action in bindings.values() if action)
    lines = [f"Dos dedos hacen lo mismo: {ACTIONS[action].lower()}." for action, n in count.items() if n > 1]
    if not count:
        lines.append("Ningún dedo hace clic.")
    elif FingerAction.LEFT_CLICK not in count:
        lines.append("Ningún dedo hace el clic izquierdo.")
    if bindings.get(Finger.MIDDLE):
        lines.append(MIDDLE_WARNING)
    return "\n".join(lines)
