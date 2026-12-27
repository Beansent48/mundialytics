# Avisos de experiencia, logros con progreso y clasificación general

- **Fecha:** 2026-12-27
- **Tipo:** componente y corrección
- **Commits:** `1628996`
- **Capítulo de la memoria:** 6 (plataforma web) y anexo de defectos
- **Veredicto:** verificado en local

## Contexto

La web daba experiencia y logros, pero apenas lo contaba: solo al final de una partida de
SquadLab, y sin decir qué logros eran. Lo ganado con un pronóstico o un duelo no se
anunciaba nunca. No había más clasificación que la del reto diario. Nada de esto forma
parte de los objetivos O1 a O6.

## Hipótesis u objetivo

Que cada punto de experiencia se pueda explicar, que se avise una sola vez aunque se
ganara sin estar delante, y que se pueda comparar con otras personas sin publicar nombres.

## Datos y diseño

- **Libro de pagos (`xp_event`, migración `0008`):** una fila por pago, con origen, cantidad y
  fecha. Se escribe en la misma transacción que sube el total. De él salen los avisos, las
  tablas de la semana y del mes, y la pestaña de actividad.
- **Avisos:** el servidor guarda qué no se ha visto. Leerlo lo marca como visto en la misma
  sentencia, así que dos pestañas no anuncian lo mismo. SquadLab y los duelos piden el
  aviso al acabar el último partido, para no adelantar el resultado.
- **Logros:** 65 en total. Los que cuentan algo salen de una sola tabla de objetivos, que
  usan tanto la barra de progreso como la concesión.
- **Clasificación:** experiencia, pronósticos y duelos ganados, por semana, mes o total. Solo
  aparece quien ha elegido un apodo; los demás cuentan para los puestos. La semana empieza
  el lunes, en hora de Madrid.

Código: `web/lib/gamification.ts`, `web/lib/gamification-data.ts`, `web/lib/career-data.ts`,
`web/lib/ranking-data.ts` y `web/components/gamification/`.

## Resultado

- Tests de la web: 55 pasados, 0 saltados, con PGlite en lugar de Postgres y un doble de la
  API de modelos. Incluyen dos lecturas simultáneas de los avisos, que el historial sume lo
  mismo que el total y que la tabla no contenga nombre, correo ni identificador.
- En el navegador, con la API real: una Champions jugada entera en Sandbox, con su aviso,
  once logros y subida de nivel. Clasificación y perfil, en escritorio; aviso y
  clasificación, también en 375 px.

## Qué quedó fuera

- La experiencia anterior a esta versión está en el total, pero no en la semana ni en el mes:
  no se guardaba cuándo se ganó.
- La pila de Docker, que estaba apagada.
- La suite de Python no se repitió: no cambia nada de Python.

## Trampas encontradas

- Postgres reordena las claves de un `jsonb`. Dos logros tomaban «las once primeras cartas»
  de la plantilla guardada como si fueran el once titular.
- Un logro nuevo puede estar ya cumplido por cuentas antiguas. Se concede al abrir el
  perfil, que es donde se vería la barra llena sin su medalla.
