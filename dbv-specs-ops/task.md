# Backlog - SR Clicker

## Contexto del Proyecto (Context Snapshot)
* **Objetivo**: mover el puntero de Windows con el dedo índice ante una cámara, sentado en el escritorio.
* **Estado actual**: `/spec` y `/plan` redactados, pendientes de la aprobación de Dario. No hay código.
* **Última decisión técnica**: v0.1 entera en Python, con MediaPipe oficial. Clics con pulgar y meñique en v0.2.
* **Próximo paso**: aprobar o corregir la especificación y el plan; después, F0.1.

## Checklist de Tareas

El detalle de cada fase y su puerta de salida está en [implementation_plan.md](implementation_plan.md).

- [x] **Investigación** — [docs/INVESTIGACION.md](docs/INVESTIGACION.md)
- [x] **Especificación** — [docs/SPECIFICATIONS.md](docs/SPECIFICATIONS.md)
- [x] **Arquitectura, clases y diagramas** — [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [ ] **Aprobación de Dario**
- [ ] **F0 · Medir y mover el puntero** — REQ-01 a REQ-04, REQ-06, REQ-08, REQ-12, RNF-01 a RNF-06
- [ ] **F1 · Dominio** — REQ-03 a REQ-09, REQ-12
- [ ] **F2 · Aplicación** — REQ-01 a REQ-03, REQ-06, REQ-07, REQ-09, REQ-10, REQ-13, REQ-14
- [ ] **F3 · Afinar, evaluar y cerrar** — REQ-11, RNF-01 a RNF-07, RNF-12, RNF-14
- [ ] **v0.2 · Clics y gestos personalizables** — REQ-15, REQ-18

## 📚 Ciclos cerrados

- Aún no hay ciclos cerrados.

## Deuda Técnica

- `dbv-specs-ops/memory.archive.md` y `dbv-specs-ops/tasks/` describen el propio framework, no este proyecto. Se pueden borrar si Dario quiere.

---

## 🔄 Context Snapshot / Snapshot de Contexto

> **Última actualización:** 2026-12-26
> **Punto exacto:** documentación completa, sin aprobar.
> **Pendiente:** visto bueno de Dario a los requisitos y al plan.
> **Próximo paso:** F0.1, comprobar qué entrega la cámara Iriun.
