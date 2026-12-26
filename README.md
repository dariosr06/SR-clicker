# SR Clicker

Mueve el puntero de Windows con el dedo índice delante de una cámara.

> **Estado: en diseño.** Todavía no hay código. Está hecha la investigación, los requisitos y la arquitectura.

## Qué hará la primera versión

- Seguir el índice de una mano y mover el puntero, con suavizado contra el temblor.
- Pausarse con una tecla global y ceder el control al mover el ratón físico.
- Calibrar qué zona de la imagen equivale a la pantalla.
- Medir su propia calidad: temblor, latencia y puntería.

Los clics y los gestos llegarán en la versión 0.2. Las imágenes de la cámara no se guardan ni salen del equipo.

## Documentación

| Documento | Contenido |
|---|---|
| [Investigación](dbv-specs-ops/docs/INVESTIGACION.md) | Tecnologías, límites y proyectos parecidos |
| [Especificaciones](dbv-specs-ops/docs/SPECIFICATIONS.md) | Casos de uso, requisitos y riesgos |
| [Arquitectura](dbv-specs-ops/docs/ARCHITECTURE.md) | Clases, diagramas y fases del modelo |
| [Plan](dbv-specs-ops/implementation_plan.md) | Fases y condiciones para avanzar |

## Tecnología prevista

Rust, ONNX Runtime y los modelos de mano de MediaPipe. Python solo para medir y como referencia.

## Licencia

[GPL-3.0](LICENSE). Desarrollado con [dbv-specs-ops](https://github.com/davidbuenov/dbv-specs-ops), de David Bueno Vallejo.
