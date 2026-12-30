# Dónde puede correr

El mismo código corre en tres lugares. Cambian las variables de entorno, no el programa.

| Pieza | Docker | Vercel, Railway y Supabase | AWS |
|---|---|---|---|
| Página | Caddy | Vercel | S3 y CloudFront |
| Servidor | Compose | Railway | Lambda dormida, o ECS siempre encendido |
| Base | MariaDB | Supabase (PostgreSQL) | Aurora que duerme, o RDS siempre encendida |
| Avisos en vivo | WebSocket | Consulta cada minuto | Consulta, o WebSocket |
| Buscar sismos | Reloj propio, cada 3 minutos | Al abrir la página | Al abrir la página y una vez al día, o reloj propio |

**Dormir es solo para mostrar el proyecto sin gastar.** Con usuarios de verdad se deja siempre encendido: `REFRESH=loop`, `LIVE=ws` y `DATABASE_POOL=keep`, que son los valores normales.

## Las variables

| Variable | Qué elige | Normal |
|---|---|---|
| `DATABASE_ENGINE` | `postgres` o `mariadb` | `postgres` |
| `DATABASE_URL`, o `DATABASE_HOST`, `_PORT`, `_NAME`, `_USER` y `_PASSWORD` | Dónde está la base | Obligatoria |
| `DATABASE_SSL` | `off`, `require` o `verify` | `off` |
| `DATABASE_POOL` | `keep` guarda las conexiones; `none` las cierra tras cada pedido, para que Aurora se duerma | `keep` |
| `DATABASE_AUTH` | `password`, o `iam` en AWS | `password` |
| `REFRESH` | `loop` revisa el USGS solo; `visit`, cuando alguien abre la página | `loop` |
| `LIVE` | `ws` o `poll` | `ws` |
| `POLLING_INTERVAL_SECONDS` | Cada cuánto se revisa | `180` |
| `HUGGINGFACE_API_TOKEN` | La IA. Vacía, se estima por reglas | Vacía |
| `AI_DAILY_LIMIT` | Cuántas estimaciones por día puede pedir | `200` |
| `CORS_ORIGINS` | Desde qué páginas se puede llamar | `http://localhost:3000` |
| `NEXT_PUBLIC_API_URL` | Al construir la página: dónde está el servidor visto desde el navegador. Vacía, comparten dirección | `http://localhost:8000` |

Las claves también se leen de un archivo, con `_FILE` al final. Si falta algo, el servidor no parte y dice qué.

## Docker

```bash
cp .env.example .env          # y cambie las dos contraseñas
docker compose up -d --build  # http://localhost:3000
```

Una base creada con una versión anterior se sigue usando: al encender se le agrega lo que falta.

## Vercel, Railway y Supabase

1. **Supabase:** crear el proyecto y correr [`deploy/railway/database.sql`](deploy/railway/database.sql), que entrega la dirección de la base. Usa «Session pooler» porque la conexión directa solo funciona por IPv6, y Railway no la alcanza.
2. **Railway:** un servicio desde este repositorio, con `/backend` como carpeta raíz y `/health` como revisión de salud. Las variables están en [`deploy/railway/variables.env`](deploy/railway/variables.env); aparte se agregan `DATABASE_URL` y, si se quiere, la clave de la IA. El plan gratuito duerme el servidor solo y lo deja en California.
3. **Vercel:** un proyecto con `frontend` como carpeta raíz y `NEXT_PUBLIC_API_URL` con la dirección de Railway.

## AWS

Con el repositorio privado `cloud-modules` al lado de este:

```bash
node ../cloud-modules/cloud.mjs up . --modo=portafolio    # dormido sin visitas
node ../cloud-modules/cloud.mjs up . --horas=4            # siempre encendido; se apaga solo, para probarlo
node ../cloud-modules/cloud.mjs down .                    # borra todo y comprueba que no quede nada
```

Muestra qué crea y cuánto gasta antes de hacerlo. La clave de la IA es opcional y se guarda en Parameter Store con el nombre `/monitor/huggingface`.

## El celular (Expo)

El teléfono y el computador deben estar en la misma red, con los puertos 8000 y 8081 permitidos.

```bash
docker compose up -d db backend
cd mobile && npm install && npx expo start --lan     # y se escanea el código con Expo Go
```

La aplicación encuentra el servidor sola: usa la dirección de Expo y el puerto 8000. Para otra, `EXPO_PUBLIC_API_URL=http://192.168.1.50:9000/api`. Con Docker: escribir la dirección del computador en `LAN_IP`, dentro de `.env`, y `docker compose --profile mobile up -d`.

En el navegador: `EXPO_PUBLIC_API_URL=http://localhost:8000/api npx expo start --web --port 8081`.

## Si algo falla

| Qué se ve | Qué hacer |
|---|---|
| La página dice que no pudo conectarse | Abrir `/health` del servidor. Si responde, falta la dirección de la página en `CORS_ORIGINS` |
| «model not supported by any provider» en los registros | Elegir un modelo de https://router.huggingface.co/v1/models. Mientras tanto se estima por reglas |
| El teléfono no conecta | Abrir `http://<dirección del computador>:8000/docs` desde el teléfono: si no carga, es la red o el cortafuegos |
