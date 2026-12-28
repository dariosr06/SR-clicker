# 🧠 Memory & Context

> **Frontera de uso (Memory vs. Tasks):**
> - `task.md` → progreso **operativo**: checklist de tareas, Snapshot de Contexto (el paso exacto siguiente), y estado de la sesión.
> - `memory.md` → contexto **cualitativo y temático**: conocimiento persistente, decisiones técnicas profundas, lecciones, y el área del producto en foco (no el paso específico).
> Si hay info que sirva para los dos, prioriza: datos con fecha/paso exacto → `task.md`; razonamiento/por-qué/lecciones → `memory.md`.
>
> *Instrucción para la IA: Consulta este archivo al inicio de cada sesión para recuperar el hilo técnico. Actualiza las secciones correspondientes cuando el workflow lo indique (triggers en `/plan`, `/build`, `/test` y gate en `/ship`).*

## 🎯 Contexto Activo
- **Estado actual del desarrollo:** F0 en curso: mediciones en `lab/`, sin aplicación.
- **Foco inmediato:** validar requisitos y preparar F0: medir y mover el puntero.

## 🏗️ Log de Decisiones Técnicas (ADR Ligero)
*Registro de por qué se tomaron ciertas rutas (ej. cambios en librerías, arquitectura o patrones). Formato: `- **AAAA-MM-DD - Título:** decisión y motivo.`*

- **2026-12-29 - Licencia GPL-3.0 en vez de MIT** (Dario). El código es público para el portfolio y quien reparta una copia tiene que publicar la suya. `dbv-specs-ops/` es de David Bueno y sigue en MIT.
- **2026-12-28 - Microsoft Store con MSIX, PyInstaller y repositorio público** (Dario). El MSIX lo firma Microsoft; un EXE exigiría un certificado de pago. El código público sirve también para cumplir la LGPL de Qt. La versión sale de `sr_clicker.__version__`; la identidad, de `empaquetado/identidad.json`.
- **2026-12-27 - El doble clic se decide por tiempo y distancia al primer toque**, no porque el puntero siga clavado. Dario usa el meñique para el clic izquierdo y una zona pequeña: así fallaban los dobles tranquilos. Dos clics sueltos a menos de 100 px y de 1 s cuentan como doble. Un toque nunca es doble por defecto: abriría lo que solo se quiere seleccionar y pulsaría dos veces los botones; para eso está la acción «Doble clic» de un dedo. Medidas en `docs/MEDICIONES.md`.
- **2026-12-28 - Segundo rediseño: la cámara a toda la ventana con las líneas de la mano** (Dario lo eligió entre tres bocetos). Neutros y un solo verde, letra e iconos de Windows. Las explicaciones van en «Cómo se usa», no repartidas. Criterio en `docs/DESIGN.md`.
- **2026-12-28 - Cámara por nombre y pantalla de inicio** (petición de Dario). El número de OpenCV cambia al conectar otra: se guarda el nombre y se busca cada vez que se abre. Nada enciende la cámara antes de «Empezar».
- **2026-12-28 - Tres temas: claro, oscuro y el del PC** (petición de Dario). Diseño hecho con frontend-design, no con Impeccable, que está pensado para webs. El guante de esa versión se descartó (REJECTED-08).
- **2026-12-28 - Puño para desplazar y gesto de rock para Windows+Tab** (Dario). El puño actúa mientras está cerrado; el rock, una vez y sin mantenerlo. El rock se hace con el dorso (propuesta suya tras probarlo con la palma). Detalle en `ARCHITECTURE.md`.
- **2026-12-27 - MediaPipe fijado en la 0.10.21** (Dario). La 1.5.0 se conecta a Google al cerrar el modelo y no se puede apagar; incumplía RNF-08. La 0.10.21 detecta igual y tarda unos 8 ms más. No subir de versión sin pasar `test_no_network.py`. Medidas en `docs/MEDICIONES.md`.
- **2026-12-26 - Control con el índice y uso en el escritorio:** decisión de Dario. Encaja con los gestos posteriores y es el caso más favorable para la cámara.
- **2026-12-26 - v0.1 entera en Python:** decisión de Dario, que sustituye a «Python mide, Rust es la aplicación». MediaPipe ya resuelve en Python lo que en Rust habría que reprogramar (palma, recorte y seguimiento). Se acepta más memoria, con límite en RNF-06.
- **2026-12-26 - Usar lo que existe:** criterio de Dario. Antes de programar una pieza, buscar si MediaPipe, OpenCV o la librería de los autores ya la trae.
- **2026-12-26 - Clics con pulgar (izquierdo) y meñique (derecho), personalizables:** decisión de Dario para v0.2. Por eso la pose de señalar no mira esos dos dedos.
- **2026-12-26 - Retardo de la cámara aceptado:** decisión de Dario, riesgo asumido. Iriun por Wi-Fi tarda 220 ms y no hay otra cámara. Se sigue construyendo; RNF-02 a RNF-04 quedan sin evaluar hasta tener una mejor. No se cambian los umbrales.
- **2026-12-26 - Dedos elegibles: pulgar, corazón y meñique** (petición de Dario). El anular no se ofrece: sin él doblado no habría forma de distinguir una mano abierta, y al subirlo arrastra a los vecinos. El corazón con acción cuenta como levantado desde 105° (sin acción, 135°); señalando, el de Dario no pasa de 80°. Un dedo sin acción no cuenta para nada.
- **2026-12-26 - La comprobación de la calibración enseña dónde cae el puntero.** Acertar a ciegas a menos de 60 px son unos 3 cm de cada metro de zona: no mediría la calibración, sino la puntería. Así comprueba que con esa zona se llega al centro y se está quieto.
- **2026-12-26 - PySide6 para la ventana** (Dario). 6.12.1, LGPL usada sin modificar. Con `QPainter`, siempre `with`: una excepción con el pintor abierto tumba el proceso.
- **2026-12-26 - F2.1 a F2.4 en `src/`:** cámara, modelo, puntero, tecla y bucle. `lab/puntero.py` es ya solo una ventana provisional encima; `lab/entrada_windows.py` y el ensayo del control se retiraron.
- **2026-12-26 - Clics aprobados por Dario** en uso real: 43 pulsaciones con el pulgar, 13 como doble clic. Con el meñique solo hubo una.
- **2026-12-26 - Doble clic lento:** con la mano se tarda más del medio segundo de Windows. El segundo toque se envía como doble clic desde el programa, sin tocar los ajustes de Windows. Para diagnosticar fallos en uso real: `data/resultados/clics.csv`.
- **2026-12-26 - Clics adelantados al programa de prueba:** Dario quiere probarlos ya. `lab/puntero.py` usa la lógica de `src/` y pulsa botones de verdad; toda pausa, pérdida o salida los suelta. No cambia el orden del plan: después va F2.
- **2026-12-26 - Dominio terminado (F1):** clases en `src/sr_clicker/domain`, con los umbrales medidos en F0. Dos decisiones tras la revisión: no se repite una orden si el píxel no cambia, y mientras Windows bloquea el puntero la transición se reinicia en cada fotograma para no saltar después.
- **2026-12-26 - Los gestos de clic valen, con reglas y sin entrenar:** pulgar y meñique se distinguen en 8 de 8 intentos. Al hacer clic hay que usar la posición de 0,25 s antes: levantar el dedo desvía el puntero. Detalle en `docs/MEDICIONES.md`, F0.7.
- **2026-12-26 - Holgura de 8 px tras el One Euro:** con datos de Dario, el filtro solo no bastaba: casi todo el movimiento es deriva lenta de la mano. La holgura quita el temblor pequeño casi sin retraso. El recorrido se estira para seguir llegando a los bordes. Detalle en `docs/MEDICIONES.md`, F0.6.
- **2026-12-26 - El temblor se afina al final:** decisión de Dario. F0 usa el filtro con valores iniciales y no bloquea por temblor.
- **2026-12-26 - Sin entrenamiento en v0.1:** el modelo de MediaPipe ya da los 21 puntos. Entrenar queda para gestos, si las reglas no bastan.
- **2026-12-26 - Calibrar la zona, no la óptica:** solo se relacionan píxeles de imagen con pantalla.
- **2026-12-26 - Posición absoluta:** más sencilla de aprender y de medir. Se compara con la relativa si no se alcanza RNF-03.
- **2026-12-26 - Filtro después del mapeo:** así `beta` no depende de la resolución ni de la zona.

## ⚠️ Lecciones Aprendidas / Errores Evitados
*Notas sobre bugs específicos, configuraciones que fallaron o refactors intentados para no repetirlos.*

- Con posición absoluta no se puede exigir «sin saltos» al recuperar la mano: hace falta una transición (REQ-05).
- Un puntero bloqueado por Windows y uno movido por el ratón se parecen: hay que comparar con la posición anterior, no solo con la pedida.

- El retardo de un filtro no aparece en los tiempos de cómputo: hay que sumarlo aparte al presupuesto de latencia.
- OpenBLAS (NumPy) reserva memoria por núcleo al importarse: fijar `OPENBLAS_NUM_THREADS=1` antes de `import numpy` ahorra unos 350 MB.
- Al medir con cámara, elegir las zonas de la imagen por su parecido con la señal conocida, no por cuánto cambian: si no, una persona moviéndose falsea el resultado.
- «No usa la red» hay que comprobarlo mirando las conexiones del proceso: una librería puede conectarse por su cuenta.
- La medida de un dedo no puede apoyarse en otro que también se mueve: el pulgar se medía contra el corazón y la V parecía «dos dedos».
- Medir los gestos con los ajustes reales de Dario (dedo y zona), no con los de fábrica: los umbrales en píxeles dependen del tamaño de la zona.
- Al olvidar el estado de un gesto que actúa una vez, los dedos pueden seguir arriba: hay que partir de «ya estaba hecho», o se repite.
- Repetir la grabación entera tras cada arreglo de un gesto: el arreglo de una revisión convirtió un clic real en Windows+Tab y ningún test lo veía.
- En las grabaciones de `lab/`, `t` vuelve a cero en cada fase: hay que acumularlo antes de reproducirlas con tiempos reales.
- Qt guarda los altos de los textos antes de aplicarles la letra: en una página que se enseña por primera vez hay que recalcularlos, o se cortan.
- Una lista o un deslizador de Qt cambia de valor con la rueda aunque no tenga el foco, y el puño manda ruedas: usar `Choice` y `Slider` de `ui/widgets.py`.
- MediaPipe importa `matplotlib` y `sounddevice` sin usarlos aquí: `hand_tracker.py` pone unos vacíos antes. Carga en 0,5 s en vez de 2 y ahorra 28 MB (medido el 2026-12-28).
- La tecla de pausa no puede depender del hilo de la ventana.
- PyInstaller encuentra solo lo que MediaPipe necesita para las manos, pero tarda unos minutos: lanzarlo en segundo plano. El programa se comprueba con `--comprobar`, no solo mirando que se cree.

## 🚫 Rejection Memory (Caminos Descartados)
*Enfoques probados o evaluados y descartados (una arquitectura que no superó el Architect Review, un arreglo o un refactor que hubo que revertir). La IA la lee antes de proponer un enfoque en `/plan`, `/test`, `/code-simplify` y `/maintain` para no repetirlos. Es evidencia, no una orden: si el contexto cambia, se reabre explicándolo. El número es el máximo + 1 y nunca se reutiliza; una entrada que deja de aplicar se tacha y se anota por qué. Formato: `- **REJECTED-NN** (AAAA-MM-DD) · Ámbito: <dónde aplica> — Intento: <qué se probó> → Motivo: <evidencia del fallo> → En su lugar: <alternativa>`.*

- **REJECTED-01** (2026-12-26) · Ámbito: modelo — Intento: YOLO pose → Motivo: AGPL-3.0 o licencia de pago, y habría que entrenarlo → En su lugar: MediaPipe.
- **REJECTED-02** (2026-12-26) · Ámbito: puntero — Intento: crate `enigo` → Motivo: en absoluto solo cubre el monitor principal; es de Rust → En su lugar: `SendInput`.
- **REJECTED-03** (2026-12-26) · Ámbito: cámara, solo si se retoma Rust — Intento: `opencv-rust` → Motivo: obliga a instalar OpenCV y LLVM → En su lugar: `nokhwa`.
- **REJECTED-04** (2026-12-26) · Ámbito: lenguaje de v0.1 — Intento: aplicación en Rust → Motivo: sin MediaPipe oficial hay que reprogramar la detección, y no acelera el modelo → En su lugar: Python. Se reabre si se supera el límite de memoria de RNF-06 o si el retardo viene de Python.
- **REJECTED-05** (2026-12-26) · Ámbito: tecla global — Intento: `pynput` → Motivo: su gancho ve todas las pulsaciones → En su lugar: `RegisterHotKey`.
- **REJECTED-06** (2026-12-27) · Ámbito: modelo — Intento: `mediapipe` 1.5.0 → Motivo: envía estadísticas a Google (`clearcut`) sin opción para apagarlo → En su lugar: 0.10.21. Se reabre si Google añade la opción o si se compila sin ese componente.
- **REJECTED-07** (2026-12-28) · Ámbito: gesto de rock — Intento: con la palma, separándolo del clic del meñique por si los dos dedos salían a la vez → Motivo: Dario lo probó y fallaba; dependía de 0,35 s y de partir del puño → En su lugar: con el dorso hacia la cámara.
- **REJECTED-08** (2026-12-28) · Ámbito: aspecto — Intento: un guante amarillo que imita la mano, sobre verde pino → Motivo: a Dario le pareció «muy artificial» → En su lugar: la imagen de la cámara a toda la ventana con las líneas de su mano.
- **REJECTED-09** (2026-12-28) · Ámbito: dibujo — Intento: unir los dedos con `QPainterPath.united` → Motivo: no terminaba en dos minutos → En su lugar: dibujarlos en una máscara de OpenCV y sacar el contorno.

## 🗺️ Mapa de Relaciones
*Breve descripción de cómo interactúan los módulos actuales para ayudar a la IA a navegar el código.*

- `infrastructure` → `application` → `domain`; `ui` los une (`ui/app.py`). `lab/puntero.py` queda como banco de medidas. Ver `docs/ARCHITECTURE.md`.

---

## 🧹 Política de Mantenimiento

*Aplicar en cada `/ship` de tipo Major, o cuando este fichero supere las 200 líneas activas **o ~16 KB** (Hot/Warm/Cold, ver `<context_management>` de `MASTER_PROMPT.md`):*

- **Consolida** decisiones relacionadas en una sola entrada.
- **Archiva** los ADRs antiguos y las lecciones ya internalizadas en el código: muévelos a `memory.archive.md` (créalo si no existe) y deja en este fichero una línea por ADR: `- (AAAA-MM-DD) <título>: decisión → motivo clave (detalle en memory.archive.md)`.
- **Elimina** entradas que describan decisiones revertidas o ya obsoletas.
- **Objetivo:** mantener `memory.md` por debajo de ~200 líneas y ~16 KB activos para que la IA pueda leerlo íntegramente en cada sesión sin pérdida de atención.
