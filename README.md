# Tienda El Chino · GitHub Pages

Sitio estático para consultar el catálogo, administrar productos y registrar ventas desde el
navegador. No necesita Python ni servidor.

## Publicar

Configura GitHub Pages para publicar desde la rama principal y la carpeta raíz del repositorio.
Mantén estos archivos juntos:

- `index.html`: la página web.
- `productos.json`: catálogo inicial que carga la página.

Al cambiar el catálogo inicial, actualiza `productos.json` y sube el cambio a GitHub.

## Datos y limitaciones

Los productos y ventas agregados desde la página se guardan en el almacenamiento local del
navegador. No se sincronizan entre visitantes ni dispositivos; exporta respaldos con frecuencia.
La página no se conecta a SUNAT ni genera comprobantes oficiales. Es un registro interno.

El archivo `.gitignore` conserva exclusiones para datos locales y archivos privados; no es necesario
para que GitHub Pages sirva la página.

comandos de actualización de el código 

git add -A
git commit -m "Describe el cambio"
git push
