# Registro de desarrollo asistido por IA

Este registro alimenta el capítulo de la memoria sobre **la IA en el proceso de desarrollo**. Cada entrada recoge qué se pidió a la IA, qué produjo, qué se revisó o corrigió y qué se aprendió.

**Herramienta principal:** Claude Code (modelo Claude Opus 5.5), en la aplicación de escritorio.
**Guía del repositorio para la IA:** [`CLAUDE.md`](../CLAUDE.md).

## Plantilla de entrada

```
### AAAA-MM-DD · Sprint N · Tarea
- **Objetivo:**
- **Qué hizo la IA:**
- **Revisión humana / correcciones:**
- **Errores o limitaciones de la IA detectados:**
- **Tiempo estimado** (con IA / sin IA estimado):
- **Aprendizaje:**
```

## Métricas acumuladas

| Sprint | Tareas con IA | Ficheros generados | % revisado y modificado | Errores de la IA detectados | Horas ahorradas (estimación) |
|---|---|---|---|---|---|
| 0 | 3 | 8 | _por completar_ | 1 | _por completar_ |

---

## Entradas

### 13/11/2026 · Sprint 0 · Planificación del proyecto
- **Objetivo:** convertir la idea del TFM en un planning profesional.
- **Qué hizo la IA:**
  - Hizo preguntas de aclaración en dos rondas (stack, LLM, fuentes, modo de candidatura, plazo, despliegue, login, idioma y enfoque).
  - Propuso la arquitectura, el cronograma, la estrategia de testing y seguridad, y los riesgos.
  - Amplió el alcance con las funcionalidades extra cuando se le pidió y recalculó el calendario (de 12 a 15 semanas).
- **Revisión humana / correcciones:** quien realiza el TFM eligió entre las opciones, pidió el envío directo de formularios con respeto a la legalidad e incorporó los extras.
- **Aprendizaje:** dar a la IA restricciones explícitas (presupuesto, plazo, legalidad) mejora mucho la calidad del plan.

### 13/11/2026 · Sprint 0 · Revisión legal de las fuentes
- **Objetivo:** comprobar qué fuentes y plataformas permiten el acceso y el envío automatizado.
- **Qué hizo la IA:** buscó en la web y leyó la documentación oficial (Greenhouse Job Board API, acuerdo de MyGreenhouse, condiciones de Adzuna) y fuentes secundarias (Remotive, Arbeitnow, Lever, Jooble).
- **Hallazgo clave:** el envío por API en Greenhouse y Lever exige la clave de la empresa, y MyGreenhouse prohíbe los bots. Esto llevó a los modos automático, asistido y email ([ADR-0002](adr/0002-aplicacion-automatica.md)).
- **Limitaciones de la IA:**
  - Varias conclusiones se basan en fuentes secundarias (blogs, agregadores) y algunas condiciones no se pudieron leer.
  - Hay que verificarlas a mano (tareas pendientes en [legal.md](legal.md)).
  - La IA no sustituye el asesoramiento jurídico.
- **Aprendizaje:** la IA acelera mucho la búsqueda de documentación, pero hay que contrastar sus fuentes y marcar el grado de certeza de cada una.

### 13/11/2026 · Sprint 0 · Documentación de análisis
- **Objetivo:** redactar el análisis, el backlog, el README, los ADR y el `CLAUDE.md`.
- **Qué hizo la IA:** generó los borradores completos de [analisis.md](analisis.md), [backlog.md](backlog.md), [legal.md](legal.md), el README y los ADR 0001 y 0002.
- **Error detectado y corregido:** en las historias de usuario la IA asumió un género para el rol de desarrollo ("desarrolladora"); se cambió por "equipo de desarrollo", neutral.
- **Revisión humana:** se aprobaron los tres modos de candidatura de la ADR-0002. Falta revisar a mano requisitos, prioridades y fechas.

### 13/11/2026 · Sprint 0 · Verificación de fuentes en documentación oficial
- **Objetivo:** antes de decidir si el proyecto sigue adelante, confirmar cuántas fuentes reales se pueden usar sin problemas legales ni técnicos.
- **Qué hizo la IA:** leyó la documentación oficial de 11 fuentes (Jooble, InfoJobs, Lever, Ashby, SmartRecruiters, Personio, Recruitee, Himalayas, Jobicy, RemoteOK y Workable) y reclasificó cada una en `legal.md`.
- **Resultados:**
  - 7 fuentes confirmadas en documentación oficial.
  - 6 utilizables con reservas o pendientes de confirmar.
  - SmartRecruiters descartada: necesita ser cliente.
  - Hallazgo positivo: InfoJobs tiene una API oficial con OAuth del candidato y una operación para inscribirse en ofertas, lo que podría permitir el envío automático legal (pendiente de sus condiciones de uso).
- **Limitaciones de la IA:** algunas páginas de condiciones no se pudieron leer (enlace roto en InfoJobs, página aparte en Jooble). Una primera búsqueda daba SmartRecruiters como pública y la documentación oficial lo desmintió: las fuentes secundarias no bastan.

### 13/11/2026 · Sprint 0 · Reorientación: sin envío automático, con importación de LinkedIn
- **Objetivo:** decidir el alcance tras comprobar que el envío automático no es legal en los portales reales.
- **Qué hizo la IA:**
  - Analizó las condiciones de uso de la API de InfoJobs que facilitó quien realiza el TFM: permiten inscribir al candidato con su permiso, pero prohíben las apps agregadoras.
  - Investigó las vías legales para usar LinkedIn: el scraping está prohibido y perseguido (Proxycurl cerró en 2025), y la importación del PDF del perfil es la alternativa legal.
  - Propuso conservar la preparación de la candidatura y quitar solo el envío.
  - Redactó la ADR-0003 y actualizó el análisis, el backlog, el README, `legal.md`, `CLAUDE.md` y la ADR-0001.
- **Decisión humana:** reorientar el proyecto sin envío automático y añadir la importación de LinkedIn. Se mantienen las 15 semanas.
- **Aprendizaje:** el análisis legal temprano hecho con IA evitó construir un componente (el agente de envío) que no se habría podido usar en portales reales. Ahorra unas 2 semanas de desarrollo.

### 13/11/2026 · Sprint 1 · Diseño, base del repositorio y autenticación
- **Objetivo:** completar las épicas E0 (infraestructura) y E1 (autenticación): HU-001 a HU-004 y HU-101 a HU-104.
- **Qué hizo la IA:**
  - Escribió `diseno.md` (arquitectura, ERD, API y secuencias en Mermaid), `seguridad.md` (OWASP Top 10 y STRIDE) y la ADR-0004 (sesión con cookies httpOnly en el mismo origen, rotación de refresh tokens y CSRF *double submit*).
  - Generó el backend: FastAPI, SQLAlchemy async, Alembic, argon2id, JWT, Google OAuth con PKCE, rate limiting y logs estructurados.
  - Generó el frontend: React, React Query y Tailwind, con login, registro, verificación, recuperación de contraseña y rutas protegidas.
  - Configuró la CI (PostgreSQL real, cobertura mínima, auditoría de dependencias), Docker Compose, Render, Vercel, pre-commit y Dependabot.
  - Comprobó el flujo completo en un navegador: registro → verificación → login → recarga → logout.
- **Errores de la IA detectados y corregidos durante la sesión:**
  1. En el login con Google, un usuario recién creado aún no tenía aplicado el valor por defecto `is_active` (`None` antes del *flush*) y el login se rechazaba. Los tests lo detectaron.
  2. La cobertura salía al 41 % porque `coverage` no seguía el código ejecutado en greenlets de SQLAlchemy; se corrigió con `concurrency = ["greenlet"]`.
  3. Incompatibilidad de tipos entre Vite 6 y Vitest 2; se actualizó a Vitest 3.
  4. `npm audit` detectó dos vulnerabilidades moderadas en React Router 6 (entre ellas un *open redirect*); se migró a React Router 7.
  5. Dos tests fallaban porque no enviaban la cabecera CSRF teniendo sesión abierta. El comportamiento del servidor era correcto; se corrigieron los tests.
- **Decisión de seguridad propuesta por la IA:** defensa contra el *pre-hijacking* de cuentas. Si alguien registra un email ajeno sin verificarlo y el dueño real entra después con Google, se borra la contraseña no verificada. Hay un test específico.
- **Resultado:** backend con 30 tests y 92 % de cobertura (ruff y mypy estricto sin errores); frontend con 13 tests (lint, tipado y build en verde; 0 vulnerabilidades en producción).
- **Pendiente humano:** crear las cuentas de Neon, Render, Vercel y Google Cloud para el despliegue (HU-003).

### 13/11/2026 · Sprint 2 · CV, importación de LinkedIn y extracción con IA
- **Objetivo:** épica E2 (HU-201 a HU-206): subir el CV o el PDF de LinkedIn, extraer el perfil con IA, editarlo, gestionar versiones y preferencias.
- **Qué hizo la IA:**
  - Consultó la guía oficial del SDK de Anthropic antes de escribir código, para usar salidas estructuradas (`messages.parse` con Pydantic) en lugar de recordar APIs que podrían estar obsoletas.
  - Diseñó la comprobación de anclaje (*grounding*), que retira del perfil todo lo que la IA proponga y no aparezca literalmente en el CV.
  - Escribió la ADR-0005, el backend (lectura segura de PDF/DOCX, servicio de CVs, cuotas de IA, consentimientos), el frontend (subida con arrastrar y soltar, instrucciones de LinkedIn, editor de perfil, versiones, preferencias) y los tests.
  - Verificó el flujo en el navegador: subida → editor → guardado → recarga → preferencias.
- **Errores detectados y corregidos:**
  1. La migración autogenerada por Alembic usaba `Text()` sin importarlo; se vio al probar la migración en ambos sentidos.
  2. La IA escribió un espacio de no separación literal dentro de una expresión regular; ruff lo detectó (RUF001) y se sustituyó por `\xa0`.
  3. mypy 1.16 fallaba internamente con el SDK de Anthropic 2.x; se actualizó a mypy 1.18 o superior.
  4. Los tests leían el `.env` local del desarrollador, y un test de seguridad dejó de fallar cuando debía. Se aislaron con `_env_file=None`. Era un fallo real del entorno de pruebas, no del código.
  5. En la prueba en navegador, el botón "Volver a analizar con IA" aparecía aunque la IA no estuviera configurada; se ocultó en ese caso.
  6. `pip-audit` detectó vulnerabilidades conocidas en Starlette 0.46, la base de FastAPI. Llegaba fijada por el límite `fastapi<0.116` que la propia IA puso en el Sprint 1. Se actualizó a FastAPI 0.162 y Starlette 1.10, además de pytest y setuptools (solo desarrollo). La auditoría queda sin vulnerabilidades y los 59 tests pasan sin cambios. **Lección:** fijar versiones con techo protege la estabilidad, pero hay que auditarlas en cada sprint, no solo en la CI.
- **Decisión sobre el modelo:** se usa `claude-haiku-5-5` para la extracción, según el planning aprobado (ADR-0001, presupuesto menor de 10 €/mes). Se puede cambiar con `AI_MODEL_EXTRACTION`.
- **Resultado:** backend con 59 tests y 94 % de cobertura; frontend con 18 tests; 0 vulnerabilidades.
- **Pendiente:** probar la extracción con una clave real de Anthropic y medir la precisión (OE1, ≥ 90 %) con el conjunto de evaluación del Sprint 3.

### 16/12/2026 · Antes del Sprint 3 · Fuentes reales, empresas y preparación del despliegue
- **Objetivo:** conseguir las claves, acotar las fuentes y dejar el código listo para Neon y Render.
- **Qué hizo la IA:**
  - Revisó las condiciones y límites reales de Adzuna y Jooble, y actualizó `legal.md`.
  - Consultó las APIs públicas de Greenhouse y Lever para comprobar qué empresas publican ahí (`empresas.md`).
  - Hizo que la app acepte la cadena de conexión tal como la da Neon, con tests, y añadió la clave de Anthropic a `render.yaml`.
- **Errores de la IA detectados:**
  1. Dio por gratuita la API de Adzuna. Al registrarse, quien realiza el TFM vio que solo incluye 25 llamadas de prueba. **Lección:** "API key gratuita" en la documentación no equivale a uso gratuito; hay que registrarse para saberlo.
  2. `render.yaml` habría fallado en el primer despliegue: pedía una URL que Neon no da en ese formato y no incluía la clave de Anthropic.
- **Hallazgo:** ninguna gran consultora apareció en Greenhouse ni en Lever, así que su cobertura depende de los agregadores.
- **Pendiente:** desplegar, y probar la conexión con la base de datos real de Neon.
- **Primer despliegue en Render (16/12/2026):** falló al arrancar con `No module named 'app'`. Alembic no encontraba el paquete porque en la imagen de producción no está instalado, mientras que en local y en la CI sí (instalación editable). Era un error de la IA desde el Sprint 1, oculto porque la imagen nunca se había ejecutado. Se corrigió en `alembic.ini` y se añadió a la CI un trabajo que construye y arranca la imagen real. **Lección:** tener tests en verde no demuestra que el artefacto que se despliega funcione; hay que ejecutarlo.
- **Despliegue completado (16/12/2026):** web en Vercel, API en Render y base de datos en Neon. Quien realiza el TFM probó en la web pública el registro, la verificación, el login y la extracción de un CV real con Claude, y confirmó que los datos extraídos eran correctos.
- **Fallo durante esa prueba:** la primera extracción falló porque la cuenta de Anthropic no tenía saldo. El log solo decía `BadRequestError`, y hubo que reproducir la llamada en local para ver el motivo. Además, la IA indicó un botón de reintento con un nombre y un lugar equivocados. Mejorar el log y la visibilidad del botón queda pendiente.

### 16/12/2026 · Sprint 3 · Fuentes de ofertas, normalización y duplicados
- **Objetivo:** HU-301 (adaptadores), HU-302 (normalizar y deduplicar) y HU-307 (empresas configurables).
- **Qué hizo la IA:**
  - Consultó una respuesta real de cada una de las 6 fuentes abiertas antes de programar, en lugar de fiarse de la documentación o de la memoria.
  - Escribió 8 adaptadores con la interfaz `JobSource`, el servicio de descarga (caché, cupo, filtro geográfico, cierre y duplicados), la migración y el comando `sync_jobs`.
  - Programó Adzuna y Jooble con datos inventados. No se ha hecho ninguna llamada real a ninguna de las dos.
- **Hallazgos al mirar las respuestas reales:**
  1. Jobicy avisa en su propia respuesta de que el endpoint antiguo está obsoleto. Se usa el nuevo, cuyo filtro por España ya incluye las ofertas abiertas a Europa y a todo el mundo.
  2. Las condiciones actuales de Jobicy permiten expresamente guardar las ofertas y puntuarlas con IA.
- **Errores de la IA detectados y corregidos:**
  1. La migración autogenerada repitió el fallo del Sprint 2 (`Text()` sin importar). Se vio al revisarla, antes de darla por buena.
  2. Las ofertas retiradas se detectaban comparando horas, y dos descargas muy seguidas podían tener la misma. Los tests pasaban unas veces y otras no. Ahora se comparan identificadores. **Lección:** un test intermitente puede señalar un fallo real; hay que buscar la causa en vez de repetirlo hasta que pase.
- **Resultado:** 117 tests y 94 % de cobertura. En una prueba real, 843 ofertas abiertas a España en 19 segundos, 24 de ellas repetidas entre fuentes. La segunda ejecución salió entera de la caché.
- **Pendiente:** embeddings, puntuación con Claude, panel de ofertas y evaluación del matching (HU-303 a HU-306).

### 16/12/2026 · Sprint 3 · Encaje de ofertas con el CV
- **Objetivo:** HU-303 (preselección con embeddings) y HU-304 (puntuación explicada).
- **Qué hizo la IA:** diseñó y programó las dos fases, la API, la migración y los tests con proveedores simulados. Después se probó con Claude, un CV inventado y ofertas reales.
- **Hallazgos:**
  1. Voyage puede entrenar por defecto con los textos que recibe. Se redujo lo que se le envía a puestos, habilidades y años de experiencia.
  2. El consentimiento existente solo nombraba a Anthropic, así que no cubría a Voyage. Ahora va ligado a la versión de la política y se pide de nuevo.
- **Errores de la IA detectados y corregidos:**
  1. La consulta de similitud fallaba en PostgreSQL, pero todos los tests locales pasaban porque usan SQLite, que sigue otro camino. Se vio al generar a mano el SQL de PostgreSQL, y se añadió un test. **Lección:** cuando el código se bifurca según la base de datos, la cobertura local no prueba la rama de producción.
  2. La cuota de análisis de CV contaba todas las llamadas a la IA, de modo que puntuar ofertas la habría agotado. Ahora cada función tiene la suya.
- **Primera ejecución real (Claude puntuó 20 ofertas, dos veces):**
  1. Los textos suponían el género de la persona («dispuesta», «cómoda») aunque el prompt lo prohibía. En la versión 2 se añadieron ejemplos y no volvió a ocurrir en esa muestra.
  2. El modelo no sabía la fecha actual y daba por no demostrados los años de experiencia. Ahora la recibe, con la regla para sumar periodos.
  3. El orden por palabras no reconocía "engineer" como "developer" y ocultaba ofertas buenas: la mejor nota pasó de 70 a 82.
  4. Detectó una oferta "solo Ucrania" marcada como mundial y le puso 10 puntos.
  5. Voyage rechazó los vectores por su límite sin método de pago. El sistema alternativo funcionó.
  - **Lección:** los tests con IA simulada prueban el código, no el prompt. Una sola ejecución real mostró fallos que 162 tests en verde no podían ver.
- **Resultado:** 162 tests y 95 % de cobertura. Coste por búsqueda: 0,02 $ como máximo.
- **Pendiente:** probar Voyage con ofertas, panel de ofertas (HU-305) y evaluación (HU-306).

### 16/12/2026 · Sprint 3 · Panel de ofertas
- **Objetivo:** HU-305 (RF-25 y RF-26).
- **Qué hizo la IA:** programó la página, sus tests y una demo local con ofertas inventadas e IA simulada, con la que comprobó en el navegador el recorrido completo, en escritorio y en móvil.
- **Detectado con datos parecidos a los reales:** algunas fuentes listan más de 40 países como ubicación y llenaban la tarjeta; ahora se resume como "Varios países".
- **Resultado:** 28 tests de frontend.
- **Pendiente:** evaluación del encaje (HU-306).

### 16/12/2026 · Sprint 3 · Mejoras visuales: contenido centrado y modo oscuro
- **Objetivo:** cambios pedidos tras usar la aplicación.
- **Qué hizo la IA:** centró el contenido desde la plantilla común y añadió el modo oscuro. Los colores son variables CSS con un valor por tema (`src/index.css`), así que los componentes no necesitan clases `dark:`. La elección se guarda en el navegador; sin elección, se sigue la del sistema.
- **Decisión:** el tema se aplica desde `public/theme.js`, antes de pintar la página y sin relajar la CSP, que no permite scripts en línea.
- **Detectado al medir el contraste en el navegador:**
  1. La primera medición dio todo correcto, pero la captura mostró que la página no tenía estilos. El servidor de desarrollo servía una hoja vacía. **Lección:** una medición automática también necesita una comprobación visual.
  2. El modo claro ya tenía dos textos por debajo de 4,5:1; se corrigieron.
- **Resultado:** 30 tests de frontend.

### 17/12/2026 · Sprint 3 · Roles y administración de cuentas
- **Objetivo:** roles `user` y `admin`, y una sección para ver, invitar, desactivar y eliminar cuentas ([ADR-0007](adr/0007-roles-y-administracion.md)).
- **Decisiones de la persona responsable:** el primer admin se concede con `ADMIN_EMAILS`, las altas se hacen por invitación y se añade «Desactivar» además de eliminar.
- **Qué hizo la IA:** propuso el planteamiento antes de programar, implementó la API, la migración, la pantalla y los tests, y lo probó en el navegador con cuentas inventadas: invitación, aceptación del enlace, desactivación, borrado, modo oscuro y móvil.
- **Detectado durante el trabajo:**
  1. Las relaciones borran en cascada en PostgreSQL pero no en SQLite, que usan los tests. El borrado se hizo explícito tabla por tabla para que el test compruebe lo mismo que pasará en producción.
  2. El token de invitación no debía servir como token de recuperación de contraseña. Hay un test que lo comprueba.
  3. En el navegador, el aviso de «email ya existente» se quedaba a la vista tras otras acciones; ahora se borra al volver a escribir.
- **Errores de la IA corregidos:** varios tests fallaron al principio porque cambiaban de usuario sin limpiar las cookies, y la protección CSRF rechazaba el nuevo inicio de sesión. El fallo estaba en los tests, no en la app.
  4. Al pedir confirmación de cómo se elimina a un admin, la IA vio que el rol guardado solo cambiaba cuando esa persona volvía a entrar: tras quitarla de `ADMIN_EMAILS`, seguía «protegida» y no se podía eliminar. Ahora los roles se ponen de acuerdo con la variable cada vez que se usa la sección, con un test de ese caso. **Lección:** explicar el uso real paso a paso destapó un fallo que los tests no cubrían, porque probaban cada pieza por separado.
- **Resultado:** 190 tests de backend con un 96 % de cobertura y 35 de frontend.

### 17/12/2026 · Sprint 3 · Cambio de nombre: OneJobHub
- **Decisión de la persona responsable:** la app pasa de «JobPilot AI» a **OneJobHub**, para reflejar la idea de reunir en un solo lugar los CVs, las ofertas y el seguimiento de las candidaturas.
- **Qué hizo la IA:** valoró con franqueza las propuestas (MatchIA, Check CV, CV Pal y otras), comprobó dominios y productos con nombres parecidos, y cambió el nombre visible en pantallas, emails y documentación.
- **Lo que se mantiene a propósito:** la dirección del servidor en Render, los nombres internos de la base de datos y de los paquetes, y los prompts ya versionados. El nuevo nombre entrará en la próxima versión de cada prompt.

### 17/12/2026 · Sprint 3 · Dominio propio y envío real de emails
- **Contexto:** con la dirección de pruebas de Resend solo se podía enviar al email de la titular de la cuenta, así que nadie más recibía la confirmación ni las invitaciones.
- **Decisiones de la persona responsable:** comprar `onejobhub.com` en Vercel, configurar los registros DNS a mano en lugar de dar a Resend acceso a la cuenta de Vercel (mínimo privilegio) y usar `no-reply@onejobhub.com` como remitente.
- **Qué hizo la IA:** comprobó los límites de Resend, guió la configuración paso a paso, verificó desde fuera los registros DKIM, SPF y DMARC, y corrigió un fallo previo: un error de Resend hacía fallar el registro, la recuperación de contraseña o la invitación. Ahora el envío nunca lanza una excepción, y el panel de administración avisa cuando una invitación no ha podido enviarse.
- **Lección:** un servicio externo no debe poder tumbar un flujo crítico. Además, las claves y los enlaces de un solo uso nunca pasaron por el chat: la prueba final la hizo la propia persona responsable con su email.

### 17/12/2026 · Sprint 3 · Logs visibles en Administración
- **Petición de la persona responsable:** ver desde la web los errores que antes solo aparecían en la consola de Render, con Administración dividida en «Usuarios» y «Logs».
- **Qué hizo la IA:** propuso guardar en la base de datos solo los avisos, los errores y las acciones de admin, durante 30 días, con un procesador de `structlog` y sin tocar cada llamada a `log`. Filtra los campos sensibles y de las excepciones guarda solo el tipo. Añadió el endpoint, la pestaña con filtros y paginación, la migración y las pruebas.
- **Lección:** descartar los campos sensibles en un único punto es más seguro que confiar en que cada `log` del código lo haga bien.

### 17/12/2026 · Sprint 3 · Mis CVs sin botón de LinkedIn y nuevas preferencias
- **Petición de la persona responsable:** quitar el botón «Importar de LinkedIn», que hacía pensar que la app se conecta a LinkedIn, y añadir a Preferencias los idiomas que habla y la jornada (completa o media).
- **Qué hizo la IA:** sustituyó el botón por una guía lateral para descargar el perfil en PDF y subirlo, con un aviso claro de que la app no está conectada a LinkedIn. Preguntó qué significaba «idioma» antes de construirlo. Los idiomas se envían a Claude junto al perfil para puntuar; la jornada filtra antes de llamar a la IA y solo oculta las ofertas que indican claramente la otra jornada.
- **Lección:** un botón que promete más de lo que hace confunde más que su ausencia; y ante un término ambiguo («idioma»), preguntar antes evita construir lo que no se pidió.

### 17/12/2026 · Sprint 3 · Evaluación del matching (HU-306)
- **Petición de la persona responsable:** empezar la evaluación del encaje CV–oferta para cerrar el Sprint 3.
- **Qué hizo la IA:** propuso un conjunto de 45 pares inventados (5 candidatos × 9 ofertas) con casos difíciles: ubicación excluida, idioma imprescindible, inyección de instrucciones y años que solo salen de las fechas. Escribió el script, que reutiliza los mismos textos y el mismo puntuador que la app, y lo compara con la línea base por palabras clave. Mide Spearman (criterio de OE3), bandas, errores graves, orden, ubicación, inyección, citas descartadas, estabilidad, latencia y coste. Las pruebas usan un puntuador simulado, sin coste.
- **Decisión humana:** la lista de 45 etiquetas era difícil de revisar, así que la IA creó una cuadrícula visual con los 17 pares dudosos marcados y el candidato y la oferta lado a lado. La persona responsable aprobó las etiquetas y la ejecución con Claude.
- **Resultado:** Spearman 0,74 (OE3 ≥ 0,7) frente a 0,57 sin IA, ningún error grave, ninguna cita inventada y 0,07 USD por 135 llamadas. Punto débil: la banda «Regular», que la IA tiende a puntuar como «Malo»; queda anotado para un futuro `job_match_v3`.
- **Lección:** una línea base gratuita hace visible qué aporta la IA; aquí, la palabra clave ordena bien pero no entiende ubicación, idiomas ni antigüedad.

### 17/12/2026 · Sprint 3 · Se prescinde de Voyage (ADR-0008)
- **Petición de la persona responsable:** Voyage seguía exigiendo un método de pago para no usar los datos en entrenamiento; preguntó para qué servía y si se podía quitar.
- **Qué hizo la IA:** explicó que solo hacía la preselección y que la evaluación de HU-306 mostraba que las palabras clave ya ordenaban bien el 95 % de las ofertas. Con su aprobación, quitó el cliente, la configuración, la tabla `job_embeddings` (con migración), las pruebas y las menciones en el consentimiento, la documentación legal y el diseño, y escribió el ADR-0008.
- **Lección:** medir antes de decidir: la evaluación convirtió una duda de privacidad en una decisión con datos.
