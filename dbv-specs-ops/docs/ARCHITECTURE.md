# 🏗 Arquitectura técnica: SR Clicker

> **Fase:** `/plan` (planificación técnica)
> **Estado:** Aprobado por Dario el 2026-12-26
> **Última revisión:** 2026-12-26
> Razones y fuentes en [INVESTIGACION.md](INVESTIGACION.md). Los diagramas (`.puml`) y sus imágenes (`.svg`) están en [diagramas/](diagramas/).

---

## 🛠 Stack

Criterio: usar lo que ya existe antes de programarlo.

| Capa | Tecnología | Por qué |
| --- | --- | --- |
| Lenguaje | Python 3.12 | MediaPipe oficial |
| Mano | `mediapipe`, Hand Landmarker en modo en directo | Ya entrenado; hace detección, seguimiento y descarte de fotogramas |
| Cámara y homografía | OpenCV | Lo instala `mediapipe` |
| Suavizado | `OneEuroFilter` | Librería de los autores del filtro |
| Puntero y tecla global | `SendInput` y `RegisterHotKey`, con `ctypes` | Sin instalar nada; la tecla no espía el teclado |
| Ventana y bandeja | `PySide6-Essentials` | Vídeo, bandeja y pantalla completa. Elegida por Dario el 2026-12-26; añade unos 57 MB |
| Ajustes | JSON validado a mano | Son cinco datos: no compensa añadir `pydantic`. Un fichero dañado no impide arrancar |
| Tests | `pytest` | — |

Versiones en `project.config.md`. Rust queda descartado para v0.1 (REJECTED-04 en `memory.md`).

## 📂 Estructura prevista

```text
sr-clicker/
├── pyproject.toml
├── lab/                  # F0: medir cámara, modelo y puntero
├── models/               # Script de descarga y huella; el modelo no se versiona
├── src/sr_clicker/
│   ├── domain/           # Cálculo del puntero. Sin cámara, modelo ni Windows
│   ├── application/      # Bucle de control, calibración, métricas y puertos
│   ├── infrastructure/   # OpenCV, MediaPipe, SendInput, JSON, tecla y rutas del paquete
│   └── ui/               # Ventana
├── tests/                # Con grabaciones y puntero falso
└── dbv-specs-ops/
```

**Regla de dependencias:** `ui` e `infrastructure` conocen a `application`, y esta a `domain`. `domain` no conoce a nadie: solo hace cálculos, y para ellos puede usar `numpy`, `OneEuroFilter` y la homografía de OpenCV. Así el puntero se prueba sin cámara (RNF-13).

En los diagramas, «interfaz» es un `Protocol` de Python y los `<<valor>>` son `dataclass` inmutables.

## 🧩 Clases y responsabilidades

### Dominio · [diagrama](diagramas/03-clases-dominio.svg)

| Clase | Responsabilidad | Requisitos |
|---|---|---|
| `HandObservation` | Los 21 puntos en la imagen y en 3D, mano y confianza. El instante de captura va aparte, porque también hace falta cuando no hay mano | REQ-02 |
| `ImagePoint`, `ScreenNorm`, `ScreenPx` | Tres tipos distintos para no mezclar coordenadas de imagen, de pantalla de 0 a 1 y píxeles | REQ-03 |
| `FingerReader` | De los 21 puntos en 3D a dedos levantados, con margen entre subir y bajar para no parpadear | REQ-12, REQ-15 |
| `FingerState` | Qué dedos están levantados y si eso es señalar: índice arriba, corazón y anular abajo. No mira pulgar ni meñique | REQ-12, REQ-15 |
| `GestureInterpreter` *(v0.2)* | De dedos levantados a botones, según lo que elija el usuario; suelta los botones ante cualquier pausa | REQ-15, REQ-18 |
| `FistScroller` *(v0.2)* | Del puño cerrado a giro de rueda, con el origen donde se cerró y una zona quieta alrededor. Con `inverted`, al revés | REQ-19 |
| `RockSwitch` *(v0.2)* | Índice y meñique arriba enseñando el dorso: una orden por gesto | REQ-20 |
| `PointerMapper` | Interfaz: de punto de imagen a pantalla | REQ-03 |
| `ZoneMapper` | Zona rectangular por defecto | REQ-08 |
| `HomographyMapper` | Zona calibrada con cuatro esquinas; rechaza puntos fuera de su rango válido | REQ-09 |
| `PointSmoother` | Un `OneEuroFilter` de la librería para cada eje, más una holgura de 8 px que calla el temblor pequeño | REQ-04 |
| `Reacquisition` | Transición de 150 ms al recuperar la mano | REQ-05 |
| `HandPresence` | Tres fotogramas seguidos para empezar y 150 ms de margen antes de dar la mano por perdida | REQ-05 |
| `CursorArbiter` | Compara la posición pedida con la real: es nuestra, la movió el ratón o Windows la bloqueó | REQ-07, R6 |
| `ControlStateMachine` | Estados y transiciones válidas | REQ-05, REQ-06, REQ-07 |
| `PointerController` | Reúne lo anterior: recibe una mano y devuelve «mover a» o «no mover» | REQ-03 |

### Aplicación e interfaz · [diagrama](diagramas/04-clases-aplicacion.svg)

| Clase | Responsabilidad | Requisitos |
|---|---|---|
| `ControlLoop` | Hilos y paso de cada fotograma; ante un error o imagen congelada, pausa | REQ-01, REQ-03, REQ-06, RNF-05, RNF-09 |
| `UiSnapshot` | Copia de solo lectura para pintar la ventana | REQ-10 |
| `CalibrationSession` | Objetivos, muestras y validación | REQ-09 |
| `MetricsRecorder` | Tiempos, temblor y CSV | REQ-11 |
| `FittsTest` | Prueba de puntería | REQ-11, RNF-03, RNF-04 |
| `Settings` | Zona, espejo, clics, dedos, calibración, gestos encendidos y su sentido, tema y cámara, siempre validados al cargar | REQ-13, REQ-18 a REQ-22 |
| `CalibrationProfile` | Calibración unida a su cámara y resolución | REQ-09 |
| `SrClickerApp`, `Tray` | Une las piezas; un solo camino para salir; la bandeja y la tecla | REQ-06, REQ-13 |
| `MainWindow` | Tres páginas (inicio, cámara y ayuda), y la única que da órdenes al bucle y cambia los ajustes | REQ-06, REQ-10 |
| `StartView` | Cámaras conectadas y «Empezar». Hasta entonces nada enciende la cámara | REQ-22, RNF-08 |
| `Stage`, `PreviewView` | La cámara a toda la ventana con la mano y la zona, y la barra y el panel colocados encima | REQ-08, REQ-10 |
| `GesturesPanel`, `ZonePanel`, `SettingsPanel` | Muestran y avisan con señales; no deciden | REQ-08, REQ-18 a REQ-22 |
| `HelpView` | Cómo se usa, según los ajustes de ese momento | REQ-23 |
| `CalibrationView` | Pantalla completa de la calibración | REQ-09 |
| `Palette`, `set_appearance`, `follow_system` (`ui/theme.py`) | Los dos temas y cuál está puesto | REQ-21, RNF-12 |
| `Pose`, `paint_hand` (`ui/hand_art.py`) | Las manos dibujadas, a partir de los 21 puntos de manos reales; las usan el inicio, los gestos, la ayuda y los iconos | REQ-10 |

### Infraestructura · [diagrama](diagramas/05-clases-infraestructura.svg)

| Clase | Responsabilidad | Requisitos |
|---|---|---|
| `OpenCvCamera` | Cámara real. En los tests, una falsa. Si no abre, distingue el bloqueo de privacidad de Windows. Busca su número por el nombre cada vez que abre | REQ-01, REQ-22, RNF-13 |
| `camera_names` | Los nombres de las cámaras, por DirectShow y sin encenderlas, en el orden de OpenCV | REQ-22 |
| `MediaPipeHandTracker` | Envía fotogramas a MediaPipe, convierte su respuesta en `HandObservation` y elige la mano preferente | REQ-02, REQ-14 |
| `WindowsPointer` | Puntero y botones reales. En los tests, uno falso | REQ-03, RNF-13 |
| `JsonSettingsStore` | Leer y guardar ajustes en `%APPDATA%\SR Clicker\ajustes.json`. Cada uno se valida por separado | REQ-13 |
| `GlobalHotkey` | Pausar desde cualquier programa | REQ-06 |

## 🔄 Comportamiento

- **Un fotograma, de la cámara al puntero:** [secuencia](diagramas/06-secuencia-fotograma.svg).
- **Estados del control:** [estados](diagramas/07-estados.svg). Arranca en pausa y todo error acaba en pausa.
- **Calibración:** [secuencia](diagramas/08-secuencia-calibracion.svg).

## 🔑 Decisiones

### Hilos

- **Captura:** lee la cámara y entrega cada fotograma a MediaPipe con `detect_async`. En pausa no lo entrega, así que el modelo no trabaja.
- **MediaPipe:** responde en su propio hilo. Ahí se calcula y se mueve el puntero.
- **Ventana:** el hilo principal. Solo pregunta al bucle cómo va (`snapshot`, 30 veces por segundo; 4 si está oculta). F8 no pasa por ella.
- **Tecla global:** un hilo con su bucle de mensajes de Windows, para que la pausa funcione aunque la ventana se bloquee.

Reglas:

- **Sin colas propias.** Si MediaPipe va ocupado, descarta fotogramas él mismo. Una cola convertiría la lentitud en retardo creciente.
- **Vigilante:** un cuarto hilo comprueba cada 50 ms que llegan imágenes nuevas (500 ms) y que el modelo contesta (1,5 s). Hace falta porque `read()` puede no volver nunca si la cámara desaparece.
- **Una imagen idéntica a la anterior no cuenta como nueva:** una cámara de verdad siempre tiene ruido. Para dar la cámara por recuperada hacen falta 10 seguidas, porque Iriun puede mostrar un cartel fijo.
- **Al recuperarse queda en pausa.** Nunca vuelve a controlar solo. Durante el segundo siguiente a pararse solo, F8 no activa: quien la pulsa entonces quería pausar.
- **Soltar un botón se confirma.** Con una ventana de administrador delante, Windows ignora la orden y no lo dice: el vigilante la repite hasta verlo suelto con una ventana normal delante.
- **La pausa es un `threading.Event`** que se consulta justo antes de mover el puntero; como mucho se cuela un movimiento. Si otra aplicación ya usa la tecla y no se puede registrar, el control no se activa y se pide elegir otra.
- **El GIL** (Python solo ejecuta código Python en un hilo a la vez) no debería estorbar: la cámara, el modelo y Windows trabajan en código nativo, fuera de él. Se comprueba en F0 y F2.

### Orden del cálculo

`punto del índice → mapeo → límites → filtro One Euro → holgura → transición → píxeles (de 0 a ancho-1 y de 0 a alto-1)`

- El filtro va **después** del mapeo, en coordenadas de pantalla de 0 a 1. Así `beta`, que depende de las unidades, no cambia al variar la resolución o la zona.
- El modelo recibe la imagen **sin espejo**, porque invertirla cambia mano izquierda por derecha. El espejo se aplica al mapear y al dibujar la vista previa, y se guarda por cámara, porque algunas ya entregan la imagen invertida. MediaPipe 1.5 documenta que con la imagen en espejo la mano sale cambiada; se comprueba con Iriun en F0.1.
- **Calibrar** es un estado propio del bucle: el modelo mira la mano, pero nada mueve el puntero. `CalibrationSession` no sabe de hilos: la ventana le pasa lo último que se ha visto, con su instante.
- **La homografía solo vale cerca de la zona calibrada.** Lejos de ella el denominador se acerca a cero o cambia de signo y el puntero saltaría al lado opuesto. Si no es válido, o el resultado no es un número finito, no se mueve.
- **El árbitro admite 3 px de diferencia** entre lo pedido y lo real, porque `SendInput` trabaja de 0 a 65535 y redondea.
- **Si el píxel no cambia, no se envía nada.** Repetirlo devolvería a su sitio un ratón que se mueve despacio y el usuario no recuperaría el mando.
- **Confianza baja:** la descarta el propio modelo con sus umbrales, en `MediaPipeHandTracker` (F2). El dominio solo rechaza puntos que no sean números finitos.
- **Un botón del ratón pulsado también cede el control.** Los clics propios se descuentan, o el programa se cedería el control a sí mismo.
- El instante es el de captura, no el de proceso: el filtro lo necesita para calcular bien la velocidad.

### Errores

`Ok` o `Err` tipados en toda operación de cámara, modelo, puntero y disco, como pide dbv. Sin `except` genéricos. Cada error que vea el usuario dice qué ha pasado y qué puede hacer.

### Privacidad y seguridad

La aplicación no abre conexiones de red. Por eso `mediapipe` está fijado en la 0.10.21: la 1.5.0 envía estadísticas de uso a Google al cerrar el modelo, y no ofrece cómo apagarlo. `test_no_network.py` falla si una versión trae ese componente o se conecta. El modelo se descarga al preparar el proyecto, con un script que comprueba su huella SHA-256. No pide permisos de administrador.

## ⏱ Presupuesto de latencia

| Tramo | Objetivo | Estado |
|---|---|---|
| Cámara, móvil, transmisión y pantalla | ≤ 55 ms | **220 ms por Wi-Fi: no se cumple.** USB sin medir |
| Decodificar y convertir | ≤ 5 ms | Sin medir |
| Modelo | ≤ 20 ms (y ≤ 25 ms en P95) | 17,3 y 21,9 ms, con una foto en movimiento |
| Mapeo y puntero, en cómputo | ≤ 3 ms | Sin medir |
| Retardo del filtro en movimiento | ≤ 17 ms | Se ajusta con `beta` |
| **Total** | **≤ 100 ms** | RNF-02 |

Medidas en [MEDICIONES.md](MEDICIONES.md). Los valores son medianas, salvo donde se indica. El filtro no gasta tiempo de cálculo, pero **retrasa la señal**: un paso bajo de primer orden con corte `fc` retrasa unos `1/(2π·fc)`, es decir, 159 ms a 1 Hz, 32 ms a 5 Hz y 16 ms a 10 Hz. Por eso el corte tiene que subir cuando el dedo se mueve.

**Cómo se mide sin otra cámara.** El móvil ya hace de webcam, así que no puede filmar la escena. En su lugar, la pantalla cambia de negro a blanco, la cámara apunta a la pantalla y se mide cuánto tarda en llegar ese cambio. A 30 fps cada medida tiene hasta 33 ms de incertidumbre, así que se repite al menos 20 veces, con esperas irregulares de más de un segundo, y se da la mediana y el P95. Eso cubre pantalla, cámara y transmisión. Sumando el tiempo propio se obtiene el total, a falta del retardo del filtro, que se mide aparte con movimientos grabados.

## 🧠 Fases del modelo · [diagrama](diagramas/09-fases-modelo.svg)

El puntero **no requiere entrenamiento**. Entrenar solo entra en juego con los gestos, y solo si unas reglas sencillas no bastan.

| Fase | Versión | Qué se hace | Se pasa si |
|---|---|---|---|
| **M0** Medir | v0.1 (F0) | Ejecutar el modelo oficial sobre grabaciones propias | Detección ≥ 95 % (REQ-02) y tiempo dentro de RNF-05 |
| **M1** Reglas | v0.2 | Detectar pulgar y meñique levantados por distancias y ángulos, con confirmación durante varios fotogramas | Se cumple REQ-15 |
| **M2** Datos | v0.2, si M1 falla | Reunir ejemplos de varias personas: señalar, señalar con pulgar, señalar con meñique y **ninguno** | Al menos 5 personas y todas las clases cubiertas |
| **M3** Entrenar | v0.2, si M1 falla | Regresión logística como base y después una red pequeña sobre los 21 puntos | Mejora a M1 en personas que no estaban en el entrenamiento |
| **M4** Integrar | v0.2, si M3 gana | Añadirlo detrás de la misma interfaz que las reglas | Cumple RNF-05 y REQ-15 |

Reglas para M2 y M3:

- **Entrada:** no son imágenes, sino los 21 puntos centrados en la muñeca, escalados por el tamaño de la palma y con la mano izquierda reflejada. Con eso basta un modelo diminuto y pocos datos.
- **Separar por persona, no por fotograma.** Dos fotogramas seguidos son casi iguales: si uno entrena y el otro evalúa, el resultado sale falsamente bueno. Con pocas personas se entrena dejando fuera a una cada vez y se dan los resultados de cada una; con cinco, una mejora pequeña puede ser casualidad.
- **La clase «ninguno» será la más frecuente.** Un modelo que siempre dijera «ninguno» acertaría mucho sin servir de nada. Por eso se mira F1 por clase, la matriz de confusión y los falsos clics por minuto, no solo el porcentaje de aciertos.
- **Datos públicos:** [HaGRIDv2](https://github.com/hukenovs/hagrid) es la opción principal (variante de CC BY-SA 4.0; hay que leer su licencia antes). FreiHAND e InterHand no permiten uso comercial.
- Reentrenar el modelo de los 21 puntos **no está previsto**: exige muchos más datos y no hay indicio de que haga falta.

## 🖱 Clics en v0.2

Pulgar levantado, botón izquierdo; meñique levantado, botón derecho; ambos se podrán cambiar. No se construye en v0.1, pero condiciona el diseño desde ahora:

- La pose de señalar **no mira** el pulgar ni el meñique. Si exigiera tenerlos recogidos, cada clic pararía el puntero.
- Separar «qué dedos están levantados» (`FingerState`) de «qué hace cada uno» (`GestureInterpreter`) es lo que permite personalizarlo.
- Un botón pulsado nunca puede quedarse así: pausa, pérdida de la mano, cesión al ratón y errores lo sueltan.
- **Medido en F0.7:** pulgar y meñique se distinguen con una distancia cada uno (umbrales de partida 0,55 y 1,3) y 2 fotogramas de confirmación. También vale un cambio rápido: en dos toques seguidos el dedo no baja del todo.
- **El clic se coloca donde estaba el puntero 0,25 s antes** de confirmarse, porque levantar el dedo lo desvía. Hace falta un historial corto de posiciones.
- **Los dos dedos levantados a la vez no hacen clic:** es una mano que se abre, no un gesto. Cada dedo queda bloqueado hasta que se baje, y mientras no estorba al otro.
- **Clavado mientras se pulsa:** el puntero no sigue al dedo hasta que se aleja 60 px; entonces arrastra. Los primeros 0,25 s no cuentan, porque el propio gesto da un tirón. Así un clic normal no se convierte en un arrastre.
- **Doble clic:** dos toques (hasta 0,8 s pulsado) separados por 1 s como mucho y a menos de 100 px; el segundo cae donde el primero. En el primer medio segundo no se mira la distancia, porque lo que se mueve es el propio gesto. También se puede dar a un dedo la acción «Doble clic», que lo hace de una vez. Windows solo da medio segundo; si ya pasó, se envía un clic de más pegado al segundo. Se descartó ampliar el tiempo de Windows porque cambia un ajuste del sistema. Coste: dos clics sueltos en el mismo sitio y muy seguidos pueden contar como tres.
- **Adelantado al programa de prueba** (2026-12-26, a petición de Dario): `GestureInterpreter` ya existe y `lab/puntero.py` lo usa. La acción de cada dedo se elige en `GesturesPanel` (REQ-18).

## ✊ Gestos de la mano entera

- **Puño (REQ-19):** se envían giros de rueda, no el botón central, que además abriría enlaces o cerraría pestañas. La distancia se mide en palmas, para que dé igual lo cerca que esté la mano. Espera 0,2 s cerrado antes de empezar.
- **El puntero vuelve atrás al cerrar el puño:** la rueda actúa donde está el puntero y al doblar el índice este baja. Se lleva a donde estaba 0,25 s antes de dejar de señalar.
- **Rock (REQ-20) con el dorso:** con la palma sería la misma postura que el clic del meñique. Se intentó separarlos por cómo se llega a ella (REJECTED-07). Girar la mano sí se ve: los nudillos cambian de lado.
- **No se mira qué mano dice el modelo que es,** porque con el dorso puede confundirse: se compara con el lado al que miran los nudillos cuando esa persona señala medio segundo seguido; para cambiar lo aprendido hacen falta tres, porque con el dorso también se señala un momento. Si aún no ha señalado, la mano faltó más de un segundo o la muñeca salta de sitio (es la otra mano), se usa la que diga el modelo. De canto no se pulsa ni se abre nada.
- **Ante la duda, no es un rock:** al activar, tras un parón o si hay un botón pulsado, hay que soltar la postura antes. Un segundo Windows+Tab cerraría la vista. Con el ratón al mando se sigue mirando la mano, sin hacer nada.
- Windows+Tab se manda en una sola llamada, con las cuatro pulsaciones; si Windows la rechaza, se suelta la tecla Windows igualmente.

## 🔗 Integraciones externas

Ninguna en ejecución. Al preparar el proyecto: PyPI y el modelo oficial de MediaPipe.

## 🤖 Arnés del agente

- **Contexto:** `CLAUDE.md` y `AGENTS.md` remiten a `dbv-specs-ops/`. Sin MCP propios.
- **Límite:** un agente no enciende la cámara ni mueve el puntero real sin que Dario lo pida; los tests usan `ReplaySource` y `FakePointer`.
- **Comprobaciones:** nivel mínimo. `pytest` y `dbv-lint.py` antes de cada commit con código.
