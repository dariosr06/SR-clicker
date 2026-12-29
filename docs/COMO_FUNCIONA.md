# Cómo funciona SR Clicker

SR Clicker mueve el puntero de Windows con la mano delante de una cámara. Este documento explica el software por dentro y por qué se eligió cada tecnología.

**En cuatro frases:** una cámara da imágenes. MediaPipe, un modelo ya entrenado, encuentra 21 puntos de la mano en cada una. El código de este proyecto decide con esos puntos si estás señalando, dónde y qué gesto haces. Después se lo pide a Windows como si fuera un ratón.

1. [La idea completa](#1-la-idea-completa)
2. [Capas del código](#2-capas-del-código)
3. [Qué pasa en cada imagen](#3-qué-pasa-en-cada-imagen)
4. [Del dedo al píxel](#4-del-dedo-al-píxel)
5. [Gestos y clics](#5-gestos-y-clics)
6. [Quién manda en el puntero](#6-quién-manda-en-el-puntero)
7. [Hilos y fallos](#7-hilos-y-fallos)
8. [Tecnologías: qué se eligió y por qué](#8-tecnologías-qué-se-eligió-y-por-qué)
9. [Otras decisiones de diseño](#9-otras-decisiones-de-diseño)
10. [Cómo se prueba](#10-cómo-se-prueba)
11. [Resultados y límites](#11-resultados-y-límites)

## 1. La idea completa

```mermaid
flowchart LR
    CAM["Cámara<br>1280×720"] --> CV["OpenCV<br>lee la imagen"]
    CV --> MP["MediaPipe<br>21 puntos de la mano"]
    MP --> DOM["Dominio de SR Clicker<br>pose, posición y gestos"]
    DOM --> WIN["Windows<br>SendInput"]
    WIN --> PC["Puntero, clics<br>y rueda"]
    DOM -.-> UI["Ventana PySide6<br>imagen, mano y estado"]
```

| Lo que ya existía | Lo que hace este proyecto |
|---|---|
| El modelo que encuentra la mano (MediaPipe) | Decidir si la mano está señalando y qué dedos están levantados |
| La lectura de la cámara y el cálculo de la homografía (OpenCV) | Llevar el dedo a la pantalla y la calibración guiada |
| El filtro One Euro, de sus autores | Ajustarlo con medidas y añadir una holgura contra el temblor pequeño |
| Las funciones de Windows para mover el ratón | Clics, doble clic, arrastre, desplazamiento y ceder el mando al ratón físico |

No se ha entrenado ningún modelo. Los gestos se reconocen con reglas geométricas, porque en las medidas bastaron.

## 2. Capas del código

```mermaid
flowchart TD
    UI["<b>ui</b><br>ventana, bandeja, calibración, ayuda<br>une las piezas en app.py"]
    INF["<b>infrastructure</b><br>OpenCvCamera, MediaPipeHandTracker,<br>WindowsPointer, GlobalHotkey, JsonSettingsStore"]
    APP["<b>application</b><br>ControlLoop, CalibrationSession,<br>puertos y ajustes"]
    DOM["<b>domain</b><br>PointerController, FingerReader,<br>GestureInterpreter, CursorArbiter…"]
    UI --> INF
    UI --> APP
    INF -->|cumple los puertos| APP
    INF --> DOM
    APP --> DOM
```

Las flechas indican quién conoce a quién. El dominio no conoce a nadie: no sabe que existen una cámara, MediaPipe, Windows ni una ventana.

`application/ports.py` define lo que el bucle necesita del exterior con `Protocol` de Python:

```mermaid
classDiagram
    class ControlLoop {
        start()
        toggle()
        snapshot()
    }
    class FrameSource {
        <<puerto>>
        open()
        next_frame()
    }
    class HandTracker {
        <<puerto>>
        start(on_hand)
        submit(frame)
    }
    class PointerDevice {
        <<puerto>>
        move_to(px)
        button(action)
        scroll(units)
    }
    class PointerController {
        update(hand, cursor, now)
    }
    ControlLoop --> FrameSource
    ControlLoop --> HandTracker
    ControlLoop --> PointerDevice
    ControlLoop --> PointerController
    FrameSource <|.. OpenCvCamera
    HandTracker <|.. MediaPipeHandTracker
    PointerDevice <|.. WindowsPointer
```

**Para qué sirve:** en los tests, la cámara, el modelo y el ratón son falsos, así que todo se prueba sin encender nada ni mover el puntero de verdad. Y cambiar de modelo o de cámara toca un solo fichero.

## 3. Qué pasa en cada imagen

```mermaid
sequenceDiagram
    participant C as Hilo de captura
    participant M as MediaPipe
    participant L as ControlLoop
    participant P as PointerController
    participant W as Windows
    C->>C: lee la imagen y apunta la hora
    C->>M: detect_async(imagen, hora)
    Note over M: si va ocupado, descarta imágenes
    M->>L: 21 puntos y la hora de captura
    L->>W: ¿dónde está el puntero?
    W-->>L: posición y botones del usuario
    L->>P: update(mano, puntero, hora)
    P-->>L: MoveTo o Hold, con clics o rueda
    L->>L: ¿sigue activo?
    L->>W: SendInput
```

- **La hora viaja con la imagen.** El filtro necesita la velocidad real del dedo, y esa depende de cuándo se captó la imagen, no de cuándo se procesó.
- **No hay colas propias.** Si el modelo no da abasto, se pierden imágenes. Con una cola, el puntero iría cada vez más tarde.
- **La pausa se consulta justo antes de mover.** Al pulsar F8 se cuela, como mucho, un movimiento.
- **El dominio devuelve una orden, no la ejecuta.** `PointerController` contesta `MoveTo` o `Hold`, y es el bucle quien habla con Windows.

## 4. Del dedo al píxel

```mermaid
flowchart LR
    A["Punta del índice<br>imagen, de 0 a 1"] --> B["Mapeo<br>zona u homografía"]
    B --> C["Filtro<br>One Euro"]
    C --> D["Holgura<br>de 8 px"]
    D --> E["Transición<br>de 150 ms al volver"]
    E --> F["Píxel<br>de la pantalla"]
```

**Posición absoluta.** Un rectángulo de la imagen equivale a toda la pantalla: la esquina del rectángulo es la esquina de la pantalla. Por defecto ocupa la mitad central y se puede mover y cambiar de tamaño.

**Calibración.** Si la cámara mira de lado, el rectángulo se ve como un trapecio. El usuario señala las cuatro esquinas y con ellas se calcula una homografía, una matriz de 3×3 que deshace esa perspectiva:

```text
x = (a·u + b·v + c) / (g·u + h·v + 1)
y = (d·u + e·v + f) / (g·u + h·v + 1)
```

Lejos de la zona calibrada el denominador se acerca a cero y el puntero saltaría al lado contrario. Ahí el código no devuelve posición y el puntero se queda quieto.

```mermaid
sequenceDiagram
    actor U as Usuario
    participant V as Ventana de calibración
    participant S as CalibrationSession
    participant H as HomographyMapper
    loop Cuatro esquinas
        V->>U: señala esta esquina
        U->>V: mantiene el dedo quieto 1 s
        V->>S: posiciones vistas
        S->>S: guarda la mediana
    end
    S->>H: from_corners(cuatro puntos)
    H-->>S: matriz, o el motivo por el que no vale
    V->>U: lleva el puntero al centro
    S->>S: a 60 px o menos durante 1 s: vale
```

**Temblor.** Un filtro normal obliga a elegir: si suaviza mucho, el puntero llega tarde. One Euro cambia según la velocidad:

```text
corte = 1 Hz + 15 · velocidad
```

Con el dedo lento filtra mucho; con el dedo rápido, casi nada. Después va la holgura, como una cuerda de 8 píxeles entre el dedo y el puntero: mientras no se tensa, el puntero no se mueve.

**Por qué el filtro va después del mapeo:** así trabaja en coordenadas de pantalla de 0 a 1, y su ajuste no depende de la resolución ni del tamaño de la zona.

## 5. Gestos y clics

### Saber qué dedos están levantados

MediaPipe da cada punto también en 3D. Se usa el 3D porque, al señalar a la pantalla, el dedo apunta hacia la cámara y en la imagen parece corto.

| Dedo | Medida | Se levanta | Se baja |
|---|---|---|---|
| Índice | Ángulo en la articulación | más de 135° | menos de 120° |
| Corazón y anular | Ángulo en la articulación | más de 135° | menos de 115° |
| Corazón, si tiene una acción | Ángulo en la articulación | más de 105° | menos de 90° |
| Pulgar | Separación, en proporción a la palma | más de 0,60 | menos de 0,45 |
| Meñique | Distancia de la punta a la muñeca, en proporción a la de su nudillo | más de 1,20 | menos de 1,05 |

Hay dos umbrales por dedo (**histéresis**) para que no parpadee cuando está justo en el límite. En el pulgar y el meñique también cuenta un cambio rápido, porque en un doble clic el dedo no llega a bajar del todo.

### De dedos a acciones

```mermaid
flowchart TD
    H["Mano detectada"] --> R{"¿Índice y meñique arriba,<br>con el dorso?"}
    R -->|sí, 0,3 s| TV["Windows+Tab, una vez"]
    R -->|no| S{"¿Índice arriba,<br>corazón y anular abajo?"}
    S -->|sí| MV["Mueve el puntero"]
    MV --> N{"¿Cuántos dedos<br>con acción arriba?"}
    N -->|uno, 2 imágenes seguidas| CL["Pulsa su botón"]
    N -->|dos o más| NO["No pulsa: la mano<br>se está abriendo"]
    S -->|no| F{"¿Puño con la palma<br>hacia la cámara?"}
    F -->|sí, 0,2 s| SC["Gira la rueda"]
    F -->|no| Q["No hace nada"]
```

### El problema del clic

Levantar el pulgar mueve toda la mano, así que el puntero se desvía justo al hacer clic. Con el pulgar, el desvío mediano medido era de 30 px. La solución es **pulsar donde estaba el puntero 0,25 s antes**, que lo baja a 5 px.

```mermaid
stateDiagram-v2
    [*] --> Libre
    Libre --> Clavado: levanta el dedo<br>pulsa donde apuntaba 0,25 s antes
    Clavado --> Arrastrando: se aleja más de 60 px
    Clavado --> Espera: baja el dedo<br>suelta el botón
    Arrastrando --> Espera: baja el dedo<br>suelta el botón
    Espera --> Clavado: otro toque antes de 1 s y a menos de 100 px<br>doble clic
    Espera --> Libre: 0,7 s o se aleja
```

**Doble clic.** Windows da medio segundo entre dos clics por defecto y con la mano se tarda más. SR Clicker acepta hasta un segundo. Si para Windows ya es tarde, envía un clic extra pegado al segundo, sin tocar los ajustes del sistema.

**Desplazar.** Funciona como el botón central del ratón: donde cierras el puño es el origen y, cuanto más te alejas, más rápido va. La distancia se mide en palmas, para que dé igual lo cerca que estés.

## 6. Quién manda en el puntero

```mermaid
stateDiagram-v2
    [*] --> Pausado
    Pausado --> Buscando: F8
    Buscando --> Controlando: 3 imágenes seguidas señalando
    Controlando --> Buscando: sin señalar 0,15 s
    Buscando --> CedidoAlRaton: se usa el ratón
    Controlando --> CedidoAlRaton: se usa el ratón
    CedidoAlRaton --> Buscando: 1 s sin usarlo
    Pausado --> Calibrando: calibrar
    Calibrando --> Pausado: termina o cancela
    Buscando --> Pausado: F8
    Controlando --> Pausado: F8 o fallo
    CedidoAlRaton --> Pausado: F8
```

El estado de fallo existe por separado y siempre termina en pausa: ningún error puede dejar la mano controlando el PC.

**Cómo sabe que has tocado el ratón.** Windows no lo dice directamente. `CursorArbiter` compara dónde pidió poner el puntero con dónde está ahora:

```mermaid
flowchart TD
    Q["¿Dónde está el puntero?"] --> A{"¿Donde lo pedí?<br>(±3 px)"}
    A -->|sí| O["Lo moví yo"]
    A -->|no| B{"¿Donde estaba<br>antes de pedirlo?"}
    B -->|sí| X["Windows no me deja:<br>ventana de administrador"]
    B -->|no| M["Lo movió el ratón:<br>cede el mando"]
```

## 7. Hilos y fallos

```mermaid
flowchart LR
    subgraph P["Un solo proceso"]
        V["<b>Ventana</b><br>pregunta el estado<br>30 veces por segundo"]
        C["<b>Captura</b><br>lee la cámara"]
        M["<b>MediaPipe</b><br>calcula y mueve"]
        G["<b>Vigilante</b><br>cada 50 ms"]
        T["<b>Tecla F8</b><br>mensajes de Windows"]
    end
    C -->|imagen| M
    G -->|¿llegan imágenes?| C
    G -->|¿contesta?| M
    T -->|activa o pausa| M
    M -->|copia del estado| V
```

- **Vigilante.** Leer la cámara puede quedarse bloqueado para siempre si se desconecta. Un hilo aparte pausa el control si pasa medio segundo sin imágenes nuevas o si el modelo tarda más de 1,5 s en contestar.
- **Imagen congelada.** Una cámara real siempre tiene algo de ruido, así que dos imágenes idénticas significan que se ha quedado parada.
- **F8 tiene su propio hilo.** Funciona aunque la ventana esté bloqueada. Si otro programa ya usa esa tecla, el control no se puede activar: sin forma de pausar, no se empieza.
- **Botones.** Cualquier pausa, fallo o pérdida de la mano suelta los botones pulsados.
- **El GIL** de Python solo deja ejecutar código Python en un hilo a la vez. Aquí estorba poco, porque la mayor parte del trabajo lo hacen MediaPipe y OpenCV en código nativo.
- **Errores previstos.** Las operaciones que pueden fallar devuelven `Ok` o `Err` con un mensaje para el usuario, en lugar de lanzar excepciones.

## 8. Tecnologías: qué se eligió y por qué

El criterio fue usar lo que ya existe antes de programarlo, y medir antes de construir.

| Necesidad | Elegido | Alternativas | Motivo | Coste que se acepta |
|---|---|---|---|---|
| Lenguaje | **Python 3.12** | Rust | MediaPipe no tiene versión oficial para Rust: habría que reprogramar la detección de la palma, el recorte y el seguimiento. Y Rust no acelera el modelo, que ya es código nativo | Más memoria y un paquete más grande |
| Encontrar la mano | **MediaPipe Hand Landmarker** | RTMPose, YOLO pose, WiLoR, HaMeR | Ya entrenado, funciona en CPU y tiene licencia Apache 2.0. YOLO es AGPL y habría que entrenarlo; WiLoR y HaMeR están pensados para GPU | Depende de Google y falla con poca luz o guantes |
| Versión de MediaPipe | **0.10.21**, no la última | 1.5.0 | La 1.5.0 se conecta a Google al cerrar el modelo y no se puede apagar. La 0.10.21 encontró las mismas manos en 480 imágenes | Unos 8 ms más por imagen y no recibir novedades |
| Reconocer gestos | **Reglas geométricas** | Entrenar un clasificador | Pulgar y meñique se distinguieron en 8 de 8 intentos cada uno. Una regla se puede explicar y corregir | Los umbrales salen de una sola persona |
| Cámara | **OpenCV con DirectShow** | Media Foundation | Con la misma cámara, Media Foundation repetía 31 imágenes en 5 s y DirectShow ninguna | DirectShow es una API antigua |
| Temblor | **One Euro** y holgura | Un filtro fijo | Se adapta a la velocidad del dedo | Hay que ajustarlo con medidas |
| Mover el ratón | **`SendInput`** con `ctypes` | — | Es la función de Windows para esto y no añade dependencias | Solo Windows. No actúa sobre ventanas de administrador |
| Tecla global | **`RegisterHotKey`** | `pynput` | `pynput` instala un gancho que ve todo lo que se escribe; `RegisterHotKey` solo avisa de F8 | La tecla puede estar ocupada |
| Ventana | **PySide6** (Qt) | Tkinter | Vídeo, bandeja, temas y pantalla completa | Más tamaño y las obligaciones de la LGPL |
| Ajustes | **JSON** validado a mano | `pydantic` | Son pocos datos: no compensa otra dependencia. Un valor dañado no hace perder los demás | Escribir la validación |
| Crear el programa | **PyInstaller** | Nuitka | Para Nuitka no se encontró configuración de MediaPipe | 267 MB sin comprimir |
| Distribuir | **MSIX** para la Microsoft Store | Instalador EXE | Microsoft firma y aloja el paquete. Un EXE exige comprar un certificado | Pasar la certificación |
| Licencia | **GPL-3.0** | MIT | El código se puede ver y usar, y quien reparta una versión tiene que publicar la suya | Algunas empresas no podrán reutilizarlo |

## 9. Otras decisiones de diseño

- **Posición absoluta y no relativa.** Es más fácil de aprender: señalas un sitio y el puntero va allí. A cambio, el temblor se nota más cuanto más pequeña es la zona.
- **Calibrar la zona y no la lente.** Solo importa relacionar el dedo con la pantalla. Corregir la óptica haría falta para medir distancias reales.
- **La imagen entra sin espejo en el modelo.** Invertida, confundiría la mano izquierda con la derecha. El espejo se aplica después, en el mapeo.
- **Windows+Tab se hace con el dorso.** Con la palma era la misma postura que el clic del meñique y fallaba. Girar la mano se distingue por el lado al que miran los nudillos.
- **Un toque nunca es doble clic por defecto.** Abriría lo que solo se quiere seleccionar. Quien lo prefiera puede dar a un dedo la acción «Doble clic».
- **La cámara se guarda por nombre.** Su número en OpenCV cambia al conectar otra.
- **Carga más rápida.** MediaPipe importa `matplotlib` y `sounddevice`, que aquí no se usan. Al sustituirlos por módulos vacíos pasa de entre 1 y 2 s a 0,5 s y ahorra 28 MB.
- **OpenBLAS con un solo hilo.** NumPy reservaba unos 350 MB, un bloque por núcleo. Una variable de entorno lo evita.

## 10. Cómo se prueba

- **399 tests automáticos.** No encienden la cámara ni mueven el ratón.
- **Repetición de una grabación real.** Se guardan los 21 puntos de una sesión, nunca imágenes, y se pasan otra vez por el programa tras cada cambio en los gestos. Encontró un fallo que ningún test veía: un clic que se había convertido en Windows+Tab.
- **Red vigilada.** Un test falla si MediaPipe trae el componente que envía estadísticas o si el proceso abre una conexión.
- **Programa empaquetado.** Tiene una opción, `--comprobar`, que carga el modelo y busca la mano en una foto.

## 11. Resultados y límites

| Medida | Resultado | Objetivo |
|---|---|---|
| Modelo, a 1280×720 (MediaPipe 1.5.0) | 17,3 ms de mediana | 20 ms ✅ |
| Tiempo propio, con cámara simulada | 21-24 ms de mediana; P95 de 23-28 ms | P95 de 33 ms ✅ |
| Memoria | 260 MB | 300 MB ✅ |
| Procesador | 13-14 % | 25 % ✅ |
| Retardo de la cámara, un móvil por Wi-Fi | 220 ms de mediana | 55 ms ❌ |
| Movimiento con la mano quieta, P95 | 28,9 px | 10 px ❌ |

Medido en un Ryzen 5 3600 con 8 GB. El detalle está en [MEDICIONES.md](../dbv-specs-ops/docs/MEDICIONES.md).

**Lo que no cumple y por qué**

- **El retardo** viene casi todo de usar el móvil como cámara por Wi-Fi. Se aceptó por no tener otra cámara. Una webcam por cable debería reducirlo, pero no está medido.
- **El movimiento con la mano quieta** es sobre todo deriva lenta de la mano, que un filtro no puede separar de un movimiento voluntario. El temblor rápido sí bajó, de 8,1 a 4,3 px.

**Lo que no está demostrado**

- El tiempo propio de esta versión no está medido con la cámara real. En una sesión con el programa de pruebas y la cámara, el P95 fue de 45,7 ms, por encima del objetivo, con otros programas abiertos.
- Los umbrales se ajustaron con una persona, una mano y una luz. Con otras puede fallar más.
- La puntería frente a un ratón no se ha medido con la prueba estándar (ISO 9241-411).
- No controla ventanas de administrador, y solo usa la pantalla principal.

**Siguientes pasos:** repetir las medidas con una cámara por cable, probar con más personas y, solo si las reglas no bastan, entrenar un clasificador sobre los 21 puntos.
