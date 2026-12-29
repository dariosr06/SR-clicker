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

SR Clicker es una aplicación de escritorio Win32 (Python y Qt). Necesita runFullTrust para mover el puntero y hacer clic en otras ventanas con SendInput, y para reservar la tecla global F8 con RegisterHotKey, que activa y pausa el control. No pide permisos de administrador, no instala servicios ni controladores y no accede a internet.

## Notas para la certificación

La aplicación necesita una cámara. No hace falta cuenta.

1. Abre SR Clicker, elige la cámara y pulsa «Empezar». Windows puede pedir permiso para la cámara.
2. Pulsa F8 o el botón de activar.
3. Enseña la palma a la cámara con el índice levantado y los demás dedos doblados: el puntero sigue al índice.
4. Levanta el pulgar para hacer clic y el meñique para el clic derecho.
5. Cierra el puño con la palma hacia la cámara y súbelo o bájalo para desplazar.
6. Pulsa F8 para pausar. Al mover el ratón físico, el control se cede al momento.

Al cerrar la ventana, la aplicación termina y la cámara se apaga. Sin cámara, la aplicación se abre igual y lo explica en la pantalla de inicio.

## Clasificación por edades (IARC)

Sin violencia, sexo, lenguaje malsonante, drogas ni apuestas. Sin compras, sin contacto entre usuarios, sin ubicación y sin contenido de internet.

## Imágenes

- Logotipo de 300 × 300: `empaquetado/salida/logo-tienda-300.png`.
- Capturas PNG de al menos 1366 × 768. Tienen que ser de la aplicación en uso.

## Publicar una versión

1. Sube `__version__` en `src/sr_clicker/__init__.py`.
2. `.venv\Scripts\python empaquetado\crear.py programa` y después `paquete`.
3. Comprueba el programa: `"empaquetado\salida\SR Clicker\SR Clicker.exe" --comprobar foto.jpg resultado.json`.
4. Sube el `.msix` de `empaquetado\salida` a Partner Center. No hace falta firmarlo: lo firma Microsoft.
