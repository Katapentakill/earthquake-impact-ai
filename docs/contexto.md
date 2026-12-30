# Contexto para continuar

Actualizado el 30-dic-2026. Con esto otra sesión puede seguir sin preguntar.

**En una frase:** un tablero, y una aplicación de celular, que siguen los sismos del mundo de magnitud 4,5 o más y estiman su impacto.

## Estado
| Pieza | Estado |
|---|---|
| Web y celular (Expo) | Terminados. Falta probar la aplicación en un teléfono de verdad |
| Servidor | Rehecho por módulos y conectores el 30-dic-2026. Responde lo mismo que el anterior, comprobado contra lo que se grabó de él, con MariaDB y con PostgreSQL |
| Docker | Funciona, y conserva una base creada con la versión anterior |
| AWS, Vercel, Railway y Supabase | Es parte de `CV_Alexander_Tapia/github/plan_en_vivo.md`; el avance se anota ahí |

## Reglas
- **Idioma del código.** El servidor va en inglés, con comentarios en español. La web y el celular ya estaban en español y siguen así. Las tablas y las claves de las respuestas conservan sus nombres, porque de ellas dependen las pantallas y las bases que ya existen.
- **Lo normal es estar siempre encendido.** Dormir (`REFRESH=visit`, `LIVE=poll`, `DATABASE_POOL=none`) es solo para mostrar el proyecto sin gastar.
- Las decisiones y sus razones están en [`decisiones.md`](decisiones.md); dónde corre y con qué variables, en [`../DEPLOYMENT.md`](../DEPLOYMENT.md).
