# Backlog - SR Clicker

## Contexto del Proyecto (Context Snapshot)
* **Objetivo**: mover el puntero de Windows con el dedo índice ante una cámara, sentado en el escritorio.
* **Estado actual**: F1 hecha y F2 a medias: cámara, modelo, puntero y bucle funcionan; la calibración y los dedos se eligen en la ventana; faltan los demás ajustes.
* **Última decisión técnica**: v0.1 entera en Python, con MediaPipe oficial. Clics con pulgar y meñique en v0.2.
* **Próximo paso**: que Dario pruebe el puño y el gesto de rock; después, rediseño visual con tema claro, oscuro y del PC. Luego F2.7.

## Checklist de Tareas

El detalle de cada fase y su puerta de salida está en [implementation_plan.md](implementation_plan.md).

- [x] **Investigación** — [docs/INVESTIGACION.md](docs/INVESTIGACION.md)
- [x] **Especificación** — [docs/SPECIFICATIONS.md](docs/SPECIFICATIONS.md)
- [x] **Arquitectura, clases y diagramas** — [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [x] **Aprobación de Dario** — 2026-12-26
- [ ] **F0 · Medir y mover el puntero** — REQ-01 a REQ-04, REQ-06, REQ-08, REQ-12, RNF-01 a RNF-06
- [x] **F1 · Dominio** — REQ-03 a REQ-09, REQ-12
- [ ] **F2 · Aplicación** — REQ-01 a REQ-03, REQ-06, REQ-07, REQ-09, REQ-10, REQ-13, REQ-14
- [ ] **F3 · Afinar, evaluar y cerrar** — REQ-11, RNF-01 a RNF-07, RNF-12, RNF-14
- [ ] **v0.2 · Clics y gestos personalizables** — REQ-15, REQ-18, REQ-19, REQ-20 (hechos; falta la prueba de Dario)

## 📚 Ciclos cerrados

- Aún no hay ciclos cerrados.

## Deuda Técnica

- MediaPipe está fijado en la 0.10.21 (RNF-08, R9). Falta comprobar con cámara la latencia propia y que OpenCV 4.11 abre Iriun igual. Para la tienda, dejar fuera del paquete `jax` y `scipy`: la aplicación no los carga al arrancar.
- La calibración reconoce su cámara por el número y el tamaño de imagen, no por el nombre: otra cámara igual en el mismo puesto pasaría por la misma. Se arregla en F2.7, al elegir cámara por nombre (REQ-09).
- `dbv-specs-ops/memory.archive.md` y `dbv-specs-ops/tasks/` describen el propio framework, no este proyecto. Se pueden borrar si Dario quiere.

---

## 🔄 Context Snapshot / Snapshot de Contexto

> **Última actualización:** 2026-12-28
> **Punto exacto:** puntero mínimo (`lab/puntero.py`) probado por Dario: funciona. Temblor afinado con sus datos (beta 15, holgura 8 px), aceptado por Dario. El retardo de la cámara, 220 ms, está aceptado hasta tener otra.
> **Pendiente:** resto de F0.1 (espejo, congelación, mano), F0.4 y la puntería de F0.6.
> **Próximo paso:** F2.7: cámara por nombre, mano preferente, suavizado y tecla (zona, espejo, clics, dedos y calibración ya se guardan). Al elegir cámara, la calibración debe guardar su nombre: hoy guarda el índice. Con cámara falta comprobar REQ-01 (cerrar Iriun a mitad), REQ-12 (teclear 60 s) y qué mano dice el modelo. Listar cámaras por nombre queda para Ajustes. Decidir con Dario si RNF-01 separa deriva y temblor.
