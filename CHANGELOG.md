# Cambios

Formato de [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Sin publicar]

### Añadido

- Programa y paquete MSIX para la Microsoft Store (`empaquetado/crear.py`), con las licencias de todo lo que incluye.
- En Ajustes: versión, licencias y política de privacidad.
- Identidad definitiva de la Store y enlaces al repositorio de dariosr06.
- Abrirla cuando ya está abierta enseña su ventana en vez de fallar por la tecla F8.
- Tema claro, oscuro o el del PC.
- Pantalla de inicio: se elige la cámara por su nombre y se pulsa «Empezar». Hasta entonces está apagada.
- «Cómo se usa»: una página con todos los gestos y lo que hacen con tus ajustes.
- El desplazamiento con el puño se puede invertir.
- Las líneas de tu mano sobre la imagen; el dedo que hace clic se ilumina y dice qué hace.
- Cambiar de cámara desde Ajustes.
- Puño cerrado con la palma a la cámara: subirlo o bajarlo desplaza la página mientras siga cerrado.
- Gesto de rock (índice y meñique) con el dorso de la mano hacia la cámara: Windows+Tab.
- Los dos se encienden y apagan en Gestos.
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

- La licencia es GPL-3.0.
- Aplicación rediseñada: la cámara ocupa toda la ventana, con una barra abajo y los ajustes en un panel.
- La calibración se une al nombre de la cámara. Las guardadas antes valen para la primera de la lista.
- El doble clic ya no exige ir deprisa ni tener el pulso firme: hasta un segundo entre toques.
- MediaPipe pasa de la 1.5.0 a la 0.10.21, porque la nueva envía estadísticas de uso a Google. Un test vigila que no vuelva a pasar.

### Corregido

- Si la cámara tarda en abrirse la primera vez, ya no dice que «ha vuelto».
- Abre antes y gasta unos 28 MB menos: ya no carga librerías de MediaPipe que no usa.
- El meñique se reconoce sin estirarlo del todo.
- El corazón se reconoce sin estirarlo del todo, y levantarlo ya no se confunde con levantar también el pulgar.
- Un clic hecho justo después de otro, en un sitio distinto, caía donde el primero.
