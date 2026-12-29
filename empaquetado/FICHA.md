# Ficha de la Microsoft Store

Textos para copiar en Partner Center. Si cambia la aplicación, cambia también esto.

## Datos

| Campo | Valor |
|---|---|
| Nombre | SR Clicker |
| Página en la Store | https://apps.microsoft.com/detail/9MVQ2CMT87PH |
| Categoría | Utilidades y herramientas |
| Precio | Gratis |
| Idioma | Español (España) |
| Política de privacidad | https://dariosr06.github.io/SR-clicker/privacidad.html |
| Web y soporte | https://github.com/dariosr06/SR-clicker |
| Dispositivos | Solo PC, x64 |
| Requisitos | Cámara (obligatoria), 8 GB de memoria recomendados |

## Descripción

SR Clicker convierte tu cámara en un ratón. Señala con el índice y el puntero de Windows sigue tu dedo.

Qué puedes hacer:
- Mover el puntero con el índice.
- Hacer clic, doble clic y arrastrar levantando el pulgar.
- Hacer clic derecho levantando el meñique.
- Desplazar páginas con el puño cerrado, subiéndolo o bajándolo.
- Abrir la vista de tareas con el índice y el meñique levantados y el dorso de la mano hacia la cámara.

Tú decides qué hace cada dedo, qué parte de la imagen equivale a la pantalla y en qué sentido se desplaza la página. Si quieres más precisión, la calibración son cuatro esquinas y una comprobación.

Tienes el control en todo momento. La cámara está apagada hasta que pulsas «Empezar», la tecla F8 activa y pausa, y si mueves el ratón de siempre, manda el ratón.

Todo se procesa en tu PC. No se guarda ni se envía ninguna imagen, y la aplicación no se conecta a internet.

Necesitas una cámara. Funciona mejor con buena luz y la mano a la vista. Si usas el móvil como cámara por Wi-Fi, el puntero irá con algo de retraso. No controla las ventanas que se abren como administrador.

## Descripción corta

Mueve el puntero de Windows, haz clic y desplázate con la mano delante de la cámara.

## Características

- El puntero sigue a tu dedo índice
- Clic, doble clic, clic derecho y arrastre
- Desplazamiento con el puño cerrado
- Cada dedo hace lo que elijas
- Calibración de cuatro esquinas
- Tema claro, oscuro o el de Windows
- Las imágenes no salen de tu PC

## Términos de búsqueda

ratón con cámara, control por gestos, puntero con la mano, webcam, manos libres

## Justificación de runFullTrust

En inglés, para los revisores. Máximo 500 caracteres.

SR Clicker is a Win32 desktop app (Python, Qt) that controls the Windows pointer with one hand in front of a webcam. It needs runFullTrust to move the pointer, click, scroll and open Task View in other windows with SendInput, its main function, and to register the global hotkey F8 (RegisterHotKey) that turns control on and off. It never asks for admin rights, installs no services or drivers and does not use the internet. Camera images are never saved or sent.

## Notas para la certificación

En inglés. Van en «Información adicional sobre pruebas»; los clientes no las ven.

The app needs a webcam. No account or sign-in is required. The interface is in Spanish.

1. Open SR Clicker, choose the camera and press "Empezar" (Start). Windows may ask for camera permission.
2. Press F8, or the activate button, to turn the control on.
3. Show your palm to the camera with the index finger up and the other fingers folded: the pointer follows the index finger.
4. Raise the thumb to click. Raise the little finger to right-click.
5. Close your fist with the palm side facing the camera and move it up or down to scroll.
6. Press F8 to pause. Moving the physical mouse takes over immediately.

Closing the window ends the app and turns the camera off. Without a camera the app still opens and says so on the start screen.

Camera images are processed in memory on the PC. They are never saved or sent, and the app does not access the internet.

## Términos de licencia adicionales

SR Clicker es software libre con licencia GNU GPL v3.0, que sustituye a los términos de licencia estándar en lo que se contradigan. Texto completo: https://github.com/dariosr06/SR-clicker/blob/main/LICENSE. Las licencias de los componentes de terceros están en Ajustes > Licencias.

## Clasificación por edades (IARC)

Sin violencia, sexo, lenguaje malsonante, drogas ni apuestas. Sin compras, sin contacto entre usuarios, sin ubicación y sin contenido de internet.

## Imágenes

- Logotipo de 300 × 300: `empaquetado/salida/logo-tienda-300.png`.
- Capturas PNG de al menos 1366 × 768: `empaquetado/salida/capturas/`, con una mano dibujada.

## Publicar una versión

1. Sube `__version__` en `src/sr_clicker/__init__.py`.
2. `.venv\Scripts\python empaquetado\crear.py programa` y después `paquete`.
3. Comprueba el programa: `"empaquetado\salida\SR Clicker\SR Clicker.exe" --comprobar foto.jpg resultado.json`.
4. Sube el `.msix` de `empaquetado\salida` a Partner Center. No hace falta firmarlo: lo firma Microsoft.
