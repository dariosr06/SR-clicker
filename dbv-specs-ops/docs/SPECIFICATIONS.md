# 📋 Especificaciones: SR Clicker

> **Fase:** `/spec` (Especificación)
> **Estado:** Validado por Dario el 2026-12-26
> **Última revisión:** 2026-12-26
> Las tecnologías y sus límites están en [INVESTIGACION.md](INVESTIGACION.md). Aquí va el **qué**; el **cómo**, en [ARCHITECTURE.md](ARCHITECTURE.md).

---

## 🎯 1. Contexto y objetivos

- **Problema:** mover el puntero obliga a tener la mano en un ratón o touchpad. Una cámara corriente puede ver la mano, pero los punteros por cámara suelen fallar en lo básico: tiemblan, van con retraso y cansan.
- **Objetivo del primer prototipo (v0.1):** mover el puntero de Windows con el dedo índice delante de la cámara, con estabilidad suficiente para colocarse sobre un botón normal. **Sin clic ni gestos.**
- **Éxito, medido:** se cumplen a la vez los mínimos de RNF-01 a RNF-04 en el PC de referencia.
- **Visión posterior (v0.2 en adelante):** clic, arrastre y desplazamiento con gestos.

**PC de referencia:** Ryzen 5 3600, RTX 3060, 8 GB de RAM, Windows 11, una pantalla de 1920×1080. Cámara: Iriun Webcam (un móvil usado como webcam).

## 👥 2. Usuarios y escenarios

- **Usuario principal:** persona sentada en su escritorio, con la mano a 40-80 cm de la cámara y la pantalla cerca.
- **Usuario secundario:** el desarrollador, que necesita medir y ajustar el puntero.

Escenarios:

- *A. Navegar sin ratón:* con el codo apoyado, señala, y el puntero va adonde quiere sin temblar.
- *B. Volver al teclado:* deja de señalar para escribir, y el puntero no se mueve aunque la cámara siga viendo sus manos.
- *C. Algo va mal:* el puntero se descontrola y lo detiene al instante con una tecla o moviendo el ratón físico.

## 🧭 3. Casos de uso

Diagrama: [diagramas/01-casos-de-uso.puml](diagramas/01-casos-de-uso.puml).

### CU-01 · Mover el puntero con el índice
- **Actor:** usuario. **Precondición:** control activo y cámara funcionando.
- **Flujo:** 1) El usuario extiende el índice ante la cámara. 2) El sistema detecta la mano. 3) Calcula la posición del dedo en la pantalla y la suaviza. 4) Mueve el puntero. 5) Repite con cada fotograma.
- **Alternativas:** 2a) No hay mano o la confianza es baja: el puntero se queda quieto. 3a) El dedo sale de la zona activa: el puntero se detiene en el borde. 4a) Windows bloquea el movimiento (ventana de administrador): el puntero no responde y la ventana lo indica si se detecta.

### CU-02 · Activar, pausar y recuperar el control
- **Flujo:** 1) El usuario pulsa la tecla global. 2) El control cambia entre activo y pausado. 3) El sistema muestra el estado.
- **Alternativa:** 1a) El usuario mueve el ratón físico: el sistema le cede el puntero y solo lo retoma cuando el ratón lleva un momento quieto.

### CU-03 · Calibrar la zona de movimiento
- **Flujo:** 1) El usuario abre la calibración. 2) El sistema muestra un objetivo en cada esquina, uno por uno. 3) El usuario señala cada objetivo y mantiene el dedo. 4) El sistema muestra un quinto objetivo en el centro y dónde caería el puntero; el usuario lo lleva allí y lo mantiene. 5) Guarda la calibración.
- **Alternativas:** 3a) El dedo no se estabiliza: se repite ese punto. 4a) El error supera el límite o los puntos no forman una zona válida: se descarta y se conserva la anterior. *a) El usuario cancela: no cambia nada.
- **Nota:** el control del puntero está en pausa mientras se calibra.

### CU-04 · Elegir cámara y ajustar el puntero
- **Flujo:** 1) El usuario abre los ajustes. 2) Elige cámara y cambia suavizado o zona. 3) Ve el efecto en directo. 4) El sistema lo guarda.
- **Alternativas:** 2a) La cámara está ocupada, desconectada o sin permiso: mensaje con la causa y el siguiente paso.

### CU-05 · Medir la calidad del puntero
- **Actor:** desarrollador. **Flujo:** 1) Elige prueba (temblor, latencia o puntería). 2) La realiza. 3) El sistema guarda y muestra los resultados.

## ✨ 4. Requisitos funcionales

Prioridad: **[M]** imprescindible para v0.1 · **[D]** debería estar, se recorta si hace falta · **[P]** posterior.

- [ ] **REQ-01 · [M] Captura:** lista las cámaras y captura de la elegida. *Aceptación:* la cámara Iriun aparece y entrega imagen; si se desconecta o la imagen se queda congelada 500 ms, el sistema pasa a Error, lo indica y se recupera al volver sin reiniciar.
- [ ] **REQ-02 · [M] Detección de la mano:** obtiene los 21 puntos de una mano y su confianza. *Aceptación:* con luz normal de habitación y la mano a 40-80 cm, hay detección válida en al menos el 95 % de los fotogramas de una grabación de prueba de 60 s.
- [ ] **REQ-03 · [M] Puntero:** traduce la punta del índice a una posición de pantalla y mueve el puntero de Windows. *Aceptación:* llega a las cuatro esquinas, y mover la mano a la derecha mueve el puntero a la derecha.
- [ ] **REQ-04 · [M] Suavizado:** filtra el temblor sin añadir un retardo apreciable al moverse. *Aceptación:* cumple a la vez RNF-01 y RNF-02 con los mismos parámetros.
- [ ] **REQ-05 · [M] Pérdida de la mano:** si la mano desaparece, el puntero se queda donde está. *Aceptación:* al perderla no se mueve; una pérdida de hasta 150 ms no interrumpe el control ni reinicia el filtro; si dura más, al volver, el filtro empieza de cero y el puntero llega a la nueva posición del dedo en una transición de unos 150 ms, sin saltar de golpe.
- [ ] **REQ-06 · [M] Tecla global de pausa:** activa y pausa el control desde cualquier aplicación. *Aceptación:* el puntero deja de moverse en menos de 100 ms. Funciona aunque la ventana o el modelo estén bloqueados. El programa arranca en pausa y no deja activar el control si la tecla no se pudo registrar.
- [ ] **REQ-07 · [M] Cesión al ratón físico:** si el usuario mueve el ratón, la cámara deja de mandar. *Aceptación:* cede en el siguiente fotograma y lo retoma tras 1 s sin movimiento del ratón y sin ningún botón pulsado. En 5 minutos sin tocar el ratón no hay cesiones falsas.
- [ ] **REQ-08 · [M] Zona activa por defecto:** funciona sin calibrar, con una zona centrada cuyo **tamaño y posición** se pueden cambiar, arrastrándola en la vista previa o con el teclado. *Aceptación:* primer uso posible sin abrir la calibración; la zona no puede salirse de la imagen y sigue llegando a las cuatro esquinas de la pantalla.
- [ ] **REQ-09 · [M] Calibración guiada:** cuatro esquinas y un punto de comprobación (CU-03). *Aceptación:* rechaza zonas cruzadas, casi planas o con un lado menor del 15 % de la imagen; la calibración solo vale para la cámara y resolución con que se hizo; el error en el punto central es de 60 px o menos.
- [ ] **REQ-10 · [M] Vista previa y estado:** ventana con la imagen, los puntos de la mano, la zona activa y el estado actual. *Aceptación:* cada estado se distingue por texto, no solo por color.
- [ ] **REQ-11 · [M] Métricas:** mide y guarda tiempo por etapa, temblor y puntería. *Aceptación:* genera un CSV con el que se comprueban RNF-01 a RNF-04.
- [ ] **REQ-12 · [M] Pose de señalar:** solo controla con el índice extendido y el corazón y el anular recogidos. El pulgar y el meñique quedan libres, reservados para los clics de v0.2; el corazón también, si el usuario le da una acción (REQ-18). *Aceptación:* escribiendo 60 s en el teclado ante la cámara, el puntero no se mueve; levantar el pulgar o el meñique no corta el control. Son reglas geométricas, sin entrenamiento.
- [ ] **REQ-13 · [D] Ajustes persistentes:** cámara, suavizado, zona y tecla se guardan. *Aceptación:* siguen tras reiniciar; un fichero dañado no impide arrancar y se vuelve a los valores por defecto.
- [ ] **REQ-14 · [D] Mano preferente:** con dos manos en la imagen, sigue la elegida. *Aceptación:* no salta de una a otra.
- [ ] **REQ-15 · [P] Clic y arrastre (v0.2):** levantar el pulgar es el botón izquierdo y levantar el meñique, el derecho; mantenerlo levantado mantiene el botón pulsado, para arrastrar. *Aceptación:* 95 % de aciertos en 40 intentos por dedo, como mucho un clic falso por minuto y 10 px de desvío del puntero al hacer clic. Al pausar, perder la mano, ceder al ratón o fallar algo, se suelta cualquier botón pulsado.
- [ ] **REQ-16 · [P] Clasificador de gestos entrenado**, solo si las reglas geométricas no bastan.
- [ ] **REQ-17 · [P] Varios monitores.**
- [ ] **REQ-18 · [P] Gestos personalizables (v0.2):** el usuario elige qué hacen el pulgar, el corazón y el meñique: clic izquierdo, doble clic, clic derecho, botón central o nada. El índice mueve y el anular tiene que estar doblado. *Aceptación:* se cambia en Ajustes sin reiniciar, avisa si dos dedos hacen lo mismo y se puede volver a los valores por defecto.
- [ ] **REQ-19 · [P] Desplazar con el puño (v0.2):** cerrar el puño con la palma hacia la cámara y subirlo o bajarlo desplaza lo que haya bajo el puntero, como el botón central del ratón: más lejos de donde se cerró, más deprisa. *Aceptación:* dura mientras el puño siga cerrado; recién cerrado no se mueve nada; se para al abrir la mano, perderla, pausar o usar el ratón; el puntero no se mueve; en la grabación de 66 s no se activa solo. El sentido se puede invertir y se recuerda al cerrar.
- [ ] **REQ-20 · [P] Vista de tareas (v0.2):** levantar índice y meñique (gesto de rock) enseñando a la cámara el dorso de la mano hace Windows+Tab. *Aceptación:* una vez por gesto, sin tener que mantenerlo; no hace clic; con la palma, el meñique siempre es su clic; ninguna tecla se queda pulsada. REQ-19 y REQ-20 se pueden apagar por separado.
- [ ] **REQ-21 · [D] Tema claro, oscuro y del PC:** se elige en la ventana; por defecto, el del PC («Predeterminado»). *Aceptación:* cambia al momento, también la barra de título; con el del PC sigue a Windows sin reiniciar; se recuerda al cerrar; los dos temas cumplen los contrastes de RNF-12.
- [ ] **REQ-22 · [D] Pantalla de inicio y elección de cámara:** antes de nada se elige la cámara por su nombre y se pulsa «Empezar». *Aceptación:* hasta entonces la cámara está apagada y F8 no activa nada; la lista se actualiza sola al conectar o quitar una y viene marcada la última usada; sin cámaras, dice qué hacer; se puede cambiar después en Ajustes, y eso pausa el control.
- [ ] **REQ-23 · [D] Cómo se usa:** un texto en el inicio y en Gestos abre una página con todos los gestos y lo demás que se puede hacer. *Aceptación:* cuenta lo que hace cada gesto con los ajustes de ese momento, también lo que está apagado; al volver se está donde se estaba; mientras se lee, el control sigue.
- [ ] **REQ-24 · [D] Paquete para la Microsoft Store:** un MSIX con todo lo necesario, sin instalar Python. *Aceptación:* el programa empaquetado carga el modelo y reconoce una mano (`--comprobar`); abrirlo dos veces enseña la ventana que ya había; solo pide `runFullTrust` y la cámara; incluye las licencias y enlaza la política de privacidad.

## ⚙️ 5. Requisitos no funcionales

Los umbrales de RNF-01 a RNF-07 son **propuestas**, orientadas por las fuentes de la investigación. La fase F0 los confirma o corrige con medidas en el PC de referencia.

| Métrica | Mínimo v0.1 | Deseable |
|---|---|---|
| RNF-01 Temblor P95, mano quieta 5 s | ≤ 10 px | ≤ 5 px |
| RNF-02 Latencia mano → puntero, mediana | ≤ 100 ms | ≤ 70 ms |
| RNF-03 Rendimiento de puntería (ISO 9241-411) | ≥ 2 bit/s | ≥ 2,5 bit/s |
| RNF-04 Tasa de error en esa prueba | ≤ 8 % | ≤ 4 % |

- [ ] **RNF-01 · Estabilidad:** distancia de cada muestra al centro de la nube de puntos, en píxeles de 1920×1080.
- [ ] **RNF-02 · Latencia total:** incluye cámara, móvil, pantalla y el retardo del filtro en movimiento.
- [ ] **RNF-03 · Precisión útil:** apuntar a círculos y confirmar con la barra espaciadora usando la otra mano, para no mezclar el clic con el puntero.
- [ ] **RNF-04 · Errores:** porcentaje de confirmaciones fuera del círculo.
- [ ] **RNF-05 · Latencia propia:** desde que llega el fotograma hasta que se mueve el puntero, P95 ≤ 33 ms. Es la parte que depende de nosotros; por encima de eso se pierden fotogramas a 30 fps.
- [ ] **RNF-06 · Recursos:** memoria de 300 MB como objetivo y 500 MB como límite, y ≤ 25 % de CPU total con el control activo. El PC tiene 8 GB. En pausa no se ejecuta el modelo. Superar el límite obliga a aligerar la ventana o a reconsiderar Rust.
- [ ] **RNF-07 · Estabilidad de ejecución:** 60 minutos sin cierres ni crecimiento continuo de memoria.
- [ ] **RNF-08 · Privacidad:** las imágenes se procesan en memoria; no se guardan ni salen del equipo. La aplicación no usa la red, ni ella ni sus librerías; lo vigila `tests/infrastructure/test_no_network.py`. Grabar para pruebas exige una acción expresa y queda en una carpeta ignorada por git.
- [ ] **RNF-09 · Control del usuario:** ningún fallo puede dejar el puntero secuestrado. Ante un error, el control pasa a pausa.
- [ ] **RNF-10 · Permisos mínimos:** funciona sin permisos de administrador.
- [ ] **RNF-11 · Ergonomía:** la zona activa por defecto permite usarlo con el codo apoyado y la mano por debajo del hombro.
- [ ] **RNF-12 · Accesibilidad de la interfaz:** manejable con teclado, contraste WCAG 2.2 AA y estados con texto.
- [ ] **RNF-13 · Mantenibilidad:** el cálculo del puntero se prueba sin cámara, sin modelo y sin mover el ratón real.
- [ ] **RNF-14 · Licencias:** solo dependencias y pesos compatibles con publicar en GPL-3.0, con sus avisos.

## 🚫 6. Fuera de alcance en v0.1

- Clic, arrastre, desplazamiento y cualquier otro gesto.
- Entrenar modelos.
- Seguimiento de cabeza o de mirada.
- Juegos: la entrada simulada es detectable y un sistema antitrampas podría bloquearla o penalizarla.
- Ventanas de administrador y la pantalla de permisos de Windows (UAC).
- Linux y macOS, instalador y publicación en tiendas.
- Uso a más de un metro.

## ⚠️ 7. Riesgos y mitigación

| # | Riesgo | Efecto | Mitigación |
|---|---|---|---|
| R1 | **La cámara es un móvil con Iriun** y no hay cifras publicadas de su retardo | Puede consumir sola el presupuesto de RNF-02 | Medirla lo primero, en F0; comparar USB con Wi-Fi; si falla, una webcam USB |
| R2 | El modelo es menos preciso en las puntas de los dedos | Más temblor justo donde apuntamos | Filtro ajustado, probar a combinar punta y articulación anterior, zona no demasiado pequeña |
| R3 | Zona activa pequeña: con el 40 % de una imagen de 640 px, cada píxel de error son 7,5 px en pantalla | Temblor | Captura a 1280×720 y zona ajustable |
| R4 | Fatiga del brazo | Abandono | RNF-11, mapeo sin exigir recorridos grandes, pausa sencilla |
| R5 | Python gasta más memoria que Rust | El PC va justo con 8 GB | Medirla en F0 y al añadir la ventana; límite en RNF-06 |
| R6 | Sin admin, Windows ignora la entrada en ventanas elevadas **y no avisa** | Parece un fallo del programa | Comparar la posición pedida con la real y avisar |
| R7 | Privacidad: cámara encendida | Pérdida de confianza | RNF-08 y estado siempre visible |
| R9 | MediaPipe se queda en la 0.10.21, que ya no recibe correcciones: desde alguna versión posterior envía estadísticas a Google sin poder apagarlo | Fallos sin arreglar; atados a Python 3.12 | Test de red en cada cambio de versión. Si hiciera falta una nueva: compilarla sin ese componente o avisar y pedir consentimiento |
| R8 | El meñique arrastra al anular al levantarse, y el pulgar relajado tiende a separarse | Clics falsos o cortes del control en v0.2 | Medirlo en F0.7 con una grabación corta, antes de fijar los gestos |

## ❓ 8. Preguntas abiertas

- [x] ¿Qué mueve el puntero? → El dedo índice (Dario, 2026-12-26).
- [x] ¿Dónde se usa? → Sentado en el escritorio (Dario, 2026-12-26).
- [x] ¿Qué tecnología? → v0.1 entera en Python, con lo que MediaPipe ya ofrece (Dario, 2026-12-26; sustituye a «Rust es la aplicación»).
- [x] ¿Qué gestos harán clic? → Pulgar, izquierdo; meñique, derecho; personalizables (Dario, 2026-12-26). Llegan en v0.2.
- [x] ¿Cuánto retardo añade Iriun? → Por Wi-Fi, 220 ms ([MEDICIONES.md](MEDICIONES.md)). Dario lo acepta hasta tener otra cámara (2026-12-26); los umbrales no cambian.
- [x] ¿Se distinguen bien pulgar y meñique levantados mientras se señala? → Sí, 8 de 8 cada uno en una sesión ([MEDICIONES.md](MEDICIONES.md), F0.7).
- [x] ¿Posición absoluta o relativa? → Absoluta. El temblor se afina al final (Dario, 2026-12-26); solo entonces se compara con la relativa si no se llega a RNF-01 o RNF-03.

## 🧪 9. Criterios de evaluación

- **Datos de evaluación:** grabaciones propias y breves con luz normal, poca luz, luz de fondo, movimiento rápido y manos tecleando. Sirven para **evaluar**, no para entrenar, y no se suben a git.
- **Repetibilidad:** misma cámara, resolución, luz y distancia, anotadas junto a cada resultado.
- **Comparación:** cada prueba de puntería se hace también con el ratón normal, para tener una referencia de la misma persona.
- **Límite conocido:** con un solo participante los resultados sirven para ajustar, no para afirmar que funciona para todo el mundo.
