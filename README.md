# SR Clicker

Mueve el puntero de Windows con el dedo índice delante de una cámara.

> **Estado: en construcción.** El puntero y los clics funcionan (`src/`), con una ventana provisional (`lab/puntero.py`). Faltan la ventana definitiva, la calibración y los ajustes. El modelo y la memoria cumplen; la cámara por Wi-Fi va con demasiado retardo ([mediciones](dbv-specs-ops/docs/MEDICIONES.md)).

## Qué hará la primera versión

- Seguir el índice de una mano y mover el puntero, con suavizado contra el temblor.
- Pausarse con una tecla global y ceder el control al mover el ratón físico.
- Calibrar qué zona de la imagen equivale a la pantalla.
- Medir su propia calidad: temblor, latencia y puntería.

Los clics llegarán en la versión 0.2: pulgar para el izquierdo y meñique para el derecho, personalizables. Las imágenes de la cámara no se guardan ni salen del equipo.

## Documentación

| Documento | Contenido |
|---|---|
| [Investigación](dbv-specs-ops/docs/INVESTIGACION.md) | Tecnologías, límites y proyectos parecidos |
| [Especificaciones](dbv-specs-ops/docs/SPECIFICATIONS.md) | Casos de uso, requisitos y riesgos |
| [Arquitectura](dbv-specs-ops/docs/ARCHITECTURE.md) | Clases, diagramas y fases del modelo |
| [Plan](dbv-specs-ops/implementation_plan.md) | Fases y condiciones para avanzar |

## Tecnología prevista

Python, MediaPipe y OpenCV.

## Licencia

[GPL-3.0](LICENSE). Desarrollado con [dbv-specs-ops](https://github.com/davidbuenov/dbv-specs-ops), de David Bueno Vallejo.
