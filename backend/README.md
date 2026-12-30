# El servidor

FastAPI con la forma de NestJS: módulos, controladores, servicios e inyección por constructor.

```text
src/
├─ core/         configuración, base de datos, contenedor y servidor web. No conoce los módulos
├─ common/       los decoradores de las rutas y la hora
├─ connectors/   una carpeta por herramienta: postgres, mariadb, huggingface, websocket, aws
├─ modules/
│  ├─ earthquakes/  el catálogo del USGS y sus consultas
│  ├─ impact/       el impacto por país: la IA o, si no puede, las reglas
│  ├─ live/         el contrato de los avisos en vivo
│  └─ monitoring/   busca sismos nuevos, los hace estimar y avisa
├─ app_module.py    conecta todo
├─ migrations.py    deja la base al día
└─ cli.py           serve, migrate y refresh
```

**Reglas,** que vigila `tests/repo/test_structure.py`: un módulo usa a otro solo por su puerta y le habla a un contrato, nunca a una herramienta; cada herramienta vive en su conector; un controlador no toca las tablas.

**Agregar una herramienta** es crear su carpeta en `connectors/` y sumarla a la lista de `connectors/__init__.py`.

## Trabajar en él

```bash
uv sync
docker compose -f tests/databases.yml up -d --wait     # PostgreSQL y MariaDB para las pruebas, en memoria
uv run pytest                                          # lo que usa una base corre en las dos
uv run ruff check . && uv run mypy
DATABASE_HOST=localhost DATABASE_PASSWORD=… uv run python -m src.cli serve
```

`tests/contract/recorded.json` guarda lo que respondía el servidor anterior. La web y la aplicación del celular dependen de eso: si una prueba de ahí falla, el cambio las rompe.

Las variables de entorno están en [DEPLOYMENT.md](../DEPLOYMENT.md).
