# 🎨 Diseño: ventana de SR Clicker

> **Estado:** rediseño del 2026-12-28, con tema claro, oscuro y del PC. Es una herramienta: la ventana informa y no distrae.

## Idea

**Un guante que hace lo que la aplicación ve.** Si levantas el pulgar, levanta el suyo, y al lado de cada dedo pone qué hace. Es la leyenda y la respuesta a la vez, y también el icono. Es el único elemento llamativo: lo demás es sobrio.

El verde pino y el amarillo salen de ahí: amarillo de guante de señales, que con un borde oscuro se distingue sobre la piel y sobre casi cualquier habitación. De un tema al otro se intercambian los papeles: botón amarillo en el oscuro, verde en el claro.

```yaml
name: "SR Clicker"
glove: { yellow: "#F6D743", pine: "#10302A" }   # iguales en los dos temas, y también sobre la cámara
colors:            #  oscuro      claro
  ground:     ["#10302A", "#E3ECE6"]   # fondo
  surface:    ["#173D35", "#F6F9F6"]   # panel y listas
  stage:      ["#0A211D", "#CBD9D0"]   # detrás de la cámara
  text:       ["#EEF4EC", "#10302A"]
  muted:      ["#A9C2B6", "#46625A"]   # texto secundario
  line:       ["#7FA294", "#64807A"]   # bordes de controles, 3:1 sobre ground y surface
  accent:     ["#F6D743", "#155347"]   # botón principal, casillas y lo elegido
  on_accent:  ["#10302A", "#FBE871"]
  error:      ["#FFA899", "#A32E1C"]
  rest:       ["#3A6B5E", "#B4C9BE"]   # el guante cuando no se ve la mano
typography:        # las dos vienen con Windows
  titles: "Bahnschrift"             # la de las señales de tráfico: estado, botón principal y títulos
  body: "Segoe UI Variable Text"
  sizes: [14, 18, 26, 36]
spacing: [8, 16, 24]
```

## Vistas

| Vista | Contenido | Requisitos |
|---|---|---|
| **Principal** | A la izquierda, la cámara de borde a borde con la mano y la zona (lo de fuera, oscurecido), y debajo lo que cambia cómo se usa la imagen. A la derecha, el estado, el guante, Activar/Pausar, los gestos y el tema | REQ-06, REQ-10, REQ-21 |
| **Calibración** | Pantalla completa, un objetivo cada vez, progreso «2 de 4» y cómo cancelar | REQ-09 |
| **Gestos** | Una lista de acciones por dedo junto al guante, y el puño y el gesto de rock con su dibujo, su casilla y cómo se hacen; avisos y «Valores por defecto». Se aplica al momento | REQ-18, REQ-19, REQ-20 |
| **Ajustes** | Cámara, mano preferente, tamaño y posición de la zona, suavizado (dos controles) y tecla | REQ-13, REQ-14 |
| **Pruebas** | Temblor, latencia y puntería, con resultado y objetivo | REQ-11 |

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
- Todo se maneja con teclado, con el foco visible: en los botones rellenos, un aro por dentro.
- La X cierra del todo: la cámara no se queda encendida sin que se note. Para dejarlo de fondo está «Ocultar en la bandeja», que lo avisa.
- La zona se cambia arrastrando, con las flechas y con deslizadores (WCAG 2.5.7).
- El icono de la bandeja cambia de dibujo con el estado, no solo de color.
- Escape cancela la calibración.
- Sin parpadeos, salvo la prueba de latencia: avisa antes, se puede cancelar y cambia menos de una vez por segundo.
- El tema por defecto es el del PC y cambia con él sin reiniciar. Los colores se piden a `theme.palette()` al pintar: ninguno se guarda.
- Sobre la cámara, siempre amarillo con borde pino, sea cual sea el tema.
- Los botones deshabilitados llevan el borde discontinuo, no solo otro color.
- Lo único que se anima es el guante, y solo cuando se mueve la mano.
