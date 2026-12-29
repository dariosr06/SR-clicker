# SR Clicker

Mueve el puntero de Windows con el dedo índice delante de una cámara.

![SR Clicker en uso: las líneas de la mano, el índice como puntero y el pulgar haciendo clic (mano dibujada)](docs/imagenes/en-uso.png)

- **Mover:** el puntero sigue a tu índice, con suavizado contra el temblor.
- **Clics:** el pulgar es el izquierdo y el meñique el derecho. Puedes cambiar qué hace cada dedo.
- **Desplazar:** cierra el puño y súbelo o bájalo.
- **Vista de tareas:** índice y meñique levantados, con el dorso hacia la cámara.
- **Pausa:** F8, desde cualquier aplicación. Si mueves el ratón físico, manda el ratón.

Todo se procesa en tu PC. No se guarda ni se envía ninguna imagen, y la aplicación no usa la red ([privacidad](https://dariosr06engineering-eng.github.io/sr-clicker/privacidad.html)).

## Cómo funciona

MediaPipe da los 21 puntos de la mano en cada imagen. A partir de ahí, el código de este proyecto decide si estás señalando, traduce la punta del índice a la pantalla, filtra el temblor y reconoce los gestos con reglas geométricas, sin entrenar ningún modelo. El [documento de mediciones](dbv-specs-ops/docs/MEDICIONES.md) cuenta qué se ha medido y cómo.

El retardo depende sobre todo de la cámara. Con el móvil por Wi-Fi (Iriun) se midieron unos 220 ms.

## Abrirlo desde el código

Con Python 3.12 en Windows, desde la carpeta del proyecto:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -e .[dev]
.venv\Scripts\python models\descargar.py
.venv\Scripts\pythonw abrir.pyw
```

Elige la cámara y pulsa «Empezar»; hasta entonces está apagada. Todos los gestos están explicados con dibujos en «Cómo se usa». Los ajustes se guardan en `%APPDATA%\SR Clicker\ajustes.json`.

Los tests se lanzan con `.venv\Scripts\python -m pytest`. No encienden la cámara ni mueven el ratón.

## Crear el paquete para la Microsoft Store

`makeappx` y `makepri` salen del paquete de NuGet [Microsoft.Windows.SDK.BuildTools](https://www.nuget.org/packages/Microsoft.Windows.SDK.BuildTools), descomprimido en `empaquetado/herramientas/buildtools`.

```powershell
.venv\Scripts\python empaquetado\crear.py programa
.venv\Scripts\python empaquetado\crear.py paquete
```

Para usar otra versión de Qt, instálala en el entorno antes de crear el programa.

## Documentación

| Documento | Contenido |
|---|---|
| [Cómo funciona](docs/COMO_FUNCIONA.md) | El software por dentro, con diagramas, y por qué se eligió cada tecnología |
| [Investigación](dbv-specs-ops/docs/INVESTIGACION.md) | Tecnologías, límites y proyectos parecidos |
| [Especificaciones](dbv-specs-ops/docs/SPECIFICATIONS.md) | Casos de uso, requisitos y riesgos |
| [Arquitectura](dbv-specs-ops/docs/ARCHITECTURE.md) | Clases, diagramas y fases |
| [Mediciones](dbv-specs-ops/docs/MEDICIONES.md) | Precisión, retardo y memoria |

## Licencia

[GPL-3.0](LICENSE): puedes usarlo y modificarlo, y si repartes tu versión tienes que publicar su código con la misma licencia. Usa Qt y PySide6 con licencia LGPL 3.0, sin modificar, y MediaPipe y OpenCV con licencia Apache 2.0. Desarrollado con [dbv-specs-ops](https://github.com/davidbuenov/dbv-specs-ops), de David Bueno Vallejo; su carpeta `dbv-specs-ops/` conserva su [licencia MIT](dbv-specs-ops/LICENSE).
