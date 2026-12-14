# Prueba local M5 · solo PC, sin conectar el Stick

**Qué se prueba:** que el asistente funciona en tu PC con una imagen sintética. No se conecta nada a la TV, el Stick no se toca y la foto no sale del PC.

1. Usa una compilación de confianza. Verifica la huella del archivo y descomprímelo en una carpeta nueva. Si Windows bloquea el ejecutable, detén la prueba.
2. Elige una foto horizontal. Mueve el recuadro con el ratón y con las flechas, y acerca con la rueda. Comprueba que la vista «Así se verá en la TV» cambia al instante.
3. Prueba también una foto vertical. Debe salir el aviso rojo, y «Confirmar encuadre» queda bloqueado hasta marcar la casilla. Prueba «Atrás» y «Cancelar».
4. Pulsa «Crear paquete». Deben aparecer todas las comprobaciones con ✓.
5. En Estado debe poner «Preparada · sin confirmación de la TV». Si en algún momento dice «importada» sin haber cargado un recibo, es un fallo: avísanos.
6. «Abrir carpeta» muestra `Documentos\IVANDRA\paquetes\<id>` con solo `manifest.json` y `photo-1.jpg`. Tu foto original debe seguir igual, con la misma fecha y el mismo tamaño.
7. Si algo falla, anota la versión del sistema, el paso y el mensaje de error. Reproduce el fallo con una imagen sintética antes de compartir detalles.
