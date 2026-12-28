# 🎨 Diseño: ventana de SR Clicker

> **Estado:** segundo rediseño, 2026-12-28, elegido por Dario entre tres bocetos. El anterior, con un guante amarillo sobre verde pino, le pareció artificial (REJECTED-08).

## Idea

**Tu mano es la interfaz.** La cámara ocupa toda la ventana y encima se dibujan las líneas de la mano: los 21 puntos que ve el modelo. Al hacer clic, el dedo se ilumina y sale qué está haciendo. Todo lo demás flota encima y se aparta: una barra abajo y, solo si se pide, un panel a la derecha.

Las manos dibujadas (inicio, gestos, ayuda e icono) salen de puntos de manos reales, con las mismas líneas. Por eso no parecen iconos sueltos.

Los colores son neutros y hay un solo verde: el color lo pone la imagen.

```yaml
name: "SR Clicker"
over_camera: { ink: "#0B1410", bone: "#FFFFFF", live: "#54E0A0" }   # iguales en los dos temas
colors:            #  claro       oscuro
  ground:     ["#F7F7F5", "#1B1D1C"]   # fondo del inicio, la ayuda y la calibración
  surface:    ["#FFFFFF", "#262928"]   # la barra y el panel
  soft:       ["#EDEFED", "#353938"]   # relleno de botones y listas
  stage:      ["#DDDFDC", "#111312"]   # mientras no hay imagen
  text:       ["#1B1D1C", "#F2F4F2"]
  muted:      ["#5C615E", "#A9AFAB"]
  line:       ["#7F8582", "#858C89"]   # bordes de controles, 3:1
  accent:     ["#1F5C44", "#7FD1AB"]
  on_accent:  ["#FFFFFF", "#0E2A1D"]
  error:      ["#B3261E", "#FFB4AB"]
  hand:       ["#D3DED8", "#46554E"]   # manos dibujadas
  bones:      ["#5F7A6D", "#A3BBB0"]   # y sus líneas
typography:        # todas vienen con Windows
  titles: "Segoe UI Variable Display"
  body: "Segoe UI Variable Text"
  icons: "Segoe Fluent Icons"
  sizes: [13, 14, 16, 20, 28, 40]
spacing: [8, 16, 24]
```

## Vistas

| Vista | Contenido | Requisitos |
|---|---|---|
| **Inicio** | Título, «Cómo se usa», las cámaras conectadas y «Empezar»; a la derecha, la mano dibujada. La cámara está apagada | REQ-22, REQ-23, RNF-08 |
| **Cómo se usa** | Una página con cada gesto, su dibujo y qué hace ahora mismo; debajo, doble clic, arrastrar, F8, el ratón, la zona y calibrar | REQ-23 |
| **Principal** | La cámara a toda la ventana, con la mano y la zona (lo de fuera, oscurecido). Abajo, estado, tres iconos y Activar/Pausar | REQ-06, REQ-10 |
| **Panel Gestos** | Qué hace cada dedo, el puño y su sentido, el gesto de rock y «Como al principio». Se aplica al momento | REQ-18 a REQ-20 |
| **Panel Zona** | Tamaño y posición, o quitar la calibración; y calibrar | REQ-08, REQ-09 |
| **Panel Ajustes** | Cámara, espejo, tema y ocultar la ventana | REQ-21, REQ-22 |
| **Calibración** | Pantalla completa, un objetivo cada vez, progreso «2 de 4» y cómo cancelar | REQ-09 |
| *Pendiente* | Mano preferente, suavizado y tecla en Ajustes; vista de pruebas | REQ-11, REQ-13, REQ-14 |

## Textos de estado

El titular dice el estado y debajo, más pequeño, qué hacer. Si hay un aviso, ocupa ese segundo sitio.

| Estado | Titular | Debajo |
|---|---|---|
| Pausado | En pausa | Pulsa F8 para activar. |
| Buscando mano | Buscando la mano | Levántala ante la cámara y señala con el índice. |
| Controlando | Controlando el puntero | Sigue a tu índice. F8 lo pausa. |
| Desplazando | Desplazando | Sube o baja el puño. Ábrelo para parar. |
| Cedido al ratón | Cedido al ratón | Vuelvo cuando lo sueltes. |
| Calibrando | Calibrando | Sigue los círculos de la pantalla. |
| Error | No puedo usar la cámara | Causa y siguiente paso |

## Reglas

- El estado se reconoce por el texto y no solo por el color.
- Todo se maneja con teclado. El aro del foco sale cuando se llega con el teclado. Esc cierra el panel y la ayuda, y el foco vuelve a lo que los abrió.
- La X cierra del todo: la cámara no se queda encendida sin que se note. Para dejarlo de fondo está «Ocultar la ventana», que lo avisa.
- La zona se cambia arrastrando, con las flechas y con deslizadores (WCAG 2.5.7).
- El icono de la bandeja cambia de dibujo con el estado, no solo de color.
- Escape cancela la calibración.
- Sin parpadeos, salvo la prueba de latencia: avisa antes, se puede cancelar y cambia menos de una vez por segundo.
- El tema por defecto es el del PC y cambia con él sin reiniciar. Los colores se piden a `theme.palette()` al pintar: ninguno se guarda.
- Sobre la cámara, siempre blanco y verde claro con una sombra oscura debajo, sea cual sea el tema: tienen que verse sobre cualquier imagen.
- Nada se anima solo: lo que se mueve es tu mano.
- Las explicaciones van en «Cómo se usa», no repartidas por la ventana (petición de Dario).
