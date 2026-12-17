# Seguridad

> Sprint 1 · Versión 1.0 · 16/11/2026. Se completa en cada sprint y se audita en el Sprint 6.

## 1. OWASP Top 10 (2021): medidas por categoría

| Categoría | Medidas | Estado |
|---|---|---|
| **A01 Control de acceso** | Dependencia `current_user` en todas las rutas privadas. Las consultas filtran siempre por `user_id`. Hay tests de autorización (un usuario no ve los datos de otro). Rol `admin` solo por configuración y comprobado en el servidor en cada petición; el admin no accede al contenido de los CVs ([ADR-0007](adr/0007-roles-y-administracion.md)). | Sprint 1: base ✅. Por recurso: Sprints 2–5. Roles ✅ |
| **A02 Fallos criptográficos** | HTTPS en todo el despliegue, argon2id para contraseñas y SHA-256 para los tokens guardados. Los secretos solo están en variables de entorno. | ✅ |
| **A03 Inyección** | ORM con parámetros enlazados y validación Pydantic de toda entrada. React escapa la salida. Prompt injection: el texto de CVs y ofertas se trata como dato (ver legal.md, sección 5). | ✅ / IA desde Sprint 2 |
| **A04 Diseño inseguro** | Modelado de amenazas en este documento y aprobación humana de todo lo que genera la IA. La app no actúa en sitios de terceros (ADR-0003). | ✅ |
| **A05 Configuración insegura** | Cabeceras de seguridad (CSP, HSTS, X-Content-Type-Options, Referrer-Policy, frame-ancestors). OpenAPI desactivado en producción y CORS cerrado. Los errores no exponen trazas. | ✅ |
| **A06 Componentes vulnerables** | Dependabot, `pip-audit` y `npm audit` en la CI, con versiones fijadas. | Sprint 1: Dependabot ✅ |
| **A07 Fallos de autenticación** | Rate limiting y mensajes genéricos. Verificación de email obligatoria. Tokens de un solo uso con caducidad. Rotación de refresh tokens con detección de reutilización. Al cambiar la contraseña se cierran todas las sesiones. | ✅ |
| **A08 Integridad de software y datos** | `package-lock.json` y dependencias fijadas, CI obligatoria para fusionar y JWT firmados. | ✅ |
| **A09 Registro y monitorización** | Logs JSON con `request_id`. Se registran los logins fallidos y la reutilización de tokens, nunca contraseñas, tokens ni contenido del CV. Los avisos, errores y acciones de admin se guardan 30 días y se consultan en Administración → Logs. | ✅ |
| **A10 SSRF** | La app no descarga URLs que proporcione el usuario. Las APIs de empleo son una lista cerrada de hosts. | Sprint 3 |

### Subida de archivos (Sprint 2)
- El tipo se detecta por los bytes (`%PDF-`, ZIP con `word/document.xml`), nunca por el nombre ni por el Content-Type.
- Límites: 5 MB, 20 páginas y 60.000 caracteres de texto. Los DOCX se rechazan si superan 25 MB descomprimidos (bombas zip).
- Se procesan en memoria y no se guardan; solo se conserva el texto (ADR-0005).
- Rate limit de 10 subidas por hora y por IP, y cuota de IA de 20 llamadas al día por usuario.
- Contra la *prompt injection*, el CV va delimitado en `<cv_document>`, se escapa el cierre de la etiqueta y la salida se valida con un esquema. Además, el *grounding* retira los datos que no aparecen en el CV.

### Encaje de ofertas (Sprint 3)
- **Prompt injection desde una oferta:** el texto va delimitado en `<job_offer>` y se escapa el cierre. El modelo no tiene herramientas y solo puede devolver el esquema. Cada punto necesita una cita literal. Riesgo residual: una oferta manipulada podría inflar su propia nota, pero no acceder a datos ni actuar.
- **Abuso y coste:** 10 búsquedas por hora y por IP, una activa por usuario, 20 ofertas por búsqueda y 60 puntuaciones al día.
- **Acceso:** resultados filtrados por `user_id`, con 404 para los de otro usuario y test de autorización.

### Administración (17/12/2026)
- El rol `admin` solo se concede con `ADMIN_EMAILS` en Render. Cada operación comprueba el rol y que el email siga en la lista, así que quitarlo retira el acceso al momento.
- Un usuario normal recibe 403 en todas las rutas `/admin`; hay un test por ruta.
- Las invitaciones usan tokens de un solo uso, guardados como hash, válidos 72 horas y separados de los de recuperación de contraseña.
- Desactivar comprueba `is_active` en cada petición y revoca los refresh tokens, así que el bloqueo es inmediato.
- Los admins no pueden desactivarse ni borrarse entre sí ni a sí mismos desde la web.

### Logs en la aplicación (17/12/2026)
- Un procesador de `structlog` copia los avisos, los errores y las acciones de admin a la tabla `log_events`; el resto de registros solo va a la consola de Render.
- Se guardan solo campos seguros (ids, códigos, contadores). Se descartan por nombre los campos sensibles (`email`, `to`, `token`, `password`, `text`…) y de las excepciones solo se guarda el tipo, nunca el mensaje ni la traza.
- Se borran automáticamente a los 30 días. Solo los admins pueden leerlos (`GET /admin/logs`, con test de 401 y 403).
- Si la base de datos falla al guardarlos, la petición sigue adelante: la observabilidad nunca debe tumbar la app.

### Envío de emails (17/12/2026)
- Resend envía desde `no-reply@onejobhub.com`, un dominio verificado con DKIM, SPF y DMARC, lo que dificulta que alguien suplante a la app por email.
- La clave de Resend solo tiene permiso de envío y solo para ese dominio, y vive en las variables de Render.
- Un fallo de envío nunca rompe la petición: el registro y la recuperación de contraseña responden igual (202) haya salido o no el email, para no revelar nada. El fallo se registra sin la dirección ni el contenido del email.

### Cierre del sitio
En producción la API está **cerrada por defecto**: responde 503 a todo (acceso, registro y sesiones ya abiertas), salvo a `/api/health`. Se abre con `PUBLIC_ACCESS=true` en Render y se cierra quitando esa variable. El bloqueo está en el servidor, así que también protege las llamadas directas a la API.

## 2. Modelo de amenazas (STRIDE resumido)

| Amenaza | Ejemplo | Mitigación |
|---|---|---|
| Suplantación | Robo de la cookie de sesión | httpOnly + Secure + SameSite, access token de vida corta, detección de reutilización |
| Manipulación | Petición forjada desde otra web | SameSite=Lax + CSRF *double submit* |
| Repudio | "Yo no borré mi cuenta" | Registro de auditoría de acciones sensibles (Sprint 6) |
| Fuga de información | Enumerar emails registrados | Respuestas 202 uniformes y mensajes de login genéricos |
| Denegación de servicio | Fuerza bruta o abuso de la IA | Rate limiting y topes de llamadas a la IA por usuario |
| Elevación de privilegios | Leer el CV de otro usuario | Filtro por `user_id` en los repositorios y tests de autorización |

## 3. Gestión de secretos

| Secreto | Dónde vive |
|---|---|
| `JWT_SECRET` | Variable de entorno en Render (≥ 32 bytes aleatorios) |
| `DATABASE_URL` | Variable de entorno en Render (Neon) |
| `GOOGLE_CLIENT_SECRET` | Variable de entorno en Render |
| `RESEND_API_KEY`, `ANTHROPIC_API_KEY`, `VOYAGE_API_KEY` | Variables de entorno en Render |

`.env` está en `.gitignore`. El repositorio solo contiene `.env.example`, sin valores reales.

## 4. Política de contraseñas

- Entre 10 y 128 caracteres, sin reglas de composición forzadas (NIST SP 800-63B).
- Hash argon2id con los parámetros por defecto de `argon2-cffi`. Si cambian los parámetros, el hash se recalcula automáticamente en el siguiente login.
