# ADR-0008: Preselección de ofertas por palabras clave, sin Voyage

- **Estado:** Aceptado
- **Fecha:** 17/12/2026 (Sprint 3)
- **Cambia:** los puntos 2 y 3 del [ADR-0006](0006-encaje-de-ofertas.md) y la fila «Embeddings» del [ADR-0001](0001-stack-tecnologico.md)

## Contexto

Antes de que Claude puntúe, la app elige qué ofertas merecen esa llamada: unas 20 por búsqueda entre cientos. El ADR-0006 hacía esa preselección con embeddings de Voyage AI guardados en pgvector y, sin clave, con coincidencia de puesto y habilidades.

Dos hechos cambiaron la decisión:

1. **Privacidad.** Voyage puede usar por defecto los textos que recibe para entrenar sus modelos. Desactivarlo exige registrar un método de pago, y a 17/12/2026 sigue siendo así. Aunque solo recibía puestos, habilidades y años, era un tercero más con datos del CV y una condición difícil de explicar en el consentimiento.
2. **Evidencia.** La [evaluación del matching](../evaluacion/README.md) (HU-306) mostró que la preselección por palabras clave ya ordena bien el 95 % de las ofertas de cada candidato, y que la calidad final la da Claude (Spearman 0,74). La preselección no tiene que ser perfecta: solo dejar las buenas entre las primeras.

Además, producción nunca tuvo la clave de Voyage, así que la app ya funcionaba sin él.

## Decisión

1. **Se elimina Voyage** del código, la configuración, el consentimiento y la documentación legal.
2. **La preselección es siempre por palabras clave** (`KeywordRanker`): compara los puestos buscados o desempeñados y las habilidades del CV con el título, las etiquetas y la descripción de cada oferta, con equivalencias como «developer», «desarrollador» o «engineer». Se ejecuta en nuestro servidor y **ningún dato sale de él** en este paso.
3. **Se borra la tabla `job_embeddings`** con una migración. La extensión `vector` de PostgreSQL y el paquete `pgvector` se mantienen solo porque migraciones anteriores los usan.
4. **El consentimiento conserva su versión** (`2026-12`): quitar un destinatario reduce el tratamiento, así que los consentimientos ya dados siguen cubriendo lo que se hace ahora.

## Alternativas descartadas

| Alternativa | Por qué no |
|---|---|
| Registrar un método de pago en Voyage y desactivar el entrenamiento | Coste y gestión de un proveedor más para una mejora pequeña y no medida. |
| Dejar el código de Voyage desactivado | El consentimiento y la política seguirían nombrando un proveedor que no se usa, y habría código sin probar en producción. |
| Embeddings con un modelo local (sentence-transformers) | Necesita más memoria de la que da el plan gratuito de Render (ADR-0001). |
| Embeddings de otro proveedor | Mismo problema de privacidad que hay que revisar en cada uno, y la evaluación no muestra que haga falta. |

## Consecuencias

- ✅ Un encargado del tratamiento menos y un consentimiento más sencillo: solo Anthropic recibe datos del CV.
- ✅ Menos código, configuración y dependencias externas; la búsqueda no depende de límites de otra API.
- ⚠️ Una oferta que encaja pero usa palabras muy distintas a las del CV («ingeniero de plataforma» frente a «DevOps») puede quedar fuera de las 20 primeras. Se mitiga ampliando las equivalencias de puestos y midiendo cualquier cambio con el mismo conjunto de evaluación.
- 🔁 Si en el futuro hiciera falta búsqueda semántica, la evaluación permite comparar una alternativa con estos resultados antes de adoptarla.
