# Cambios

Formato de [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Sin publicar]

### Añadido

- Tema claro, oscuro o el del PC.
- Un guante dibujado que imita tu mano y dice qué hace cada dedo.
- Puño cerrado con la palma a la cámara: subirlo o bajarlo desplaza la página mientras siga cerrado.
- Gesto de rock (índice y meñique) con el dorso de la mano hacia la cámara: Windows+Tab.
- Los dos se encienden y apagan en «Gestos…», la ventana que antes se llamaba «Dedos…».
- Dominio del puntero (`src/sr_clicker/domain`): zona, calibración de cuatro esquinas, suavizado, pose de señalar, cesión al ratón y estados, con sus tests.
- Calibración guiada: cuatro esquinas y una comprobación en el centro.
- Cada dedo (pulgar, corazón y meñique) hace la acción que se elija: clic izquierdo, doble, derecho, central o nada.
- La zona, los dedos y la calibración se recuerdan al cerrar.
- Ventana con vista previa, estado, zona ajustable e icono en la bandeja (`abrir.pyw`).
- Cámara, modelo, puntero de Windows y bucle de control en la aplicación. Si la cámara se pierde, el modelo se atasca o Windows bloquea la pantalla, el control se para, suelta los botones y explica qué pasa.
- Doble clic aunque se tarde casi un segundo, y registro numérico de cada sesión para ver por qué falla un clic.
- Clic izquierdo con el pulgar y derecho con el meñique, con arrastre, en el puntero de prueba.
- Scripts de medida y puntero de prueba en `lab/`.

### Cambiado

- Ventana, calibración, diálogo de gestos e iconos rediseñados.
- El doble clic ya no exige ir deprisa ni tener el pulso firme: hasta un segundo entre toques.
- MediaPipe pasa de la 1.5.0 a la 0.10.21, porque la nueva envía estadísticas de uso a Google. Un test vigila que no vuelva a pasar.

### Corregido

- El meñique se reconoce sin estirarlo del todo.
- El corazón se reconoce sin estirarlo del todo, y levantarlo ya no se confunde con levantar también el pulgar.
- Un clic hecho justo después de otro, en un sitio distinto, caía donde el primero.
