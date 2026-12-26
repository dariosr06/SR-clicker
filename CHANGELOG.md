# Cambios

Formato de [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Sin publicar]

### Añadido

- Dominio del puntero (`src/sr_clicker/domain`): zona, calibración de cuatro esquinas, suavizado, pose de señalar, cesión al ratón y estados, con sus tests.
- Ventana con vista previa, estado, zona ajustable e icono en la bandeja (`abrir.pyw`).
- Cámara, modelo, puntero de Windows y bucle de control en la aplicación. Si la cámara se pierde, el modelo se atasca o Windows bloquea la pantalla, el control se para, suelta los botones y explica qué pasa.
- Doble clic aunque se tarde casi un segundo, y registro numérico de cada sesión para ver por qué falla un clic.
- Clic izquierdo con el pulgar y derecho con el meñique, con arrastre, en el puntero de prueba.
- Scripts de medida y puntero de prueba en `lab/`.
