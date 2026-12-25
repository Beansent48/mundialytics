# Tests de la web en la integración continua, y el modo liga probado en el navegador

- **Fecha:** 2026-12-25
- **Tipo:** componente
- **Commits:** `c956dbc`, `2fc9701`
- **Capítulo de la memoria:** 6 (integración continua) y anexo de defectos
- **Veredicto:** reproducido en local

## Contexto

La integración continua comprobaba tipos y lint de la web, pero no la compilaba ni
ejecutaba sus tests. Los de cuentas se saltaban solos si no había servidor, y un
test saltado se lee como uno pasado. Es el objetivo O6.

## Hipótesis u objetivo

Que cada PR compile la web y pruebe las cuentas contra un Postgres real, y que un
test saltado en la integración continua sea un fallo.

## Datos y diseño

Un trabajo nuevo, `web-accounts`: Postgres 17 vacío, migraciones, `next build`,
servidor de producción y `npm test`. La API de modelos se sustituye por un doble
(`web/tests/model-api-stub.mjs`), porque la real necesita datos que no están en git.
Lo que predice el modelo lo cubren los tests de Python, no estos.

## Resultado

Reproducido en una copia limpia, con PGlite en lugar de Postgres: 23 tests pasados,
0 saltados. Sin servidor, 2 fallan con `CI=1` y se saltan sin esa variable.

Al jugar una liga entera en el navegador aparecieron más fallos, ya corregidos:

| Fallo | Efecto |
|---|---|
| La fuerza de un club restaba la defensa | el Atlético salía 15.º de LaLiga y el Liverpool 9.º de la Premier; ahora 3.º y 1.º |
| El Monte Carlo de liga no tenía botón | la función existía en la API y nadie podía usarla |
| «Jugar la liga» no avisaba de que estaba simulando | se podía pulsar varias veces |
| El aviso de «otra simulación en marcha» no se pintaba | el botón parecía no hacer nada |
| Textos de la Champions y 38 jornadas en cualquier liga | Bundesliga y Ligue 1 tienen 34 |

Monte Carlo muestra ahora su margen: el del 95 % en el peor caso, 98/√n puntos. Con
39 simulaciones son ±16.

## Qué quedó fuera

- La pila de Docker sigue sin probarse con estos cambios.
- La web compilada en la integración continua no lleva datos: no sirve para revisar
  las páginas de partidos.

## Trampas encontradas

- `attack - defense` parece fuerza y no lo es: en este modelo una defensa alta es
  buena. El propio motor llama «balance» a esa resta.
