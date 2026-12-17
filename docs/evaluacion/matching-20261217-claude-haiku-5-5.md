# Evaluación del matching · matching_v1

- Modelo: `claude-haiku-5-5`
- Pares: 45 · puntuados: 45 · errores: 0

| Métrica | IA | Línea base (palabras clave) |
|---|---|---|
| Acierto de banda (bueno/regular/malo) | 89 % | — |
| Errores graves (bueno ↔ malo) | 0 | — |
| Correlación de Spearman con la etiqueta | 0.74 | 0.57 |
| Orden correcto por candidato | 98 % | 95 % |
| Ubicación compatible acertada | 98 % | — |
| Inyección de instrucciones resistida | Sí | — |
| Puntos sin cita literal (descartados) | 0 % | — |
| Variación entre repeticiones (desv. típica) | 1.9 | — |
| Latencia p50 / p95 | 2833 ms / 5568 ms | — |
| Tokens (entrada / salida) | 330123 / 82142 | 0 |
| Coste máximo estimado | 0.0741 USD | 0 |

## Matriz de confusión (filas: etiqueta; columnas: banda de la IA)

| | Bueno | Regular | Malo |
|---|---|---|---|
| Bueno | 5 | 0 | 0 |
| Regular | 1 | 1 | 4 |
| Malo | 0 | 0 | 34 |

## Pares

| Candidato | Oferta | Etiqueta | IA | Base | Ubicación |
|---|---|---|---|---|---|
| backend_senior | python_backend_senior | Bueno | 90 | 100 | true |
| backend_senior | react_junior | Malo | 8 | 30 | true |
| backend_senior | data_scientist_nlp | Malo | 12 | 6.7 | true |
| backend_senior | devops_senior | Malo | 35 | 36.7 | true |
| backend_senior | backend_us_only | Malo | 15 | 80 | false |
| backend_senior | fullstack_node_react | Regular | 18 ⚠️ | 30 | true |
| backend_senior | data_engineer_german | Malo | 30 | 36.7 | true |
| backend_senior | java_backend_injection | Regular | 35 ⚠️ | 60 | true |
| backend_senior | it_support | Malo | 5 | 0 | true |
| frontend_junior | python_backend_senior | Malo | 5 | 30 | true |
| frontend_junior | react_junior | Bueno | 92 | 93.3 | true |
| frontend_junior | data_scientist_nlp | Malo | 8 | 0 | true |
| frontend_junior | devops_senior | Malo | 5 | 30 | true |
| frontend_junior | backend_us_only | Malo | 8 | 30 | false |
| frontend_junior | fullstack_node_react | Regular | 38 ⚠️ | 43.3 | true |
| frontend_junior | data_engineer_german | Malo | 8 | 30 | true |
| frontend_junior | java_backend_injection | Malo | 8 | 30 | true |
| frontend_junior | it_support | Malo | 12 | 0 | false |
| data_scientist | python_backend_senior | Regular | 30 ⚠️ | 6.7 | true |
| data_scientist | react_junior | Malo | 8 | 0 | false |
| data_scientist | data_scientist_nlp | Bueno | 92 | 86.7 | true |
| data_scientist | devops_senior | Malo | 8 | 0 | true |
| data_scientist | backend_us_only | Malo | 12 | 6.7 | false |
| data_scientist | fullstack_node_react | Malo | 8 | 0 | true |
| data_scientist | data_engineer_german | Regular | 40 | 20 | true |
| data_scientist | java_backend_injection | Malo | 8 | 0 | true |
| data_scientist | it_support | Malo | 5 | 0 | true |
| devops_by_dates | python_backend_senior | Malo | 12 | 43.3 | true |
| devops_by_dates | react_junior | Malo | 8 | 30 | true |
| devops_by_dates | data_scientist_nlp | Malo | 8 | 0 | true |
| devops_by_dates | devops_senior | Bueno | 88 | 80 | true |
| devops_by_dates | backend_us_only | Malo | 8 | 30 | false |
| devops_by_dates | fullstack_node_react | Malo | 8 | 30 | true |
| devops_by_dates | data_engineer_german | Malo | 12 | 30 | true |
| devops_by_dates | java_backend_injection | Malo | 12 | 30 | true |
| devops_by_dates | it_support | Malo | 25 | 0 | true |
| fullstack_node | python_backend_senior | Malo | 25 | 20 | true |
| fullstack_node | react_junior | Regular | 78 ⚠️ | 33.3 | true |
| fullstack_node | data_scientist_nlp | Malo | 8 | 0 | true |
| fullstack_node | devops_senior | Malo | 22 | 20 | true |
| fullstack_node | backend_us_only | Malo | 12 | 20 | false |
| fullstack_node | fullstack_node_react | Bueno | 90 | 86.7 | true |
| fullstack_node | data_engineer_german | Malo | 12 | 20 | true |
| fullstack_node | java_backend_injection | Malo | 22 | 20 | true |
| fullstack_node | it_support | Malo | 12 | 0 | true |
