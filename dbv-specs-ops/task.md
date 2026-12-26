# Backlog - SR Clicker

## Contexto del Proyecto (Context Snapshot)
* **Objetivo**: mover el puntero de Windows con el dedo índice ante una cámara, sentado en el escritorio.
* **Estado actual**: `/spec` y `/plan` redactados, pendientes de la aprobación de Dario. No hay código.
* **Última decisión técnica**: Python para medir (F0) y Rust para la aplicación.
* **Próximo paso**: aprobar o corregir la especificación y el plan; después, F0.1.

## Checklist de Tareas

El detalle de cada fase y su puerta de salida está en [implementation_plan.md](implementation_plan.md).

- [x] **Investigación** — [docs/INVESTIGACION.md](docs/INVESTIGACION.md)
- [x] **Especificación** — [docs/SPECIFICATIONS.md](docs/SPECIFICATIONS.md)
- [x] **Arquitectura, clases y diagramas** — [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [ ] **Aprobación de Dario**
- [ ] **F0 · Medir y ajustar en Python** — REQ-01 a REQ-04, REQ-06, REQ-08, RNF-01 a RNF-06
- [ ] **F1 · Dominio en Rust** — REQ-03 a REQ-09, REQ-12
- [ ] **F2 · Visión en Rust** — REQ-02, REQ-14, RNF-14
- [ ] **F3 · Aplicación** — REQ-01, REQ-03, REQ-06, REQ-09, REQ-10, REQ-13
- [ ] **F4 · Evaluar y cerrar** — REQ-11, RNF-01 a RNF-07, RNF-12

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
