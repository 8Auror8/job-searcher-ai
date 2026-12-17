# ADR-0007: Roles de usuario y administración de cuentas

- **Estado:** Aceptado
- **Fecha:** 17/12/2026 (Sprint 3)
- **Cambia:** el actor «Administrador» del [análisis](../analisis.md), que no tenía pantalla propia

## Contexto

Hasta ahora todas las cuentas eran iguales y nadie podía ver cuántos usuarios había ni gestionar cuentas sin entrar en la base de datos. Hace falta una sección para administrar cuentas que no abra una puerta a los datos personales de los usuarios.

## Decisión

1. **Dos roles: `user` y `admin`**, guardados en la cuenta (`users.role`).
2. **El rol de admin solo se concede con la variable `ADMIN_EMAILS`** de Render, una lista de emails separados por comas. Los roles guardados se ponen de acuerdo con la variable al iniciar o renovar una sesión y cada vez que se usa la sección de administración, así que un cambio en Render se ve en la lista sin esperar a que esa persona vuelva a entrar. La app no tiene ninguna pantalla para nombrar admins, así que nadie puede convertirse en admin desde la web.
3. **Doble comprobación en el servidor:** cada operación de administración exige el rol `admin` **y** que el email siga en `ADMIN_EMAILS`. Quitar un email de la variable retira el acceso de inmediato. El frontend oculta la sección a quien no es admin, pero la seguridad no depende de ello.
4. **Lo que ve un admin:** totales y, por cuenta, email, rol, estado, fechas de alta y último acceso y número de CVs. **Nunca** el contenido de los CVs, las preferencias ni las ofertas puntuadas.
5. **Añadir usuarios por invitación:** el admin escribe un email y la persona recibe un enlace de un solo uso, válido 72 horas, para elegir su contraseña. El admin nunca conoce contraseñas ajenas. El enlace es distinto del de recuperación de contraseña y no sirve para lo mismo.
6. **Desactivar:** bloquea el acceso al instante (cada petición comprueba que la cuenta está activa) y cierra sus sesiones. No borra nada y se puede deshacer.
7. **Eliminar:** borrado definitivo de la cuenta y de todas las filas que dependen de ella. Se hace explícitamente tabla por tabla para que funcione igual en PostgreSQL y en SQLite. Exige escribir el email para confirmar.
8. **Protecciones:** un admin no puede desactivarse ni eliminarse a sí mismo, ni hacerlo con otro admin.

## Cómo se gestiona un admin

| Quiero… | Pasos |
|---|---|
| Nombrar admin a alguien | Añadir su email a `ADMIN_EMAILS` en Render (Environment) y guardar. Tendrá la sección al volver a entrar. |
| Quitarle el rol de admin | Quitar su email de `ADMIN_EMAILS` y guardar. Pierde el acceso en cuanto Render aplica el cambio; su cuenta y sus datos se conservan como usuario normal. |
| Eliminar la cuenta de un admin | Primero, quitar su email de `ADMIN_EMAILS`. Después, eliminar la cuenta desde «Administración» como cualquier otra. |
9. **Registro:** cada acción queda en los logs con el identificador del admin y el de la cuenta afectada, sin emails.

## Alternativas descartadas

- **Nombrar admins desde la web:** obliga a proteger una operación muy sensible y crea el problema de quién nombra al primero.
- **Script de línea de comandos:** el plan gratuito de Render no da acceso a la consola del servidor.
- **Que el admin ponga una contraseña temporal:** el admin conocería la contraseña y habría que forzar su cambio.
- **Borrado lógico (marcar como borrada):** contradice el derecho de supresión del RGPD. Para bloquear sin borrar ya existe «Desactivar».

## Consecuencias

- Para que las invitaciones lleguen hace falta configurar Resend. Sin él, el email solo aparece en los logs de Render, igual que la verificación del registro.
- El historial de acciones vive en los logs, que Render conserva poco tiempo. Una tabla de auditoría queda para el Sprint 6 (modelo de amenazas, «Repudio»).
