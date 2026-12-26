# Juegos diarios: pronósticos contra el modelo, reto de SquadLab y ligas privadas

- **Fecha:** 2026-12-26
- **Tipo:** componente y corrección
- **Commits:** `3331156`
- **Capítulo de la memoria:** 6 (plataforma web) y anexo de defectos
- **Veredicto:** verificado en local

## Contexto

La web enseñaba predicciones, pero no dejaba compararse con ellas. SquadLab daba
niveles y logros con dos fallos: prometía cambios de carta que la API no concedía,
y juzgaba el logro «Superviviente» con las plazas de una liga de 20 equipos.
Nada de esto forma parte de los objetivos O1 a O6.

## Hipótesis u objetivo

Que cualquiera pueda medirse con el modelo sobre los mismos partidos, sin dinero
ni cuotas, y que el servidor sea el único que decide qué se pregunta, cuándo se
cierra y cuánto vale.

## Datos y diseño

- **Selección:** hasta cinco partidos al día de las cinco grandes ligas. El sorteo
  usa la fecha como semilla, así que es el mismo para todos. Los derbis y clásicos
  de una lista fija salen siempre. Cada partido hace una sola pregunta.
- **Congelado:** las preguntas y la respuesta del modelo se guardan al publicarse.
  Una predicción posterior no cambia lo que ya se está jugando.
- **Cierre y resolución:** no se admite una respuesta después del inicio. Se puntúa
  con el resultado real, una sola vez, y se anula si a los 14 días no hay dato.
- **Puntos:** por cercanía, con un extra si se supera al modelo. El modelo juega con
  las mismas reglas, sin el extra.
- **Reto diario:** 18 manos iguales para todos. El servidor comprueba que cada carta
  estaba en su mano y admite un intento al día.
- **Ligas privadas:** se entra con un código. Los miembros ven apodo y puntos.

Código: `api/picks.py`, `web/lib/picks.ts`, `web/lib/picks-data.ts`,
`web/lib/leagues-data.ts`. Migración `0006`.

## Resultado

- Tests de la web: 39 pasados, 0 saltados, con PGlite en lugar de Postgres y un
  doble de la API de modelos. Ocho lecturas simultáneas de un partido terminado lo
  puntúan una sola vez.
- Suite de Python: 859 pasados, 3 saltados.
- En el navegador, con la API real: un pronóstico guardado, una liga creada y un reto
  diario jugado entero, en 375 px y en 1024 px.

## Qué quedó fuera

- Partidos de competiciones europeas.
- Envío real de correo: el código usa SMTP, pero no se ha probado con un proveedor.
- La pila de Docker.
- La resolución de córners y tarjetas depende de la actualización de datos, así que
  llega después que la de goles.

## Trampas encontradas

- Un premio puede estar escrito en la web y no existir en la API: el límite de cambios
  de carta estaba en los dos sitios con valores distintos. Ahora hay un test que fija
  el máximo de la web en el que acepta la API.
- Añadir una entrada al menú desbordaba la cabecera a 1024 px. Solo se vio al medirlo.
- La nota «se guarda según eliges» era falsa en el reto diario.
