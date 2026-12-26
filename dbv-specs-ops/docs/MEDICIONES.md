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
- **Prueba de Dario con su mano (2026-12-26):** funciona «bastante bien», con un temblor leve. Es su impresión: aún no hay cifras de temblor ni de latencia propia. Pidió poder mover la zona además de cambiar su tamaño; añadido.

## Repetir las medidas

Desde la raíz del proyecto:

```powershell
.venv\Scripts\python lab\medir_modelo.py
.venv\Scripts\python lab\medir_camara.py
.venv\Scripts\python lab\medir_retardo.py --backend dshow --etiqueta usb
```

Las dos últimas encienden la cámara. La última muestra una ventana que cambia de negro a blanco; Escape la cancela.
