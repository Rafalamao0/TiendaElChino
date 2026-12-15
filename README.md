# Tienda El Chino · Ventas y boletas

App para registrar las ventas diarias de la tienda, con aviso al superar S/ 700 por venta,
revisión del día y, cuando el dueño lo habilite, envío del resumen diario de boletas a SUNAT.

> **GitHub Pages no puede ejecutar esta app.** Pages solo sirve páginas estáticas y esta app
> necesita Python (Flask). Usa GitHub para guardar el código y ejecútala en tu PC o en un servidor.

## Opción A: en tu PC
1. Instala Python 3 (marca "Add Python to PATH").
2. Abre `INICIAR.bat`. Se abre (tul local service)
3. La primera vez se crea `config.json` (no se sube a GitHub). Ahí pones RUC, razón social y serie.

Los datos quedan en la carpeta `datos/` (tampoco se sube a GitHub). Haz copias de seguridad
con la opción de respaldo de la app.

## Opción B: en un servidor 
Usa el `Procfile` (`gunicorn app:app`) y PostgreSQL. Variables de entorno **privadas**
(nunca en el repositorio):

| Variable | Para qué |
|---|---|
| `DATABASE_URL` | Conexión a PostgreSQL. Activa el modo remoto |
| `APP_PASSWORD` | Contraseña para entrar a la app (obligatoria en modo remoto) |
| `SECRET_KEY` | Texto largo y aleatorio para las sesiones (obligatoria) |
| `APP_ORIGIN` | Dirección pública de la app, ej. `https://tienda.onrender.com` |
| `STORE_RUC`, `STORE_NAME`, `STORE_SERIE`, `STORE_MODE`, `STORE_LAST_NUMBER` | Datos de la tienda (opcionales) |

En modo remoto la app sirve para **registrar ventas**. El envío a SUNAT necesita el certificado
digital y guardar los XML en disco, y eso solo está preparado para la ejecución en tu PC.

## Envío a SUNAT (solo si tienes certificado)
Viene **desactivado**: `"envio_sunat_habilitado": false` en `config.ejemplo.json`. Mientras
esté así, las ventas se guardan como registro interno (serie `NV`) y no se envían nada.

Para activarlo, en tu PC, en `config.json`:
1. `"envio_sunat_habilitado": true`
2. Prueba primero con `"modo": "beta"`. Cuando SUNAT acepte, cambia a `"produccion"`.
3. `"certificado"` / `"clave_certificado"`: tu archivo `.pfx` (en la carpeta de la app) y su clave.
4. La clave SOL se pide al iniciar sesión en la app; no se guarda en disco.
5. `"serie"` y `"ultimo_numero"`: coordina la numeración con tu contador.


## Reglas
- Registra cada venta real cuando ocurre.
- El resumen diario se envía como máximo 7 días calendario después.
- Editar o eliminar solo antes de enviar. Después corresponde baja o nota de crédito.
- La app calcula IGV 18 %; no sirve para Nuevo RUS ni productos exonerados.

git remote add origin https://github.com/Rafalamao0/UPN_RGY.git
git branch -M main
git push -u origin main
