# 🎨 Diseño: ventana de SR Clicker

> **Estado:** Vistas principal, de calibración y de dedos hechas (2026-12-26). Es una herramienta: la ventana informa y no distrae.

```yaml
name: "SR Clicker"
colors:            # tema oscuro único en v0.1
  neutral:    "#14171A"   # fondo
  surface:    "#1E2328"   # paneles
  on-surface: "#E8ECEF"   # texto
  on-neutral: "#A7B0B8"   # texto secundario
  accent:     "#4CC2FF"   # índice, zona activa y foco
  success:    "#5BD68A"   # Controlando
  warning:    "#F2C14E"   # Pausado y Cedido al ratón
  error:      "#FF8A80"   # Error
  outline:    "#7C8791"   # bordes de controles, 3:1 sobre los dos fondos
typography:
  family: "Segoe UI"
  body: 14px
  state: 20px
spacing: [4, 8, 16, 24]
```

## Vistas

| Vista | Contenido | Requisitos |
|---|---|---|
| **Principal** | Imagen en espejo con los 21 puntos y la zona; estado en grande; botón Activar/Pausar con su tecla; fps y latencia propia | REQ-06, REQ-10 |
| **Calibración** | Pantalla completa, un objetivo cada vez, progreso «2 de 4» y cómo cancelar | REQ-09 |
| **Gestos** | Una lista de acciones por dedo, casillas para el puño y el gesto de rock, avisos y «Valores por defecto». Se aplica al momento | REQ-18, REQ-19, REQ-20 |
| **Ajustes** | Cámara, mano preferente, tamaño y posición de la zona, suavizado (dos controles) y tecla | REQ-13, REQ-14 |
| **Pruebas** | Temblor, latencia y puntería, con resultado y objetivo | REQ-11 |

## Textos de estado

| Estado | Texto |
|---|---|
| Pausado | «En pausa. Pulsa [tecla] para activar.» |
| Buscando mano | «Muestra la mano a la cámara y señala con el índice.» |
| Controlando | «Controlando el puntero.» |
| Cedido al ratón | «Has movido el ratón. Vuelvo cuando lo sueltes.» |
| Calibrando | «Mueve la mano hasta el sitio cómodo que será esta esquina y mantén el dedo quieto.» |
| Error | Causa y siguiente paso. Ej.: «La cámara está en uso. Cierra la otra aplicación y pulsa Reintentar.» |

## Reglas

- El estado se reconoce por el texto y no solo por el color.
- Todo se maneja con teclado, con el foco visible.
- La X cierra del todo: la cámara no se queda encendida sin que se note. Para dejarlo de fondo está «Ocultar en la bandeja», que lo avisa.
- La zona se cambia arrastrando, con las flechas y con deslizadores (WCAG 2.5.7).
- El icono de la bandeja cambia de dibujo con el estado, no solo de color.
- Escape cancela la calibración.
- Sin parpadeos, salvo la prueba de latencia: avisa antes, se puede cancelar y cambia menos de una vez por segundo.
