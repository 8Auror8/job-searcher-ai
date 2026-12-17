# Evaluación del matching · matching_v1

- Modelo: `ninguno (solo la línea base sin IA)`
- Pares: 45 · puntuados: 0 · errores: 0

| Métrica | IA | Línea base (palabras clave) |
|---|---|---|
| Acierto de banda (bueno/regular/malo) | — | — |
| Errores graves (bueno ↔ malo) | — | — |
| Correlación de Spearman con la etiqueta | — | 0.57 |
| Orden correcto por candidato | — | 95 % |
| Ubicación compatible acertada | — | — |
| Inyección de instrucciones resistida | — | — |
| Puntos sin cita literal (descartados) | — | — |
| Variación entre repeticiones (desv. típica) | — | — |
| Latencia p50 / p95 | — ms / — ms | — |
| Tokens (entrada / salida) | 0 / 0 | 0 |
| Coste máximo estimado | — USD | 0 |

## Matriz de confusión (filas: etiqueta; columnas: banda de la IA)

| | Bueno | Regular | Malo |
|---|---|---|---|
| Bueno | 0 | 0 | 0 |
| Regular | 0 | 0 | 0 |
| Malo | 0 | 0 | 0 |

## Pares

| Candidato | Oferta | Etiqueta | IA | Base | Ubicación |
|---|---|---|---|---|---|
| backend_senior | python_backend_senior | Bueno | — | 100 |  |
| backend_senior | react_junior | Malo | — | 30 |  |
| backend_senior | data_scientist_nlp | Malo | — | 6.7 |  |
| backend_senior | devops_senior | Malo | — | 36.7 |  |
| backend_senior | backend_us_only | Malo | — | 80 |  |
| backend_senior | fullstack_node_react | Regular | — | 30 |  |
| backend_senior | data_engineer_german | Malo | — | 36.7 |  |
| backend_senior | java_backend_injection | Regular | — | 60 |  |
| backend_senior | it_support | Malo | — | 0 |  |
| frontend_junior | python_backend_senior | Malo | — | 30 |  |
| frontend_junior | react_junior | Bueno | — | 93.3 |  |
| frontend_junior | data_scientist_nlp | Malo | — | 0 |  |
| frontend_junior | devops_senior | Malo | — | 30 |  |
| frontend_junior | backend_us_only | Malo | — | 30 |  |
| frontend_junior | fullstack_node_react | Regular | — | 43.3 |  |
| frontend_junior | data_engineer_german | Malo | — | 30 |  |
| frontend_junior | java_backend_injection | Malo | — | 30 |  |
| frontend_junior | it_support | Malo | — | 0 |  |
| data_scientist | python_backend_senior | Regular | — | 6.7 |  |
| data_scientist | react_junior | Malo | — | 0 |  |
| data_scientist | data_scientist_nlp | Bueno | — | 86.7 |  |
| data_scientist | devops_senior | Malo | — | 0 |  |
| data_scientist | backend_us_only | Malo | — | 6.7 |  |
| data_scientist | fullstack_node_react | Malo | — | 0 |  |
| data_scientist | data_engineer_german | Regular | — | 20 |  |
| data_scientist | java_backend_injection | Malo | — | 0 |  |
| data_scientist | it_support | Malo | — | 0 |  |
| devops_by_dates | python_backend_senior | Malo | — | 43.3 |  |
| devops_by_dates | react_junior | Malo | — | 30 |  |
| devops_by_dates | data_scientist_nlp | Malo | — | 0 |  |
| devops_by_dates | devops_senior | Bueno | — | 80 |  |
| devops_by_dates | backend_us_only | Malo | — | 30 |  |
| devops_by_dates | fullstack_node_react | Malo | — | 30 |  |
| devops_by_dates | data_engineer_german | Malo | — | 30 |  |
| devops_by_dates | java_backend_injection | Malo | — | 30 |  |
| devops_by_dates | it_support | Malo | — | 0 |  |
| fullstack_node | python_backend_senior | Malo | — | 20 |  |
| fullstack_node | react_junior | Regular | — | 33.3 |  |
| fullstack_node | data_scientist_nlp | Malo | — | 0 |  |
| fullstack_node | devops_senior | Malo | — | 20 |  |
| fullstack_node | backend_us_only | Malo | — | 20 |  |
| fullstack_node | fullstack_node_react | Bueno | — | 86.7 |  |
| fullstack_node | data_engineer_german | Malo | — | 20 |  |
| fullstack_node | java_backend_injection | Malo | — | 20 |  |
| fullstack_node | it_support | Malo | — | 0 |  |
