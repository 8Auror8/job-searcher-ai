# Revisión legal y protección de datos

> Sprint 0 · Versión 1.0 · 13/11/2026
> Este documento **no es asesoramiento jurídico**. Recoge la revisión de condiciones de uso realizada para el TFM y las decisiones de diseño derivadas. Las condiciones de terceros pueden cambiar: se revisarán de nuevo antes de la entrega (Sprint 6).

## 1. Principios que guían el proyecto

1. **Solo fuentes que permiten el acceso automatizado** (API oficial o condiciones que lo autoricen). Nada de scraping de LinkedIn, Indeed u otras webs que lo prohíban.
2. **Humano en el bucle:** ninguna candidatura se envía sin la aprobación explícita del usuario, oferta a oferta.
3. **Nunca se eluden controles:** ni CAPTCHAs, ni logins, ni límites de uso. Si aparecen, el flujo se detiene y pasa a manual.
4. **Atribución y enlace al origen** en todas las ofertas mostradas.
5. **Privacidad desde el diseño** (art. 25 RGPD): mínimos datos, cifrado, borrado real.

## 2. Revisión de fuentes de ofertas

*Revisión ampliada el 13/11/2026 con la documentación oficial de cada fuente. Leyenda: ✅ confirmado en fuente oficial · 🟡 utilizable con reservas o pendiente de confirmar · ❌ no utilizable.*

### 2.1 Agregadores y portales de empleo

| Fuente | Acceso | Lo que dice la documentación oficial | Decisión |
|---|---|---|---|
| **Adzuna API** | API key con **25 llamadas de prueba en total**; el acceso completo es de pago (ver 2.4) | Hay dos versiones de las condiciones. La del portal de desarrolladores permite cualquier uso tras un periodo de prueba de 14 días. La del PDF de enero de 2026 solo permite publicar ofertas, publicar estimaciones salariales y la investigación personal o de grado; el uso comercial requiere acuerdo previo. Exige un badge de atribución con enlace y prohíbe contactar con los proveedores de contenido de Adzuna. | ✅ **Usar** (proyecto académico, sin ánimo de lucro) con el badge "Jobs by Adzuna". Pendiente: confirmar el uso académico por email. |
| **Jooble API** | API key mediante formulario, **una por país** | Plan gratuito: 100 peticiones al día por key y país. Una key pedida en `jooble.org` solo da ofertas de **EE. UU.**; la nuestra se pidió en `es.jooble.org` (España). La página española de la API invita expresamente a "publicar los resultados con ofertas de empleo en tu web con diseño propio", pero las condiciones generales (versión del 07/12/2026) prohíben volver a publicar su contenido sin permiso escrito y acceder con procesos automáticos, y no aclaran si eso afecta a la API. No dicen nada sobre caché, IA ni uso junto a otras fuentes. | 🟡 **Pendiente de confirmación escrita** de Jooble. Mientras tanto, el adaptador se programa con datos inventados y queda desactivado. |
| **Arbeitnow API** | Pública, sin key | Gratuita y abierta. Se pide enlazar al origen y no abusar. Para uso comercial hay que acordar una cuota. | ✅ **Usar** con enlace a la oferta original. |
| **Jobicy API** | Pública, sin key | Permite expresamente agregadores, uso comercial, guardar los datos sin plazo y analizarlos con IA, incluidas las puntuaciones de encaje (releído el 16/12/2026). Obliga a atribuir la fuente, a enlazar a la página original de Jobicy y a no mostrar como activas las ofertas cerradas. | ✅ **Usar.** |
| **Himalayas API** | Pública; key gratuita opcional | Permite expresamente alimentar buscadores y agentes de IA. Obliga a enlazar al origen, a no modificar el enlace de candidatura, a retirar las ofertas caducadas y a no pasar las ofertas a otros portales, agregadores ni Google Jobs. Con key: 60 peticiones por minuto. | ✅ **Usar** solo dentro de la app, sin exponer las ofertas a otros sitios. |
| **RemoteOK API** | Pública, sin key | Obliga a citar a RemoteOK como fuente y a enlazar a cada oferta sin `nofollow`. No se puede usar su logo sin permiso. | ✅ **Usar** con atribución y enlace. |
| **InfoJobs API** | Registro de app de desarrollador + OAuth2 del candidato | Las condiciones de uso de la API (versión de noviembre de 2012, facilitadas por el usuario) dicen: **✅ inscribir al usuario en ofertas está permitido** si se le pide permiso siempre antes de hacerlo. **❌ Pero prohíben** las "aplicaciones que sean agregadores de ofertas", las que "promocionen servicios de la competencia", las que compitan con el modelo de negocio de InfoJobs y las que tengan como función principal sacar a los candidatos de InfoJobs. Además, almacenar datos de InfoJobs exige el programa de Partners (gestiondatos@infojobs.net). | ❌ **No se puede integrar como una fuente más en un agregador** sin autorización escrita de InfoJobs. Pendiente de la decisión sobre el alcance (ver sección 3.1). |
| **Remotive API** | Pública, sin key | Según fuentes secundarias: unas 4 consultas al día como máximo, ofertas con 24 h de retraso y prohibición de pasar sus ofertas a terceros. | ❌ **Excluir.** |
| LinkedIn / Indeed / Glassdoor | — | Prohíben expresamente el scraping y los bots. | ❌ **Fuera del alcance.** |

### 2.2 Plataformas de selección de empresas (ATS)

Estas APIs se consultan **empresa por empresa** (no permiten buscar en todas las empresas de la plataforma a la vez), así que hace falta mantener una lista de empresas objetivo.

| Fuente | Acceso | Lo que dice la documentación oficial | Decisión |
|---|---|---|---|
| **Greenhouse Job Board API** | GET público | Los GET son públicos y `?questions=true` devuelve los campos del formulario. El POST para enviar candidaturas exige la API key de la empresa. | ✅ **Leer ofertas y preguntas.** ❌ Envío por API. |
| **Lever Postings API** | GET público | La documentación dice expresamente que las ofertas publicadas son visibles públicamente y que "pueden ser extraídas por terceros". El *apply* exige una key emitida por la empresa. | ✅ **Leer ofertas.** ❌ Envío por API. |
| **Ashby Job Posting API** | GET público (sin key en los ejemplos) | Pensada para que la empresa alimente su propia página de empleo. No menciona condiciones ni límites. La candidatura se hace en su `applyUrl`. | 🟡 **Leer ofertas** con poca frecuencia y enlace al origen. |
| **Personio (feed XML)** | Feed público por empresa | Pensado para integrar las ofertas en la web de la empresa. Sin condiciones publicadas. Muchos clientes europeos. | 🟡 **Leer ofertas** con poca frecuencia y enlace al origen. |
| **Recruitee Careers Site API** | No consta | La documentación es incompleta: no aclara autenticación ni condiciones. | 🟡 Verificar antes de integrar. |
| **Workable (endpoint del widget)** | Público, pero sin documentación oficial encontrada | Solo hay fuentes de terceros; puede cambiar sin aviso. | 🟡 Opcional, de última prioridad. |
| **SmartRecruiters Posting API** | API key u OAuth del **cliente** | Pensada para que los clientes construyan su propia página de empleo. | ❌ No accesible sin ser cliente. |

### 2.3 Resumen

- **7 fuentes confirmadas** en documentación oficial: Adzuna, Arbeitnow, Jobicy, Himalayas, RemoteOK, Greenhouse y Lever.
- **6 utilizables con reservas o pendientes de confirmar:** Jooble, InfoJobs, Ashby, Personio, Recruitee y Workable.
- **Descartadas:** SmartRecruiters, Remotive, LinkedIn, Indeed y Glassdoor.

### 2.4 Límite de uso de Adzuna (16/12/2026)

Al registrar la cuenta, Adzuna la deja en "Pending Activation", con **25 llamadas de prueba**. Para más hay que contratar un plan: API Access (5.000 llamadas al mes, 500 al día) o Pro (20.000 al mes). Reglas para el desarrollo:

- **Desactivada por defecto.** Solo se llama a Adzuna si se activa expresamente en la configuración.
- **Contador persistente con tope de 20 llamadas**, para reservar 5 para la demo de la defensa. Al llegar al tope, la fuente se omite sin error.
- **Los resultados se guardan en caché** y la misma búsqueda no se repite.
- **Ni los tests, ni la CI, ni las alertas diarias llaman a Adzuna.** Los tests usan respuestas inventadas con el mismo formato, porque el repositorio es público y no debe contener ofertas reales.
- **La app tiene que funcionar sin Adzuna**, con el resto de fuentes.

### 2.5 Cómo se aplican estas reglas en el código (16/12/2026)

| Regla | Dónde se aplica |
|---|---|
| Adzuna y Jooble, apagadas aunque haya clave | `ADZUNA_ENABLED` y `JOOBLE_ENABLED`, en `false` por defecto |
| Tope de 20 llamadas a Adzuna | Tabla `source_quotas`: la llamada se cuenta **antes** de hacerla, y no hay reintentos. El contador es propio de cada base de datos, así que **local y producción no comparten tope**: solo se debe activar en uno de los dos |
| No repetir consultas | Tabla `source_syncs`: 6 h en agregadores, 12 h en webs de empresa, 24 h en Jooble y 30 días en Adzuna |
| Sin Adzuna ni Jooble en las alertas | `scheduled=False` en ambas fuentes |
| Retirar ofertas cerradas o caducadas | `closed_at`: por fecha de caducidad, por desaparecer de la web de la empresa o tras 30 días sin verla |
| Atribución | `SourceInfo.attribution`, que mostrará el panel (HU-305) |
| Claves fuera de los logs | Los errores de red se registran sin la URL |

### 2.6 Ofertas que aporta el propio usuario (17/12/2026)

| Vía | Análisis | Decisión |
|---|---|---|
| **Pegar enlace y texto** (HU-408) | El usuario copia la oferta que ve en su navegador. La app no accede a la web de origen, salvo a las APIs públicas de Greenhouse y Lever, ya aprobadas. | ✅ **Aprobada.** |
| **Bot de Telegram** (HU-504 a HU-506) | Misma regla que la vía anterior; solo cambia el canal. La API de bots es gratuita. Telegram pasa a tratar mensajes de los usuarios. | 🟡 **Aprobada con condición:** añadir Telegram como proveedor en la sección 4 y en la política de privacidad antes de programarlo. |
| **Reenviar los emails de alertas de LinkedIn** | La app no entraría en LinkedIn, pero las condiciones de LinkedIn limitan copiar y reutilizar su contenido, y no se han revisado para este caso. Además, esos emails no traen la descripción de la oferta, así que la puntuación sería pobre. | ❌ **Fuera del alcance.** Trabajo futuro, tras revisar las condiciones de LinkedIn. |

## 3. Aplicación automática: hallazgo clave

> **Decisión final ([ADR-0003](adr/0003-sin-envio-automatico.md), 13/11/2026):** OneJobHub **no envía candidaturas en nombre del usuario**. La IA prepara la candidatura y el usuario la envía en la web original. Para LinkedIn solo se usa el PDF que el usuario descarga y sube, porque LinkedIn prohíbe el scraping y lo persigue judicialmente (por ejemplo, la demanda contra Proxycurl, que cerró en julio de 2025). Esta sección se conserva como registro del análisis que llevó a esa decisión.

La idea original era que un agente con IA rellenara y **enviara** directamente el formulario de la oferta. La revisión muestra que:

- Los portales de empresa (Greenhouse, Lever) **solo admiten el envío programático con una API key que pertenece a la empresa**. No están pensados para que un tercero envíe candidaturas en nombre de candidatos.
- El acuerdo de usuario de **MyGreenhouse** (cuenta de candidato) prohíbe acceder o usar el servicio por medios automatizados (*spiders, robots, crawlers*). No aclara si la prohibición alcanza a los portales públicos de empleo, así que, por prudencia, se trata como **no permitido**.
- Además, varias empresas reportan problemas con candidaturas enviadas por bots, que es justo el riesgo reputacional que queremos evitar.

**Decisión (ver [ADR-0002](adr/0002-aplicacion-automatica.md)):** el agente se construye completo, pero el modo de envío depende de cada plataforma:

| Modo | Cuándo | Qué hace la IA |
|---|---|---|
| **Automático** | Plataformas con permiso explícito: el **portal ATS de demostración del propio proyecto** y, en el futuro, empresas que se den de alta voluntariamente. | El agente (Playwright + Claude) rellena el formulario, muestra un resumen, el usuario confirma y se envía. Se guarda captura y log. |
| **Asistido** | Greenhouse, Lever y cualquier plataforma sin permiso confirmado. | Lee los campos del formulario por la API pública (Greenhouse `?questions=true`), Claude prepara todas las respuestas y la carta, y el usuario abre el formulario oficial con todo listo para copiar y enviar él mismo. |
| **Email** | La oferta incluye un contacto de candidatura. | Envía el CV y la carta generada desde el Gmail del usuario (OAuth, permiso `gmail.send`), tras aprobación. |

Cada plataforma tiene un indicador `auto_submit_allowed` en la configuración, que **solo se activa tras una revisión legal documentada**.

### 3.1 InfoJobs: única vía encontrada de envío automático legal

Las condiciones de uso de la API de InfoJobs exigen "pedir permiso siempre al usuario antes de inscribirle a una oferta". Es decir, **permiten que una app inscriba al candidato** en nombre propio vía OAuth, con su permiso para cada oferta. Esto encaja exactamente con el flujo de aprobación de OneJobHub.

El conflicto es que las mismas condiciones prohíben las apps que agregan ofertas o promocionan a la competencia, y OneJobHub es, por diseño, un agregador multifuente. Se plantean tres opciones:
1. **Excluir InfoJobs** y mantener el agregador multifuente.
2. **Pedir autorización expresa** a InfoJobs (programa de Partners) para integrarlo como fuente con inscripción.
3. **Reorientar el proyecto a InfoJobs como fuente única**, con matching por IA e inscripción automática legal.

Crear una app "para InfoJobs" separada pero conectada al agregador **se descarta**, porque eludiría el espíritu de las condiciones.

## 4. Protección de datos (RGPD / LOPDGDD)

| Aspecto | Medida |
|---|---|
| Base jurídica | Consentimiento explícito (art. 6.1.a) al subir el CV o el PDF de LinkedIn y al activar alertas por email. Es granular y revocable. Queda ligado a la versión de la política: al añadir un proveedor se pide de nuevo. |
| Datos tratados | Identificación y contacto, CV (formación, experiencia, skills), preferencias, historial de candidaturas. **No** se piden datos de categorías especiales; las preguntas demográficas opcionales de los formularios nunca las rellena la IA. |
| Minimización | Solo se extrae del CV lo necesario para el matching. Los logs no guardan el contenido del CV. La preselección de ofertas se hace en nuestro servidor, sin enviar datos a terceros; Anthropic recibe el perfil sin nombre ni contacto al puntuar ofertas ([ADR-0006](adr/0006-encaje-de-ofertas.md) y [ADR-0008](adr/0008-preseleccion-sin-voyage.md)). |
| Encargados del tratamiento | Anthropic (Claude API), Neon (BD), Render y Vercel (hosting) y Resend (email). Google solo interviene en el login y no recibe datos del CV. Todos se documentan en la política de privacidad, incluidas las transferencias internacionales. |
| Acceso de administración | Las cuentas con rol de admin ven email, estado, fechas y número de CVs de cada cuenta, nunca el contenido de los CVs, las preferencias ni las ofertas. Pueden invitar, desactivar y eliminar cuentas; cada acción queda registrada sin datos personales ([ADR-0007](adr/0007-roles-y-administracion.md)). Debe mencionarse en la política de privacidad. |
| Registros técnicos (logs) | Avisos, errores y acciones de admin, con identificadores internos y códigos, sin emails ni contenido. Se conservan 30 días para mantener la seguridad y el funcionamiento del servicio (interés legítimo) y solo los ven los admins. |
| Derechos | Acceso y portabilidad (exportar en JSON), rectificación (perfil editable) y supresión (borrar cuenta, CVs, ofertas puntuadas y tokens). |
| Conservación | Los CVs se conservan mientras la cuenta esté activa; las cuentas inactivas se avisan a los 12 meses y se borran a los 13. |
| Decisiones automatizadas (art. 22) | La IA **recomienda**; la decisión de aplicar es siempre del usuario. La puntuación de encaje va acompañada de una explicación. |
| Comunicaciones (LSSI) | Los emails de alertas requieren alta voluntaria e incluyen baja con un clic (enlace firmado). |
| Seguridad (art. 32) | Ver `docs/seguridad.md` (Sprint 1): cifrado en tránsito y en reposo, y control de acceso por usuario. |

## 5. Uso responsable de la IA

- La IA **nunca inventa** experiencia, títulos ni datos: el prompt lo prohíbe y la evaluación lo comprueba.
- Las cartas y respuestas generadas se muestran **siempre** antes de enviarse y son editables.
- El texto de ofertas y CVs se trata como **dato, no como instrucciones**, para evitar *prompt injection*.
- Se informa al usuario de que el contenido está generado por IA (transparencia, Reglamento Europeo de IA).

## 6. Tareas legales pendientes

- [x] **InfoJobs:** queda fuera del alcance (ADR-0003). Trabajo futuro: pedir autorización a gestiondatos@infojobs.net.
- [ ] Escribir a Adzuna para pedir acceso académico gratuito y confirmar que el uso está permitido (hoy: 25 llamadas de prueba).
- [x] Solicitar la API key de Jooble y revisar sus condiciones (16/12/2026).
- [ ] Pedir a Jooble que confirme por escrito lo que su página no aclara: guardar resultados en caché, puntuarlos con IA y mostrarlos junto a otras fuentes.
- [x] Al programar el adaptador de Jooble (16/12/2026): usar `https://es.jooble.org/api/{key}` (su ejemplo usa HTTP sin cifrar) y ocultar la URL en los logs, porque la key va en la ruta.
- [ ] Confirmar la autenticación y las condiciones de Recruitee, y si Ashby y Personio admiten la lectura por terceros.
- [x] Voyage usaba por defecto los datos para entrenar y desactivarlo exigía un método de pago: se decidió prescindir de él (17/12/2026, [ADR-0008](adr/0008-preseleccion-sin-voyage.md)).
- [ ] Antes de HU-504: revisar las condiciones de la API de bots de Telegram y añadir Telegram a los encargados del tratamiento.
- [ ] Redactar la política de privacidad y los textos de consentimiento (Sprint 5).
- [ ] Revisión final de todas las condiciones (Sprint 6).

## Fuentes consultadas

- [Adzuna – Terms of service](https://developer.adzuna.com/docs/terms_of_service)
- [Greenhouse – Job Board API](https://docs.greenhouse.io/job-board.html)
- [MyGreenhouse User Agreement](https://my.greenhouse.io/users/agreement)
- [Lever API guide (100hires)](https://100hires.com/lever-api.html)
- [Arbeitnow – Job Board API](https://www.arbeitnow.com/blog/job-board-api)
- [Remotive – Public API](https://remotive.com/remote-jobs/api)
- [Free job APIs in 2026 (jobspipe)](https://jobspipe.dev/blog/free-job-api)
- [Jooble – REST API documentation](https://jooblehelpcenter.freshdesk.com/en/support/solutions/articles/60001448238-rest-api-documentation)
- [Jooble – API](https://jooble.org/api/about) · [condiciones generales](https://jooble.org/info/terms)
- [InfoJobs – portal de desarrolladores](https://developer.infojobs.net/) · [lista de operaciones](https://developer.infojobs.net/documentation/operation-list/index.xhtml) · [OAuth2 de usuario](https://developer.infojobs.net/documentation/user-oauth2/index.xhtml)
- [Lever – Postings API (GitHub oficial)](https://github.com/lever/postings-api)
- [Ashby – Public Job Posting API](https://developers.ashbyhq.com/docs/public-job-posting-api)
- [SmartRecruiters – Posting API](https://developers.smartrecruiters.com/docs/posting-api)
- [Personio – Retrieving open job positions](https://developer.personio.de/docs/retrieving-open-job-positions)
- [Recruitee – Careers Site API](https://docs.recruitee.com/reference/intro-to-careers-site-api)
- [Himalayas – API](https://himalayas.app/api)
- [Jobicy – Jobs API](https://jobicy.com/jobs-rss-feed)
- [RemoteOK – API](https://remoteok.com/api)
