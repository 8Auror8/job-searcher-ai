# Empresas objetivo

> Versión 1.0 · 16/12/2026. Lista inicial para la HU-307 (Sprint 3). El número de ofertas cambia cada día.

La app lee las 16 empresas de la sección 1 desde [`companies.toml`](../backend/app/data/companies.toml). Para añadir una, basta con su nombre, plataforma e identificador.

Greenhouse y Lever se consultan empresa por empresa. Para esta lista se probaron 156 identificadores en sus APIs públicas: 61 de consultoras y 95 de empresas con presencia en España o trabajo remoto.

## 1. Trabajo remoto o con sede en España (Greenhouse y Lever)

La columna "España" cuenta las ofertas cuya ubicación menciona España o una de sus ciudades principales.

| Empresa | Plataforma | Identificador | Ofertas | España | Nota |
|---|---|---|---|---|---|
| GitLab | Greenhouse | `gitlab` | 235 | 11 | Las 11 en remoto |
| Grafana Labs | Greenhouse | `grafanalabs` | 120 | 10 | Las 10 en remoto |
| Canonical | Greenhouse | `canonical` | 320 | – | 290 desde casa; hay que filtrar por región |
| Veeva | Lever | `veeva` | 873 | 52 | 47 marcadas como remotas en España o Europa |
| Superside | Lever | `superside` | 14 | 3 | Remoto |
| Typeform | Greenhouse | `typeform` | 6 | 2 | Remoto |
| Twilio | Greenhouse | `twilio` | 102 | 2 | Remoto |
| Datadog | Greenhouse | `datadog` | 403 | 5 | Alguna en remoto |
| Fever | Greenhouse | `feverup` | 603 | 225 | 26 en remoto en total |
| Elastic | Greenhouse | `elastic` | 302 | 37 | La API no indica si son remotas |
| Jobandtalent | Lever | `jobandtalent` | 30 | 15 | Alguna híbrida |
| SumUp | Greenhouse | `sumup` | 334 | 12 | |
| Monzo | Greenhouse | `monzo` | 60 | 10 | |
| N26 | Greenhouse | `n26` | 26 | 9 | |
| Stripe | Greenhouse | `stripe` | 735 | 9 | |
| Wallapop | Greenhouse | `wallapop` | 6 | 6 | |

## 2. Consultoras

**No se encontró ninguna gran consultora en Greenhouse ni en Lever.** Se probaron con sus nombres habituales, así que no se descarta que alguna use otro identificador.

Se buscarán por nombre de empresa en los agregadores. La API de Jooble tiene un parámetro para ello (`companysearch`). Depende de la confirmación de uso de Jooble ([legal.md](legal.md)).

- **Españolas o de origen español:** Indra / Minsait, Ayesa, Babel, GMV, Hiberus, Izertis, knowmad mood, Plexus Tech, Seidor, Sngular, VASS, Viewnext, Paradigma Digital.
- **Internacionales con mucha presencia en España:** Accenture, Capgemini, Deloitte, Inetum, NTT DATA, Sopra Steria, EY, KPMG, PwC.
