# 🏗 Arquitectura técnica: SR Clicker

> **Fase:** `/plan` (planificación técnica)
> **Estado:** Borrador, pendiente de la aprobación de Dario
> **Última revisión:** 2026-12-26
> Razones y fuentes en [INVESTIGACION.md](INVESTIGACION.md). Los diagramas (`.puml`) y sus imágenes (`.svg`) están en [diagramas/](diagramas/).

---

## 🛠 Stack

| Capa | Tecnología | Por qué |
| --- | --- | --- |
| Aplicación | Rust estable | Un ejecutable, memoria contenida e hilos comprobados al compilar |
| Modelo | Mano de MediaPipe en ONNX, con `ort` en CPU | Ya entrenado, Apache 2.0 |
| Cámara | `nokhwa` (Media Foundation) | Sin instalar OpenCV |
| Puntero | `SendInput` con `windows` | Sirve también para los clics de v0.2 |
| Ventana | `egui/eframe` | Vídeo en vivo sin navegador incrustado |
| Tecla global y bandeja | `global-hotkey`, `tray-icon` | Pausa desde cualquier aplicación |
| Ajustes | TOML con `serde` | Legible y editable |
| Medición y referencia | Python 3.12, `mediapipe`, OpenCV, en `lab/` | Vía oficial del modelo; no se distribuye |
| Tests | `cargo test`; `pytest` en `lab/` | — |

Las versiones están en `project.config.md`. `ort` no tiene versión estable: se fija la exacta.

## 📂 Estructura prevista

```text
sr-clicker/
├── lab/                  # Python: medir, ajustar y servir de referencia
├── models/               # Script de descarga y huellas; los .onnx no se versionan
├── src/
│   ├── domain/           # Cálculo del puntero. Sin cámara, modelo ni Windows
│   ├── application/      # Bucle de control, calibración, métricas y puertos
│   ├── infrastructure/   # nokhwa, ort, SendInput, TOML, tecla y bandeja
│   └── ui/               # Vistas de egui
├── tests/                # Integración con grabaciones y puntero falso
└── dbv-specs-ops/
```

**Regla de dependencias:** `ui` e `infrastructure` conocen a `application`, y esta a `domain`. `domain` no conoce a nadie. Así el puntero se prueba sin cámara (RNF-13) y se puede cambiar `nokhwa` u `ort` sin tocar el resto.

Rust no tiene clases: en los diagramas, «clase» es un `struct` con sus métodos e «interfaz» es un `trait`.

## 🧩 Clases y responsabilidades

### Dominio · [diagrama](diagramas/03-clases-dominio.svg)

| Clase | Responsabilidad | Requisitos |
|---|---|---|
| `HandObservation` | Los 21 puntos, mano, confianza e instante de captura | REQ-02 |
| `ImagePoint`, `ScreenNorm`, `ScreenPx` | Tres tipos distintos para no mezclar coordenadas de imagen, de pantalla de 0 a 1 y píxeles | REQ-03 |
| `PointingPose` | Decide si la mano está señalando, por geometría | REQ-12 |
| `PointerMapper` | Interfaz: de punto de imagen a pantalla | REQ-03 |
| `ZoneMapper` | Zona rectangular por defecto | REQ-08 |
| `HomographyMapper` | Zona calibrada con cuatro esquinas; rechaza puntos fuera de su rango válido | REQ-09 |
| `OneEuroFilter2D`, `LowPass` | Suavizado según la velocidad | REQ-04 |
| `Reacquisition` | Transición de 150 ms al recuperar la mano | REQ-05 |
| `CursorArbiter` | Compara la posición pedida con la real: es nuestra, la movió el ratón o Windows la bloqueó | REQ-07, R6 |
| `ControlStateMachine` | Estados y transiciones válidas | REQ-05, REQ-06, REQ-07 |
| `PointerController` | Reúne lo anterior: recibe una mano y devuelve «mover a» o «no mover» | REQ-03 |

### Aplicación e interfaz · [diagrama](diagramas/04-clases-aplicacion.svg)

| Clase | Responsabilidad | Requisitos |
|---|---|---|
| `ControlLoop` | Hilos y paso de cada fotograma; ante un error o imagen congelada, pausa | REQ-01, REQ-03, REQ-06, RNF-05, RNF-09 |
| `LatestFrame` | Guarda solo el último fotograma | RNF-02 |
| `UiSnapshot` | Copia de solo lectura para pintar la ventana | REQ-10 |
| `CalibrationSession` | Objetivos, muestras y validación | REQ-09 |
| `MetricsRecorder` | Tiempos, temblor y CSV | REQ-11 |
| `FittsTest` | Prueba de puntería | REQ-11, RNF-03, RNF-04 |
| `Settings` | Ajustes, siempre validados al cargar | REQ-13 |
| `CalibrationProfile` | Calibración unida a su cámara y resolución | REQ-09 |
| `SrClickerApp` y vistas | Vista previa, calibración, ajustes y pruebas | REQ-10, RNF-12 |

### Infraestructura · [diagrama](diagramas/05-clases-infraestructura.svg)

| Clase | Responsabilidad | Requisitos |
|---|---|---|
| `NokhwaCamera` / `ReplaySource` | Cámara real / grabación para tests | REQ-01, RNF-13 |
| `OnnxHandTracker` | Decide si buscar la palma o reutilizar el recorte anterior, y qué mano seguir | REQ-02, REQ-14 |
| `PalmDetector`, `AnchorDecoder`, `NonMaxSuppression` | Encontrar la palma y quitar detecciones repetidas | REQ-02 |
| `RotatedRoi` | Recorte girado y vuelta a coordenadas de la imagen | REQ-02 |
| `LandmarkModel` | Los 21 puntos a partir del recorte | REQ-02 |
| `WindowsPointer` / `FakePointer` | Puntero real / falso para tests | REQ-03, RNF-13 |
| `TomlSettingsStore` | Leer y guardar ajustes | REQ-13 |
| `GlobalHotkey`, `TrayIcon` | Pausar y ver el estado | REQ-06 |

## 🔄 Comportamiento

- **Un fotograma, de la cámara al puntero:** [secuencia](diagramas/06-secuencia-fotograma.svg).
- **Estados del control:** [estados](diagramas/07-estados.svg). Arranca en pausa y todo error acaba en pausa.
- **Calibración:** [secuencia](diagramas/08-secuencia-calibracion.svg).

## 🔑 Decisiones

### Hilos

Cuatro hilos: captura, visión, ventana y tecla global. La ventana es el hilo principal. La tecla tiene el suyo, con su propio bucle de mensajes de Windows, para que la pausa funcione aunque la ventana se bloquee.

- **Sin colas.** Si la visión va lenta, se descarta el fotograma viejo. Una cola convertiría la lentitud en retardo creciente.
- **La pausa es una variable atómica** que se consulta justo antes de mover el puntero. La escribe el hilo de la tecla, así que funciona aunque la visión o la ventana estén ocupadas; como mucho se cuela un movimiento. Si otra aplicación ya usa esa tecla y no se puede registrar, el control no se activa y se pide elegir otra.

### Orden del cálculo

`punto del índice → mapeo → límites → filtro One Euro → transición → píxeles (de 0 a ancho-1 y de 0 a alto-1)`

- El filtro va **después** del mapeo, en coordenadas de pantalla de 0 a 1. Así `beta`, que depende de las unidades, no cambia al variar la resolución o la zona.
- El modelo recibe la imagen **sin espejo**, porque invertirla cambia mano izquierda por derecha. El espejo se aplica al mapear y al dibujar la vista previa, y se guarda por cámara, porque algunas ya entregan la imagen invertida. Qué mano devuelve cada modelo se comprueba en F0.1 y F2.5.
- **La homografía solo vale cerca de la zona calibrada.** Lejos de ella el denominador se acerca a cero o cambia de signo y el puntero saltaría al lado opuesto. Si no es válido, o el resultado no es un número finito, no se mueve.
- **El árbitro admite 3 px de diferencia** entre lo pedido y lo real, porque `SendInput` trabaja de 0 a 65535 y redondea.
- El instante es el de captura, no el de proceso: el filtro lo necesita para calcular bien la velocidad.

### Errores

`Result` con errores tipados en toda operación de cámara, modelo, puntero y disco. Sin `unwrap` ni `expect` fuera del arranque y los tests. Cada error que vea el usuario dice qué ha pasado y qué puede hacer.

### Privacidad y seguridad

La aplicación no abre conexiones de red. Los modelos se descargan al preparar el proyecto, con un script que comprueba su huella SHA-256. No pide permisos de administrador.

## ⏱ Presupuesto de latencia

| Tramo | Objetivo | Estado |
|---|---|---|
| Cámara, móvil, transmisión y pantalla | ≤ 55 ms | Sin medir: riesgo principal |
| Decodificar y convertir | ≤ 5 ms | Sin medir |
| Modelo | ≤ 20 ms (y ≤ 25 ms en P95) | Sin medir en este PC |
| Mapeo y puntero, en cómputo | ≤ 3 ms | Sin medir |
| Retardo del filtro en movimiento | ≤ 17 ms | Se ajusta con `beta` |
| **Total** | **≤ 100 ms** | RNF-02 |

Los valores son medianas, salvo donde se indica. El filtro no gasta tiempo de cálculo, pero **retrasa la señal**: un paso bajo de primer orden con corte `fc` retrasa unos `1/(2π·fc)`, es decir, 159 ms a 1 Hz, 32 ms a 5 Hz y 16 ms a 10 Hz. Por eso el corte tiene que subir cuando el dedo se mueve.

**Cómo se mide sin otra cámara.** El móvil ya hace de webcam, así que no puede filmar la escena. En su lugar, la pantalla cambia de negro a blanco, la cámara apunta a la pantalla y se mide cuánto tarda en llegar ese cambio. A 30 fps cada medida tiene hasta 33 ms de incertidumbre, así que se repite al menos 20 veces, con esperas irregulares de más de un segundo, y se da la mediana y el P95. Eso cubre pantalla, cámara y transmisión. Sumando el tiempo propio se obtiene el total, a falta del retardo del filtro, que se mide aparte con movimientos grabados.

## 🧠 Fases del modelo · [diagrama](diagramas/09-fases-modelo.svg)

El puntero **no requiere entrenamiento**. Entrenar solo entra en juego con los gestos, y solo si unas reglas sencillas no bastan.

| Fase | Versión | Qué se hace | Se pasa si |
|---|---|---|---|
| **M0** Medir | v0.1 (F0) | Ejecutar el modelo oficial sobre grabaciones propias | Detección ≥ 95 % (REQ-02) y tiempo dentro de RNF-05 |
| **M1** Convertir | v0.1 (F2) | Ejecutar la versión ONNX en Rust y compararla, imagen a imagen, con la oficial | La punta del índice difiere ≤ 2 px de mediana y ≤ 5 px en P95, a 1280×720. Además, en vídeo, con el recorte reutilizado, el temblor no supera en más del 10 % al oficial |
| **M2** Reglas | v0.2 | Gestos por distancias y ángulos entre puntos, con confirmación durante varios fotogramas | ≥ 95 % de gestos acertados y ≤ 1 falso por minuto |
| **M3** Datos | v0.2, si M2 falla | Reunir ejemplos de varias personas: señalar, pinza, palma, puño y **ninguno** | Al menos 5 personas y todas las clases cubiertas |
| **M4** Entrenar | v0.2, si M2 falla | Regresión logística como base y después una red pequeña sobre los 21 puntos | Mejora a M2 en personas que no estaban en el entrenamiento |
| **M5** Integrar | v0.2, si M4 gana | Exportar a ONNX y añadirlo detrás de una interfaz | Cumple RNF-05 |

Reglas para M3 y M4:

- **Entrada:** no son imágenes, sino los 21 puntos centrados en la muñeca, escalados por el tamaño de la palma y con la mano izquierda reflejada. Con eso basta un modelo diminuto y pocos datos.
- **Separar por persona, no por fotograma.** Dos fotogramas seguidos son casi iguales: si uno entrena y el otro evalúa, el resultado sale falsamente bueno. Con pocas personas se entrena dejando fuera a una cada vez y se dan los resultados de cada una; con cinco, una mejora pequeña puede ser casualidad.
- **La clase «ninguno» será la más frecuente.** Un modelo que siempre dijera «ninguno» acertaría mucho sin servir de nada. Por eso se mira F1 por clase, la matriz de confusión y los falsos clics por minuto, no solo el porcentaje de aciertos.
- **Datos públicos:** [HaGRIDv2](https://github.com/hukenovs/hagrid) es la opción principal (variante de CC BY-SA 4.0; hay que leer su licencia antes). FreiHAND e InterHand no permiten uso comercial.
- Reentrenar el modelo de los 21 puntos **no está previsto**: exige muchos más datos y no hay indicio de que haga falta.

## 🔗 Integraciones externas

Ninguna en ejecución. Al preparar el proyecto: crates.io, PyPI y los modelos de [OpenCV Zoo](https://github.com/opencv/opencv_zoo).

## 🤖 Arnés del agente

- **Contexto:** `CLAUDE.md` y `AGENTS.md` remiten a `dbv-specs-ops/`. Sin MCP propios.
- **Límite:** un agente no enciende la cámara ni mueve el puntero real sin que Dario lo pida; los tests usan `ReplaySource` y `FakePointer`.
- **Comprobaciones:** nivel mínimo. `cargo fmt`, `cargo clippy` y `cargo test` antes de cada commit con código.
