# 📏 Mediciones de F0

> **Equipo:** Ryzen 5 3600, 8 GB de RAM (unos 1 GB libre al medir), Windows 11. **Cámara:** Iriun, móvil por Wi-Fi. **Fecha:** 2026-12-26.
> Los CSV quedan en `data/resultados/`, que git ignora. No se guarda ninguna imagen de la cámara.

## Resumen frente a la puerta F0

| Medida | Resultado | Límite | ¿Pasa? |
|---|---|---|---|
| Modelo a 1280×720 | 17,3 ms de mediana, 21,9 ms en P95 | 20 y 25 ms | ✅ |
| Memoria, sin ventana | 194 MB reservados | 500 MB (objetivo, 300) | ✅ |
| CPU con el modelo a 30 fps | 6 % | 25 % | ✅ |
| **Retardo de pantalla y cámara, por Wi-Fi** | **220 ms de mediana, 265 ms en P95** | **55 ms** | ❌ |

**El plan decía** no pasar a F1 y probar antes USB u otra cámara. **Decisión de Dario (2026-12-26):** seguir con esta cámara y aceptar el retardo, porque más adelante tendrá una mejor.

Mientras tanto, con esta cámara:

- Se juzga lo que depende de nosotros: RNF-05 (latencia propia), temblor, estabilidad y lógica.
- **No se da por cumplido ni por fallado** RNF-02, RNF-03 ni RNF-04: la puntería saldrá peor por la cámara.
- El ajuste del filtro es provisional. Hay que repetirlo con la cámara nueva.

## F0.1 · Qué entrega la cámara

| Vía y tamaño | fps reales | Entre fotogramas, P95 | Repetidos en 5 s |
|---|---|---|---|
| Media Foundation, 640×480 | 30,0 | 81 ms | 32 |
| Media Foundation, 1280×720 | 29,6 | 75 ms | 31 |
| DirectShow, 640×480 | 26,4 | 80 ms | 5 |
| **DirectShow, 1280×720** | 29,7 | **49 ms** | **0** |

- Iriun se abre por las dos vías. Por Media Foundation, uno de cada cinco fotogramas es copia del anterior.
- La llegada es irregular: lo normal serían 33 ms y hay esperas de más de 100.
- **Pendiente:** si invierte la imagen, si se congela al desconectar el móvil y qué mano indica el modelo.

## F0.2 · Retardo de la cámara

Media Foundation, 1280×720, 24 cambios: mediana 220 ms, P95 265 ms, máximo 490 ms. El 96 % de la imagen veía la ventana. Cada valor tiene hasta 33 ms de incertidumbre, que no cambia la conclusión.

No válidas:

- Primer intento: 5 de 24 cambios. La ventana no salía centrada y el cálculo podía confundirse con alguien moviéndose. Corregido y con test.
- DirectShow: 19 de 24, y solo el 1 % de la imagen seguía la ventana. **No hay cifra de DirectShow**, que es la vía más regular.

Con 225 ms de retardo, un ratón normal pierde casi la mitad de su rendimiento y triplica los errores ([MacKenzie y Ware](https://www.yorku.ca/mack/CHI93b.html)).

## F0.3 · Modelo

| Imagen | Mediana | P95 |
|---|---|---|
| 640×360 | 15,7 ms | 20,1 ms |
| 960×540 | 16,1 ms | 21,1 ms |
| 1280×720 | 17,3 ms | 21,9 ms |

- 300 fotogramas por tamaño, a 30 fps, en modo en directo y sin descartes. Es una foto que se mueve, no una mano real: mide el coste, no el acierto.
- En pasadas anteriores, con el PC más ocupado, 1280×720 llegó a 30 ms en P95. Con el equipo cargado puede no cumplirse.
- NumPy reservaba unos 350 MB, un bloque por cada núcleo del procesador. Con `OPENBLAS_NUM_THREADS=1` el proceso baja de 548 a 194 MB.
- Iriun ocupa aparte entre 145 y 243 MB.

## F0.5 · Puntero mínimo, sin cámara todavía

- La pose de señalar, con fotos oficiales de MediaPipe: solo «índice arriba» da positivo. Pulgar arriba, puño, victoria y mano abierta, no. El índice queda a 157° y los dedos recogidos, a unos 50°.
- Ensayo con el modelo real y un ratón falso: la mano mueve el puntero en el sentido correcto y la pausa lo detiene.
- **Prueba de Dario con su mano (2026-12-26):** funciona «bastante bien», con un temblor leve. Pidió poder mover la zona además de cambiar su tamaño; añadido.

## F0.6 · Temblor con la mano de Dario

Una sola medida de 5 s (148 muestras), cámara por Wi-Fi. Datos en `data/resultados/temblor-dario-2026-12-26.csv`.

| | Sin filtro | Ajuste inicial | **Ajuste elegido** |
|---|---|---|---|
| Temblor rápido, P95 | 8,1 px | 6,0 px | **4,3 px** |
| Fotogramas con el puntero quieto | — | 34 % | **58 %** |
| Todo el movimiento, P95 (RNF-01, límite 10) | 32,5 px | 32,0 px | **28,9 px: no cumple** |
| Retraso a mitad de recorrido, 1000 / 250 px | 0 | 13 / 32 ms | **11 / 30 ms** |
| Retraso en llegar al destino, 1000 / 250 px | 0 | 22 / 41 ms | **44 / 70 ms** |

- Las cifras de temblor del ajuste elegido salen de pasar los datos grabados por el código final; las de retraso, de movimientos simulados.
- **Elegido:** corte mínimo 1 Hz, beta 15 y holgura de 8 px. Salió de comparar 300 ajustes; en las dos mitades de la medida mejora al inicial.
- **Qué es el movimiento restante:** la mano se desplazó despacio, unos 18 × 58 px. Más del 80 % está por debajo de 1 Hz, como un movimiento voluntario lento. Ningún ajuste de filtro probado bajó RNF-01 de 30,9 px.
- **Consecuencia:** RNF-01 mide deriva y temblor juntos. No se cambia; queda decidir si se separan. Ampliar la zona reduce ambos en proporción.
- **Latencia propia (RNF-05, límite P95 33 ms):** 33,0 y 34,1 ms en dos sesiones, justo en el límite. Había otro proceso pesado de Python en marcha: repetir con el PC libre.
- Dario da por bueno el temblor con este ajuste (2026-12-26). **Sin comprobar:** el resultado con más de una medida.

## F0.7 · Pulgar y meñique

Una sesión de Dario (2026-12-26): 8 intentos por dedo y 12 s moviendo la mano. Umbral ajustado con la mitad de los intentos y probado con la otra. Un gesto cuenta tras 3 fotogramas seguidos, unos 100 ms.

| | Pulgar | Meñique |
|---|---|---|
| Detectado | 8 de 8 | 8 de 8 |
| Medida, en proporción a la mano | punta del pulgar al corazón (4-10 / 0-9) | punta del meñique a la muñeca (20-0 / 17-0) |
| Recogido → levantado | 0,2 → 0,9 | 0,8 → 1,8 |
| Umbral | 0,55 | 1,3 |
| Falsos moviendo la mano 12 s | 0 | 0 |
| Falsos en fases de otra cosa | 2 de 24 | 1 de 24 |
| El puntero mantiene el control | 100 % | 98 % |
| Desvío si el clic cae donde está el puntero, mediana / P95 | 30 / 58 px | 17 / 98 px |
| **Desvío si cae donde estaba 0,25 s antes** | **5 / 24 px** | **8 / 41 px** |

- **Se distinguen.** Bastan reglas sencillas: no hace falta entrenar un modelo.
- **Los 3 falsos caen en dos fases** (11 y 16). Los puntos indican que los dedos estaban levantados de verdad: en la 11 subió primero el pulgar y luego el meñique; en la 16 estaban los dos arriba. No hay vídeo para confirmarlo.
- **El meñique arrastra algo al anular**, de 58° a 70°, lejos de los 115-135° que cortan el control.
- **El clic no puede ir donde está el puntero al confirmarse:** hay que retroceder 0,25 s. Aun así, el P95 no llega a los 10 px de REQ-15. Son píxeles sin filtrar, y con la mano sin gesto ya hay una deriva parecida (mediana 13 px).
- **Primera versión del análisis, corregida:** elegía el corte con más aciertos y daba 5 falsos del meñique al moverse. Las reacciones tardías lo sesgaban. El umbral a medio camino entre medianas y la retirada de las medidas sobre la imagen plana se decidieron viendo estos datos: hay que confirmarlos con una sesión nueva.
- **Límites:** una persona, una mano, una luz y 8 intentos por dedo. REQ-15 pide 40 por dedo.

## Clics, con la grabación de F0.7

La misma sesión de Dario, pasada por el programa de prueba completo con un ratón falso (2026-12-26):

- 16 clics: 15 en su sitio y con su botón. El otro sale de la fase 11, donde subió primero el pulgar.
- Falta uno: en la fase 17 el meñique ya venía levantado de la 16, con los dos dedos arriba, y eso no pulsa a propósito.
- Ningún clic en los 12 s moviendo la mano.
- Desvío respecto a donde apuntaba: mediana 0 px, P95 26 px. Uno de los 16 se convirtió en arrastre sin querer.
- **No es una validación:** las reglas se eligieron con estos mismos datos. REQ-15 pide 40 intentos por dedo.

## Clics que se perdían y doble clic imposible (2026-12-26)

Dario probó los clics: el doble era imposible y algunos no salían. No hay registro de esa prueba, así que se repitió la grabación de F0.7 acelerada (1 de cada k fotogramas, a 30 por segundo), con ratón falso:

| Dedo arriba | Aciertos antes | Aciertos ahora | Arrastres antes | Arrastres ahora |
|---|---|---|---|---|
| 900 ms | 15/16 | 16/16 | 2 | 2 |
| 450 ms | 30/32 | 32/32 | 4 | 4 |
| 300 ms | 45/48 | 48/48 | 6 | 3 |
| 225 ms | 60/64 | 64/64 | 11 | 0 |
| 180 ms | 75/80 | 80/80 | 10 | 0 |
| 150 ms | 90/96 | 96/96 | 5 | 0 |
| 112 ms | 118/128 | 125/128 | 5 | 0 |

- **Índice relajado:** se quedó en 139° y se exigían 145° para volver a señalar. Ahora 135°, y corta en 120°.
- **Dobles:** dos toques del pulgar separados entre 0,43 y 0,86 s se reconocen siempre y caen en el mismo píxel (46 de 46).
- Ningún clic moviendo la mano. Los de más salen todos de la fase 11, donde subió primero el pulgar.
- **No es una validación:** es la misma grabación, acelerada; un toque rápido de verdad puede no levantar tanto el dedo. `lab/puntero.py` guarda ahora `clics.csv` (solo números) para verlo en uso real.

## Uso real y bucle nuevo (2026-12-26)

| Medida | Sesión de Dario con el programa de prueba | Bucle nuevo, cámara simulada |
|---|---|---|
| Latencia propia, mediana / P95 (límite 33 ms) | 23,7 / **45,7 ms** | 16,5 / 21,1 ms (n=31) |
| Memoria | — | 164 MB |
| CPU total | — | 8 % |

- En la sesión, 13 dobles clics con 0,23 a 0,45 s entre toques.
- Las dos columnas **no son comparables**: la cámara simulada no gasta lo que Iriun, y la sesión convivía con otros programas. Hay que repetir con la cámara.

## Con la ventana (F2.5, 2026-12-26)

Aplicación completa con el modelo real, cámara simulada a 27 fps y ratón falso, en dos ejecuciones:

- Memoria: **221 MB** (objetivo 300). CPU total: 9 y 11 % con la ventana a la vista, 8 % oculta.
- Latencia propia: P95 de 19,1 y 22,0 ms (n=46 y 44), con un límite de 33.
- Arranque: unos 3 s, la mitad en cargar MediaPipe.

## Meñique a medio levantar (2026-12-28)

A Dario también le costaba el meñique. La medida es la distancia de su punta a la muñeca en proporción a la de su nudillo: recogido da 0,8-1,0, estirado 1,77, y se exigía 1,35. Baja a 1,20 (y a 1,05 para darlo por recogido).

| Levantado (por cálculo, sobre sus fases de reposo) | Antes | Ahora |
|---|---|---|
| 45 % o más | 120/120 | 120/120 |
| 40 % | 28/30 | 30/30 |
| 35 % | 10/30 | 24/30 |
| 30 % | 2/30 | 4/30 |

- Sin clics nuevos en la grabación de F0.7 ni en su sesión real de 95 s. Con 1,15 aparecían dos en esa sesión, al mover la mano deprisa: por eso no se baja más.
- Ningún otro dedo se confunde con él: con el meñique arriba, el pulgar solo se cuela en los intentos en que lo levantó de verdad.
- **El corazón, revisado con la misma sesión:** con su umbral nuevo (105°) habría podido hacer 2 clics de más en 95 s, uno en un tirón y otro al abrir la mano. Con 135° ninguno. En esa sesión el corazón no tenía acción. Dario lo ha probado después y le va bien; si aparecen dobles clics solos, empezar por aquí.
- **No es una validación:** el gesto a medias está calculado, no grabado.

## Corazón que costaba leer (2026-12-28)

Dario puso el doble clic en el corazón y solo salía levantándolo de forma muy clara. Dos causas:

- **El pulgar parecía levantado.** Se medía por su distancia a la articulación del corazón, que se aleja al hacer la V. Con dos dedos arriba no se pulsa nada. En la foto de la V, con el pulgar recogido, esa medida da 0,63 y el límite es 0,60. Ahora tiene que separarse también del anular: ahí da 0,26.
- **Listón alto sin medir:** 135°. Señalando, su corazón no pasa de unos 80° (sin contar los ratos en que abrió la mano). Con acción asignada baja a 105°; sin ella sigue en 135°, porque ahí corta el control.

Prueba: sus 15 fases de reposo de F0.7 con el corazón levantado por cálculo, a seis alturas y dos velocidades.

| | Antes | Ahora |
|---|---|---|
| Estirado del todo y rápido (0,1 s) | 2/15 | 15/15 |
| A medias, 126° | 14/30 | 30/30 |
| Todos los casos | 136/180 | 180/180 |

- En la grabación completa, con el corazón asignado: mismos clics de pulgar y meñique, y ninguno del corazón.
- **No es una validación:** el gesto está calculado, no grabado. Tampoco se ha medido si el anular se le levanta con el corazón.

## Doble clic sin prisa (2026-12-27)

Dario no conseguía hacer dobles clics. Sus ajustes explican por qué: tiene el **clic izquierdo en el meñique** y una zona calibrada de un 25 % de la imagen, donde el mismo temblor recorre en pantalla el doble que con la zona de fábrica. Se montaron dobles toques con su grabación de F0.7, repitiendo cada intento y acelerándolo, con una zona de ese tamaño:

| Entre toque y toque | Meñique antes | Meñique ahora | Pulgar antes | Pulgar ahora |
|---|---|---|---|---|
| 0,93 s | 10/16 | 16/16 | 8/16 | 14/16 |
| 0,70 s | 14/16 | 16/16 | 12/16 | 14/16 |
| 0,47 s | 24/24 | 24/24 | 22/24 | 22/24 |
| 0,33 s | 32/32 | 32/32 | 32/32 | 32/32 |

- **Causa:** el primer toque se olvidaba en cuanto el puntero se alejaba 60 px. Solo salía bien yendo deprisa.
- Los fallos que quedan del pulgar son del mismo intento, en el que la mano se abrió entre los dos toques.
- Los clics sueltos no empeoran: mismos aciertos y mismos clics de más en la grabación completa.
- **No es una validación:** son toques montados con la misma sesión. Falta que lo pruebe Dario.

## MediaPipe 0.10.21 en lugar de la 1.5.0 (2026-12-27)

La 1.5.0 abre una conexión a Google al cerrar el modelo (RNF-08). Se comparó con la 0.10.21 usando las mismas imágenes, sin cámara. **Las medidas anteriores de este documento son de la 1.5.0.**

| | 1.5.0 | 0.10.21 |
|---|---|---|
| Conexiones, dos sesiones de 15 s | 1 | **0** |
| Mano encontrada, 480 imágenes de 5 fotos | 408 | 408, las mismas |
| Aplicación completa, latencia propia: mediana / P95 | 13 / 16–18 ms | 21–24 / 23–28 ms |
| CPU de la aplicación | 8 % | 13–14 % |

- La punta del índice cambia 0,11 px de mediana y 1,25 como mucho, a 1280×720. Los dedos levantados coinciden en todas.
- Memoria de la aplicación con la 0.10.21: 233–251 MB (objetivo 300).
- **Queda menos margen:** el límite de RNF-05 es un P95 de 33 ms. Falta medirlo con Iriun en marcha, que también gasta procesador.
- OpenCV baja de la 5.1 a la 4.11: hay que comprobar que abre la cámara igual.

## Puño y gesto de rock (2026-12-28)

Sin cámara: la grabación de Dario del 26-12 (1917 fotogramas, 66 s) con sus tiempos reales, y las fotos de MediaPipe.

- **La palma:** se calcula con la muñeca y los nudillos del índice y del meñique en 3D. En las fotos da de 0,75 a 0,99 de frente. En la grabación, señalando, está casi siempre por encima de 0,75: por eso no basta para separar el rock del clic del meñique. La grabación no guarda qué mano dijo el modelo; se supuso la que deja la palma de frente, que es el caso más exigente.
- **Puño:** solo lo es la foto del puño; pulgar arriba, victoria, señalar y mano abierta, no. En la grabación hay 10 fotogramas parecidos a un puño, sueltos o de menos de 0,1 s seguidos.
- **Activaciones solas:** 0 giros de rueda y 0 vistas de tareas, con todos los fotogramas, la mitad y un tercio.
- **Clics:** sin cambios, 16/16, 32/32 y 48/48.
- **Rock:** Dario probó la primera versión, con la palma, y fallaba. Ahora es con el dorso. Montado con sus fotogramas del meñique arriba y los nudillos girados, sale 8 de 8 y ningún clic. No hay ninguna grabación real del dorso: es lo primero que hay que probar.
- **Aplicación entera** con el modelo real, la foto del puño moviéndose y un ratón simulado: sube, baja y se para al abrir la mano.
- **No es una validación:** falta que lo pruebe Dario. La velocidad del desplazamiento está puesta a criterio.

## Ventana nueva (2026-12-28)

- Dibujar una actualización, con imagen de 1280×720 y la mano: 4,0 ms de mediana y 5,1 de P95. Se hace unas 30 veces por segundo, en el hilo de la ventana.
- Memoria de la aplicación completa: 252 MB, como antes.

**Segundo rediseño, el mismo día** (la cámara a toda la ventana y las líneas de la mano):

- Dibujar una actualización: 8 ms de mediana y entre 11 y 23 de P95, en cuatro pasadas. Es el doble que antes, porque la imagen es más grande; caben en los 33 ms que hay entre una y otra.
- Memoria: 260 MB. Leer los nombres de las cámaras: unos 35 ms, sin encenderlas.
- Grabación de 66 s: sin cambios, 16/16, 32/32 y 48/48 clics, y 0 giros de rueda y 0 vistas de tareas sin querer.
- Aplicación entera con el modelo real y la foto del puño: con el mismo movimiento, +2040 unidades de rueda en el sentido normal y -2040 invertido; al abrir la mano, se para.
- Calibración entera con una foto movida: 1 px de error en el centro. Todo esto, sin cámara ni ratón reales.

## Repetir las medidas

Desde la raíz del proyecto:

```powershell
.venv\Scripts\python lab\medir_modelo.py
.venv\Scripts\python lab\medir_camara.py
.venv\Scripts\python lab\medir_retardo.py --backend dshow --etiqueta usb
```

Las dos últimas encienden la cámara. La última muestra una ventana que cambia de negro a blanco; Escape la cancela.
