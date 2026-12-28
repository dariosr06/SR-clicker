# 🔬 Investigación previa: SR Clicker

> **Fecha:** 2026-12-26. Las versiones caducan: compruébalas de nuevo antes de fijarlas.
> **Evidencia:** *Fuente* = documentación o artículo enlazado. *Cálculo* = deducido aquí. *Criterio* = opinión razonada. *Sin medir* = hay que comprobarlo en este PC.

## 1. Conclusiones

1. **No hay que entrenar nada para mover el puntero.** Existe un modelo ya entrenado, MediaPipe Hand Landmarker, que da 21 puntos de la mano y tiene licencia Apache 2.0.
2. **El tiempo se va en la cámara y en el modelo, no en el lenguaje.** En un estudio con Python sobre Windows 11, el modelo ocupó 16,7 ms de los 21,5 ms por decisión, el 78 % ([fuente](https://www.mdpi.com/2313-433X/12/12/662)). Rust no acelera esa parte, porque ya se ejecuta en código nativo.
3. **Lo que aporta Rust es otra cosa** (*criterio*): menos memoria, un ejecutable sin instalar Python, hilos seguros y tiempos más regulares. Con 8 GB de RAM tiene valor, pero no arreglará un puntero lento.
4. **La cámara no necesita calibración óptica.** Lo que se calibra es la relación entre la zona donde se mueve el dedo y la pantalla (apartado 5).
5. **El mayor riesgo es el retardo de la cámara**, porque es un móvil con Iriun y no encontré cifras publicadas.

## 2. Modelo de visión

MediaPipe trabaja en dos pasos: un detector busca la palma en una imagen de 192×192 y, sobre ese recorte girado, otro modelo calcula los 21 puntos a 224×224 ([ficha del modelo](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20Hand%20Tracking%20%28Lite_Full%29%20with%20Fairness%20Oct%202021.pdf)). El detector solo se repite cuando se pierde la mano.

| Opción | Licencia | Veredicto |
|---|---|---|
| **MediaPipe Hand Landmarker** ([0.10.21](https://pypi.org/project/mediapipe/0.10.21/)) | Apache 2.0 | **Elegido.** Ligero y pensado para tiempo real |
| [RTMPose / RTMDet mano](https://github.com/Tau-J/rtmlib) | Apache 2.0 el código | Plan B. Sin latencia de CPU publicada y dudas sobre la licencia de sus datos |
| [YOLO pose](https://github.com/ultralytics/ultralytics) | AGPL-3.0 o de pago | Descartado: obligaba a publicar con su misma licencia (AGPL), y habría que entrenarlo |
| [WiLoR](https://github.com/rolpotamias/WiLoR), [HaMeR](https://github.com/geopavlakos/hamer) | WiLoR, no comercial y sin derivados; HaMeR, sin confirmar | Descartados: reconstruyen la mano en 3D y están pensados para GPU |

**Límites que declara su ficha:** no está pensado para guantes, objetos en la mano ni joyas; no se probó con poca luz ni con desenfoque; el error crece hacia las puntas de los dedos; se entrenó sobre todo con cámaras de móvil; y el error varía algo según el tono de piel. No declara distancia máxima.

## 3. Ejecutar el modelo

| Opción | A favor | En contra |
|---|---|---|
| **Python + mediapipe** | Oficial, tiene paquete para Windows y funciona en poco tiempo | Más memoria; distribuirlo es incómodo |
| **Rust + [`ort`](https://github.com/pykeio/ort)** (ONNX Runtime) | Motor maduro; un ejecutable | `ort` va por la 2.0.0-rc.15, **sin versión estable**; hay que programar anclas, NMS, recorte girado y seguimiento |
| Rust + [`tract`](https://github.com/sonos/tract) | Rust puro, sin DLL | Sin probar con estos modelos. Plan B |
| API de C de MediaPipe desde Rust | Evita reprogramar el proceso | No encontré guía ni binario pensado para Windows |

- MediaPipe no ofrece una API oficial de Rust. Hay modelos convertidos a ONNX en OpenCV Zoo: [palma](https://github.com/opencv/opencv_zoo/tree/main/models/palm_detection_mediapipe) y [mano](https://github.com/opencv/opencv_zoo/tree/main/models/handpose_estimation_mediapipe), de febrero de 2023, con código Python que sirve de guía. Su precisión frente al modelo actual está *sin medir*.
- **CPU primero.** [DirectML está en mantenimiento](https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html). La GPU se valora solo si la CPU no cumple RNF-05.

## 4. Windows: piezas y límites

| Necesidad | Propuesta | Descartado |
|---|---|---|
| Cámara | [`nokhwa`](https://crates.io/crates/nokhwa) 0.10.11 (Media Foundation), detrás de una interfaz propia | `opencv-rust`: obliga a instalar OpenCV y LLVM |
| Puntero | `SendInput` con el crate `windows` 0.101 | `enigo`: en absoluto solo cubre el monitor principal |
| Ventana | `egui/eframe` 0.38.1 | Tauri: suma WebView2 y copias de vídeo. Slint: licencia GPL, comercial o con atribución |
| Tecla y bandeja | `global-hotkey` 0.11, `tray-icon` 0.29 | — |

Límites que ya son requisitos o riesgos:

- **Ventanas de administrador:** Windows bloquea la entrada simulada y [ni el valor devuelto ni `GetLastError` lo indican](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput) (R6). Se podría evitar con un permiso especial que exige firma digital.
- **Pantalla de UAC:** ningún programa normal puede mover ahí el puntero.
- **Escalado de pantalla:** hay que declarar el modo PerMonitorV2 o las coordenadas saldrán mal.
- **Permiso de cámara:** puede estar desactivado. En este PC está permitido para apps de escritorio.
- **Antitrampas:** la entrada simulada [lleva una marca que la delata](https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-msllhookstruct). Los juegos quedan fuera.
- **Iriun** instala un controlador de clase Camera, así que debería verse por Media Foundation. *Sin medir.*

**Compilar Rust** pide las [herramientas de C++ de Visual Studio](https://rust-lang.github.io/rustup/installation/windows-msvc.html), varios GB. Hay 174 GB libres. Hoy no están instalados ni Rust ni esas herramientas.

## 5. ¿Hay que calibrar la cámara?

Hay dos calibraciones distintas:

- **Óptica (tablero de ajedrez):** corrige la lente y permite medir distancias reales. No hace falta: solo relacionamos píxeles del dedo con píxeles de pantalla, y el usuario se corrige viendo el puntero.
- **De zona:** dice qué parte de la imagen equivale a la pantalla. **Esta sí.** Con cuatro esquinas se calcula una [homografía](https://docs.opencv.org/4.2.0/d9/dab/tutorial_homography.html), que además compensa que la cámara esté inclinada.

Las partes de la mano no se calibran: las encuentra el modelo en cada fotograma.

*Límite:* la homografía supone que el dedo se mueve en un plano. Si te acercas o alejas mucho, el puntero se desplaza y hay que recalibrar.

*Cálculo:* con una zona del 40 % del ancho, un píxel de error en la imagen son 7,5 px de pantalla capturando a 640 px de ancho, y 3,75 px a 1280. La ganancia tiene techo: el modelo reduce la mano a 224×224.

## 6. Que el puntero se sienta bien

- **Suavizado: filtro One Euro.** Filtra mucho cuando el dedo va lento y poco cuando va rápido. Se ajusta en dos pasos: `beta = 0` y `fcmin = 1 Hz`; bajar `fcmin` con el dedo quieto hasta quitar el temblor y subir `beta` con el dedo rápido hasta quitar el retardo ([autores](https://gery.casiez.net/1euro/)).
- **La latencia importa.** Con ratón, según [MacKenzie y Ware](https://www.yorku.ca/mack/CHI93b.html):

| Retardo | Rendimiento | Errores |
|---|---|---|
| 8,3 ms | 4,3 bit/s | 3,6 % |
| 25 ms | 4,1 bit/s | 3,6 % |
| 75 ms | 3,5 bit/s | 4,9 % |
| 225 ms | 2,3 bit/s | 11,3 % |

- **Qué cabe esperar:** un ratón logra 3,7-4,9 bit/s ([MacKenzie](https://www.yorku.ca/mack/hhci2018.html)). Con Leap Motion, un sensor dedicado, se midió entre 1,75 y 2,29 ([2022](https://www.yorku.ca/mack/iss2022.html)). El mínimo de 2 bit/s es exigente pero realista. **No va a igualar a un ratón.**
- **Fatiga:** cansa menos el brazo flexionado y bajo que a la altura del hombro ([Consumed Endurance](https://hci.cs.umanitoba.ca/assets/publication_files/Consumed_Endurance_-_CHI_2014.pdf), leído solo en extractos).

## 7. Qué han hecho otros

| Proyecto | Lección |
|---|---|
| [Project Gameface](https://github.com/google/project-gameface) (Google, cabeza, Apache 2.0, archivado) | Movimiento relativo con suavizado. Demuestra que Python + MediaPipe basta para un producto en Windows |
| [Stillpoint](https://github.com/Zero-State-Logic/Stillpoint) (índice y pinza, MIT) | Al pinzar, el dedo se desvía: hay que recuperar la posición anterior al gesto. Importa para v0.2 |
| [NonMouse](https://github.com/takeyamayuki/NonMouse) (gestos con la mano en la mesa) | Colocar bien la cámara evita levantar el brazo |

La idea no es nueva. Lo que puede distinguir a SR Clicker es medir la calidad del puntero y publicar los números: no encontré estudios revisados con webcam normal e índice bajo ISO 9241-411.

## 8. Contraste de tecnologías con los requisitos

| Requisito | ¿Lo cubre la propuesta? | Ajuste necesario |
|---|---|---|
| REQ-01 Captura | Probable | OpenCV puede abrir la cámara por Media Foundation o DirectShow; probar las dos con Iriun |
| REQ-02 Detección | Sí | Ninguno. Modelo ya entrenado |
| REQ-03 y REQ-07 Puntero y cesión | Sí | `SendInput` directo; comparar posición pedida y real |
| REQ-04, RNF-01 Temblor | Por comprobar | One Euro; capturar a 1280×720 |
| REQ-12 Pose de señalar | Sí | Reglas sobre los 21 puntos |
| RNF-02 Latencia total | **En duda** | Depende de Iriun. Medir antes de construir |
| RNF-03 y RNF-04 Puntería | Por comprobar | Banco de pruebas desde el principio |
| RNF-05 Latencia propia ≤ 33 ms | Probable | Referencia externa de 16,7 ms de media y 25 ms P95, en un procesador más moderno |
| RNF-06 Memoria | Dudoso en Python | Medir; objetivo 300 MB, límite 500 MB |
| RNF-14 Licencias | Sí | Incluir el aviso Apache 2.0 de los pesos |

**Resultado:** las tecnologías son suficientes, con dos cambios sobre la idea inicial:

1. **Medir antes de construir.** Una fase F0 corta responde a R1 y ya deja un puntero que se mueve.
2. **El entrenamiento sale del prototipo** y pasa a la fase de gestos, solo si las reglas no bastan.

**Decisión de Dario (2026-12-26):** primero eligió medir en Python y construir en Rust. Al ver que en Rust habría que reprogramar la detección de la mano, la cambió: **v0.1 entera en Python**. Los apartados 3 y 4 se conservan por si algún día se retoma Rust.

### Piezas ya hechas que usa la versión en Python

| Necesidad | Pieza | Nota |
|---|---|---|
| Mano y seguimiento | [`mediapipe`](https://pypi.org/project/mediapipe/0.10.21/) 0.10.21, Apache 2.0 | No la última: las nuevas [envían estadísticas a Google](https://github.com/google-ai-edge/mediapipe/issues/6291). Su [modo en directo](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker) descarta fotogramas si va ocupado: no hace falta programar esa parte |
| Cámara y homografía | OpenCV 4.11, Apache 2.0 | `mediapipe` ya lo instala |
| Suavizado | [`OneEuroFilter`](https://pypi.org/project/OneEuroFilter/) 0.2.1, BSD | De los autores del filtro |
| Validar ajustes | `pydantic` 2.14, MIT | — |
| Ventana y bandeja | `PySide6-Essentials` 6.12, LGPL | Propuesta. Descarga de 82 MB. Tkinter, incluido en Python, es la alternativa si la memoria no alcanza |
| Puntero y tecla global | `ctypes` con `SendInput` y `RegisterHotKey` | `pynput` instala un gancho que ve todas las teclas; `RegisterHotKey` solo recibe la nuestra |

MediaPipe también trae un reconocedor de gestos ya entrenado, pero sus gestos son poses completas y no «índice más pulgar» o «índice más meñique». Para eso bastan reglas sobre los 21 puntos.

## 9. Sin verificar

- Retardo, formatos y fps reales de Iriun.
- Tiempo del modelo y memoria en este PC.
- Memoria de la ventana con PySide6.
- Cómo descarta fotogramas el modo en directo cuando va ocupado: si procesa el más nuevo o el siguiente que llegue.
- Postura oficial de Riot sobre la entrada simulada.
