# O5-B: validación con datos no vistos

- **Fecha:** 2026-12-26
- **Tipo:** experimento
- **Commits:** registro `8fa2a51`; `8bd57b7` arregla la carga, antes de ejecutar
- **Capítulo de la memoria:** 9
- **Veredicto:** V1 cumplida; V2 no concluyente; sin desplegar

## Contexto

B mejoró en las seis temporadas históricas, pero parte de esos resultados ya se conocían.
La [confirmación registrada](2026-12-26-o5-preregistro.md) espera a los partidos desde el
28 de diciembre y **no cambia**. Aquí se añaden dos pruebas sobre partidos en los que
ningún brazo de O5 se ha puntuado nunca.

## Hipótesis u objetivo

La fuerza actualizada tras cada jornada predice mejor el 1X2 que el ajuste desplegado,
que pesa igual todos los partidos pasados. La misma configuración congelada: paso 0,02,
sin retroceso. Nada se vuelve a ajustar.

## Criterio de éxito

- **V1, segundas divisiones (principal).** Las cuatro condiciones del pre-registro: media de
  −0,0005 o mejor, 5 de 6 temporadas, intervalo al 95 % por debajo de cero y más/menos de 2,5
  no más de 0,0005 peor.
- **V2, 2026/27 ya jugado (secundaria).** Con 608 partidos solo se verían efectos de unos
  0,003. Se informa de la media y el intervalo; si incluye el cero, «no concluyente».
- **Pregunta añadida:** si B mejora también a la vida media de 730 días. Si no, la ganancia
  es de olvidar, no de la estructura dinámica.

V1 no autoriza a desplegar: prueba la idea en otras ligas y solo en la capa de fuerza. El
despliegue depende de la fase confirmatoria.

## Datos y diseño

- **V1:** cinco segundas divisiones, 2020/21 a 2025/26, historia desde 2014/15. Sin xG ni valor de
  plantilla: se compara la capa de ataque y defensa sola, con la misma conversión a 1X2.
- **V2:** cinco grandes ligas, de agosto al 3 de diciembre de 2026, motor completo.
- Reajuste semanal de los brazos estáticos; B aprende al acabar cada día.
- **Ya conocido:** el rendimiento del motor desplegado en 2026/27. El de B y 730 días, no.
- Guiones: `refit_ad.py`, `dynamic.py`, `components.py` y `validate.py`, en `scripts/o5/`.

## Resultado

| Prueba | B − desplegado | Intervalo al 95 % | Mejora en | Más/menos 2,5 | Criterio |
|---|---|---|---|---|---|
| V1, 12.330 partidos | −0,00518 | −0,00674 a −0,00365 | 6/6 temporadas | −0,01163 | cumple las cuatro |
| V2, 608 partidos | −0,00002 | −0,00213 a +0,00188 | 2/5 ligas | −0,00124 | no concluyente |

B frente a la vida media de 730 días: −0,00207 en V1 (−0,00323 a −0,00094, 6/6) y +0,00032 en V2
(−0,00098 a +0,00173).

## Veredicto

La idea se sostiene fuera de las ligas donde nació, y no se reduce a olvidar partidos
antiguos. Falta demostrar que mejora el motor completo en partidos nuevos: eso lo decide la
fase confirmatoria. No se despliega.

## Trampas encontradas

- En V2 el valor de plantilla solo cubría el 59,7 % de los partidos: faltan datos del 17 de agosto
  al 28 de septiembre y el arnés los descartaba a los 10 días. El motor admite 120. Con ese límite,
  96,5 % de cobertura y −0,00011 (−0,00216 a +0,00176). Los dos resultados se conservan.

El análisis completo, con figuras, está en el [dosier del capítulo 9](../03-dosier-o5.md).
