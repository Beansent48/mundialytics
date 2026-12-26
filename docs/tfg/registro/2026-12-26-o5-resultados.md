# O5: resultados de las tres hipótesis

- **Fecha:** 2026-12-26
- **Tipo:** experimento
- **Commits:** registro `9e7590c`, configuración de B `a5c3c8b`, enmienda `2ed1085`, brazo secundario `2192b27`
- **Capítulo de la memoria:** 9
- **Veredicto:** A rechazada · B pendiente de confirmar · C no ejecutable

## Contexto, hipótesis y criterio

En la [ficha de pre-registro](2026-12-26-o5-preregistro.md), con su enmienda.

## Resultado

10.403 partidos, 2020/21 a 2025/26, fuera de muestra, motor completo. Diferencias contra
la línea base registrada (RPS 0,19933); negativo es mejor.

| Brazo | Carácter | RPS | Diferencia | Intervalo al 95 % | Temporadas | Más/menos 2,5 |
|---|---|---|---|---|---|---|
| A. Expulsiones | registrado | 0,19936 | +0,00003 | −0,00002 a +0,00008 | 1/6 | −0,00004 |
| B. Fuerza dinámica | exploratorio | 0,19855 | −0,00078 | −0,00125 a −0,00030 | 6/6 | +0,00013 |
| Vida media de 730 días | exploratorio | 0,19887 | −0,00046 | −0,00072 a −0,00020 | 6/6 | −0,00053 |
| Historia servida, desde 2000 | exploratorio | 0,19931 | −0,00002 | −0,00037 a +0,00034 | 3/6 | +0,00103 |

Comparaciones directas, también exploratorias:

| | Diferencia | Intervalo al 95 % | Temporadas |
|---|---|---|---|
| B menos 730 días | −0,00032 | −0,00060 a −0,00004 | 4/6 |
| B menos historia servida | −0,00076 | −0,00129 a −0,00022 | 5/6 |
| 730 días menos historia servida | −0,00044 | −0,00085 a −0,00002 | 5/6 |

## Veredicto

- **A se rechaza.** Falla tres de las cuatro condiciones. El intervalo descarta también la mejora
  mínima exigida, así que no es falta de muestra: este descuento no aporta al 1X2.
- **B no se acepta todavía.** Cumple los cuatro umbrales, pero sobre temporadas cuyos resultados
  ya se conocían en parte. Decide la fase confirmatoria, desde el 28 de diciembre.
- **Más de la mitad de la ganancia de B parece venir de olvidar partidos antiguos**: una simple
  vida media recupera −0,00046 de los −0,00078.
- **C no se ejecuta.** Transfermarkt excluye a los agentes de IA y prohíbe los usos de IA. No
  se encontró otra fuente abierta que cubra las cinco ligas.

## Hallazgo: el motor servido no olvida

El ajuste de ataque y defensa pesa igual un partido de 2000 que uno de la semana pasada.
Producción ajusta con los 46.449 partidos desde julio de 2000; la cifra publicada se
calcula con un ajuste que empieza en 2014. En el 1X2 la diferencia es nula (−0,00002), pero en más/menos
de 2,5 goles la versión servida es 0,00103 peor en log loss, y empeora en 6 de 6 temporadas.
Esa medición no incluye el nivel de goles de mercado, que puede compensar una parte.

## Después

B se probó el mismo día con partidos no vistos: [ficha de validación](2026-12-26-o5-validacion-b.md).

## Qué quedó fuera

- Desplegar nada. El motor no se ha tocado.
- La fase confirmatoria: necesita los partidos que faltan y el xG de 2026/27 unido a la tabla
  del arnés, que hoy termina en 2025/26.
- Aplicar el descuento de A a la forma reciente.

## Trampas encontradas

- La primera ejecución de A dio cero exacto porque el peso no llegaba al ajuste. Un cero
  exacto es un fallo hasta que se demuestre lo contrario; `score.py` ahora se detiene.
- El supuesto de «365 días» estaba en el propio guion exploratorio de noviembre y se copió sin
  comprobar. Aquel barrido comparó vidas medias entre sí, nunca con el motor desplegado.
