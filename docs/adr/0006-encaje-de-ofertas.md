# ADR-0006: Encaje de ofertas con Voyage y Claude

- **Estado:** Aceptado. Los puntos 2 y 3 y la parte de Voyage quedan **sustituidos por el [ADR-0008](0008-preseleccion-sin-voyage.md)** (17/12/2026): ya no se usa Voyage y la preselección es siempre por palabras clave.
- **Fecha:** 16/12/2026 (Sprint 3)
- **Cambia:** la cola de tareas prevista en el [ADR-0001](0001-stack-tecnologico.md)

## Contexto

Hay cientos de ofertas abiertas a España y no tiene sentido enviarlas todas a un LLM. Hace falta una preselección barata y, después, una puntuación de 0 a 100 que el usuario pueda entender y comprobar (RF-22 a RF-24, RNF-11).

## Decisión

1. **Dos fases.** Primero, filtros fijos (preferencias, ofertas cerradas, repetidas o descartadas) y similitud semántica. Después, Claude puntúa las 20 mejores que aún no tengan puntuación vigente.
2. **Voyage `voyage-4-lite`, 512 dimensiones**, en una columna de pgvector. Con unos cientos de ofertas, la búsqueda exacta basta y no se crea un índice aproximado.
3. **Voyage es opcional.** Sin clave, o si falla, se ordena por coincidencia de puesto y habilidades. Si se agota el límite a medias, se conservan los vectores calculados; se empieza por las ofertas más prometedoras.
4. **Una llamada a Claude por oferta**, con `claude-haiku-5-5` y esfuerzo bajo. Las instrucciones y el perfil van en caché. La primera llamada va sola: llena la caché y, si el servicio falla, la búsqueda se detiene tras un único intento.
5. **Explicación comprobable.** Cada punto fuerte debe citar el CV y cada carencia debe citar la oferta. El código busca la cita literal y retira el punto si no está. Si la oferta excluye la ubicación del candidato, la nota no pasa de 15, diga lo que diga el modelo.
6. **No se paga dos veces.** Solo se vuelve a puntuar si cambian el perfil, la oferta o la versión del prompt. Hay un tope de 60 puntuaciones al día por usuario, aparte del de análisis de CV.
7. **Con varias versiones del CV**, cada oferta se puntúa con la más parecida (RF-24).
8. **Ejecución en segundo plano sin cola.** Se usa `BackgroundTasks` de FastAPI y la tabla `match_runs` para ver el progreso, en lugar de la cola `jobs_queue` del ADR-0001. Hay una sola instancia y la búsqueda dura poco, así que una cola añadía complejidad sin beneficio.

## Datos que recibe cada proveedor

| Proveedor | Recibe | No recibe |
|---|---|---|
| Voyage | Puestos (buscados y desempeñados), habilidades y años de experiencia. De las ofertas: título, etiquetas e inicio de la descripción | Nombre, contacto, empresas, centros de estudios, ubicación y textos libres del CV |
| Anthropic | Perfil profesional, preferencias de puesto, ubicación, modalidad y salario, y la oferta | Nombre, email, teléfono y enlaces |

**Voyage puede usar por defecto los textos que recibe para entrenar sus modelos.** Se puede desactivar en su panel, pero exige registrar un método de pago. Por eso se le envía lo mínimo y el consentimiento lo nombra.

## Consecuencias

- ✅ Coste bajo y acotado (ver la estimación).
- ✅ El usuario puede comprobar cada afirmación de la explicación.
- ⚠️ Si el servidor se reinicia durante una búsqueda, esta se pierde. Se marca como interrumpida a los 15 minutos y el usuario puede lanzar otra; lo ya puntuado se conserva.
- ⚠️ La comprobación de la cita demuestra que el texto existe, no que la conclusión sea correcta. Eso lo medirá la evaluación (HU-306).
- ⚠️ Una empresa puede aparecer dentro de la descripción de un puesto y llegar a Anthropic; a Voyage no, porque no recibe descripciones del CV.
- ⚠️ El bloqueo que evita dos descargas simultáneas vive en memoria. Con varias instancias habría que llevarlo a la base de datos.

- ⚠️ Sin método de pago, Voyage limita a 3 peticiones y 10.000 tokens por minuto, insuficiente para unas 800 ofertas (comprobado el 16/12/2026). Hasta que se registre uno, se usa el orden por palabras.

## Coste y tiempos medidos (16/12/2026)

Dos ejecuciones reales con un CV inventado y 837 ofertas descargadas. En ambas se ordenó por palabras.

| | Prompt v1 | Prompt v2 |
|---|---|---|
| Ofertas puntuadas / fallidas | 20 / 0 | 20 / 0 |
| Tokens de entrada (caché incluida) | 64.851 | 69.496 |
| Tokens de salida | 17.767 | 23.459 |
| Coste máximo, sin contar el ahorro de la caché | 0,017 $ | 0,020 $ |
| Duración | 49 s, con la descarga | 35 s, sin descarga |
| Puntos retirados por cita inexistente | 1 | 0 |
| Textos que suponían el género | 3 | 0 |

Los vectores de unas 820 ofertas costarían ~0,01 $ (estimado), dentro de los 200 M de tokens gratuitos.
