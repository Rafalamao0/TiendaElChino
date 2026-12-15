# Ventas y boletas

## Arrancar
1. Instala Python 3 desde python.org (marca "Add Python to PATH").
2. Descomprime la carpeta y abre `INICIAR.bat`. Se abre http://127.0.0.1:5000

## Probar (modo beta)
La primera vez se crea `config.json`. Pon tu RUC y razón social; deja MODDATOS y el certificado vacío.
Por seguridad, el envío a SUNAT está deshabilitado de forma predeterminada.

## Modo local de tienda
Con `"envio_sunat_habilitado": false` (valor predeterminado), los productos y las ventas se guardan en esta computadora.
Puedes imprimir notas internas de venta con folio `NV`, pero la aplicación bloquea el envío y la consulta a SUNAT.
La nota impresa indica que no es un comprobante autorizado por SUNAT.

## Respaldar y restaurar
- Usa **Exportar respaldo** para descargar un JSON con el catálogo, las ventas y sus estados.
- Guarda ese archivo fuera de la carpeta de la aplicación y en un lugar seguro; puede contener DNI y nombres de clientes.
- **Importar respaldo** reemplaza todos los datos del modo actual. Exporta primero los datos actuales si quieres conservarlos.
- Los respaldos solo se pueden restaurar en el mismo modo (beta o producción). No incluyen credenciales SOL, certificados ni archivos XML/CDR.

## Preparar el modo online con Supabase
La app usa Flask, por lo que Supabase guarda los datos pero no ejecuta `app.py`. Para usar la misma tienda desde varios dispositivos, aloja la app Flask como servicio web (por ejemplo, en Render) y usa Supabase PostgreSQL como base compartida. En este modo la página también se sirve desde Flask; GitHub Pages no ejecuta el backend.

1. Crea un proyecto Supabase y copia la URI de conexión PostgreSQL del **Transaction pooler**.
2. Despliega este proyecto como servicio Python. Usa `pip install -r requirements.txt` como comando de instalación y `gunicorn app:app` como comando de inicio.
3. Configura estas variables privadas en el servicio:
   - `DATABASE_URL`: URI PostgreSQL del pooler de Supabase.
   - `APP_PASSWORD`: contraseña compartida de acceso a la tienda.
   - `SECRET_KEY`: valor aleatorio largo para firmar las sesiones.
   - Opcional: `STORE_RUC`, `STORE_NAME`, `STORE_SERIE`, `STORE_MODE` (`beta` o `produccion`) y `STORE_LAST_NUMBER`.
4. La app crea las tablas de la tienda al iniciar. Si la tabla de productos está vacía, carga el catálogo inicial de `productos.json`.

No subas `config.json`, `.env`, certificados ni respaldos al repositorio. La app requiere `APP_PASSWORD` y `SECRET_KEY` en modo remoto y mantiene deshabilitado el envío a SUNAT salvo que se autorice y configure expresamente. No compartas la URI PostgreSQL ni la contraseña de la tienda.

El plan gratuito de Supabase puede pausar proyectos inactivos; no significa que borre sus datos a los 30 días. Conserva respaldos periódicos fuera de Supabase y recuerda que la restauración sustituye los datos actuales. Revisa los límites y condiciones vigentes antes de usarlo con ventas reales.

## Pasar a real (solo cuando beta acepte)
En `config.json`:
- "modo": "produccion"
- "usuario_sol" / "clave_sol": un usuario SOL secundario con permiso de envío
- "certificado": nombre del archivo .pfx (en esta carpeta) y "clave_certificado"
- "serie" y "ultimo_numero": una serie nueva, o el último número que ya emitiste en ella
Reinicia la app. Las ventas de prueba quedan separadas.

Antes confirma con tu contador: tu registro como emisor desde sistema propio, el certificado
cargado en SOL, tu régimen (la app calcula IGV 18% en todos los productos; no sirve para
productos exonerados ni para Nuevo RUS) y los requisitos de la boleta impresa
(el ticket incluido es básico: no trae QR ni hash).

## Reglas
- El dueño debe autorizar expresamente el envío antes de habilitar `envio_sunat_habilitado`. Solo entonces se puede iniciar sesión con el usuario SOL secundario (sin anteponer el RUC); las credenciales se mantienen en memoria y SUNAT las valida al enviar.
- Cada venta creada con el envío deshabilitado queda marcada como local y no se enviará automáticamente si la opción se habilita más adelante.
- Sin `DATABASE_URL`, los productos y las boletas se guardan localmente. Con `DATABASE_URL`, se guardan en PostgreSQL compartido; cerrar sesión no borra los datos.
- Al registrar un producto, ingresa el precio base sin IGV. La app calcula el 18% y muestra el precio final.
- También puedes ingresar un precio que ya incluya IGV; el catálogo guarda y muestra el precio base y el final.
- Los productos que ya estaban en el catálogo conservan su precio final anterior; se muestra también la base imponible calculada.
- El catálogo se ordena alfabéticamente. El listado tiene desplazamiento propio.
- Las boletas ya enviadas se pueden archivar y restaurar manualmente desde la lista. Archivar solo las oculta en la app; no elimina datos locales ni cambia lo registrado en SUNAT.
- Registra cada venta real cuando ocurre.
- El resumen se envía como máximo 7 días después.
- Editar o eliminar solo antes de enviar. Después: baja o nota de crédito (la app aún no las hace).
- Si un envío falla por conexión, revisa en SOL si llegó antes de reintentar.
- En modo local, respalda la carpeta `datos`; en cualquier modo, usa **Exportar respaldo**. No compartas `config.json` ni el .pfx.
