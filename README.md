# SR Clicker

Mueve el puntero de Windows con el dedo índice delante de una cámara.

> **Estado: en construcción.** El puntero y los clics funcionan (`src/`), con ventana e icono en la bandeja. Faltan algunos ajustes, como la mano preferente y la tecla. El modelo y la memoria cumplen; la cámara por Wi-Fi va con demasiado retardo ([mediciones](dbv-specs-ops/docs/MEDICIONES.md)).

## Qué hará la primera versión

- Seguir el índice de una mano y mover el puntero, con suavizado contra el temblor.
- Pausarse con una tecla global y ceder el control al mover el ratón físico.
- Calibrar qué zona de la imagen equivale a la pantalla.
- Medir su propia calidad: temblor, latencia y puntería.

Los clics ya funcionan: pulgar para el izquierdo y meñique para el derecho. Qué hace cada dedo se elige en la ventana. Las imágenes de la cámara no se guardan ni salen del equipo.

## Documentación

| Documento | Contenido |
|---|---|
| [Investigación](dbv-specs-ops/docs/INVESTIGACION.md) | Tecnologías, límites y proyectos parecidos |
| [Especificaciones](dbv-specs-ops/docs/SPECIFICATIONS.md) | Casos de uso, requisitos y riesgos |
| [Arquitectura](dbv-specs-ops/docs/ARCHITECTURE.md) | Clases, diagramas y fases del modelo |
| [Plan](dbv-specs-ops/implementation_plan.md) | Fases y condiciones para avanzar |

## Abrirlo

Con Python 3.12 en Windows, desde la carpeta del proyecto:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install mediapipe==0.10.21 OneEuroFilter==0.2.1 PySide6-Essentials==6.12.1
.venv\Scripts\python models\descargar.py
.venv\Scripts\pythonw abrir.pyw
```

Elige la cámara y pulsa «Empezar»; hasta entonces está apagada. F8 activa y pausa. Levantar el pulgar es el clic izquierdo; el meñique, el derecho. Con el puño cerrado y la palma hacia la cámara, subirlo o bajarlo desplaza la página; el sentido se puede invertir. Levantar el índice y el meñique con el dorso hacia la cámara abre la vista de tareas (Windows+Tab). Todo está explicado con dibujos en «Cómo se usa». Se cambia en Gestos, y en Zona se ajusta a tu mano.

Los ajustes se guardan en `%APPDATA%\SR Clicker\ajustes.json`. No se guarda ninguna imagen.

## Tecnología

Python, MediaPipe, OpenCV y PySide6 (LGPL).

## Licencia

[GPL-3.0](LICENSE). Desarrollado con [dbv-specs-ops](https://github.com/davidbuenov/dbv-specs-ops), de David Bueno Vallejo.
