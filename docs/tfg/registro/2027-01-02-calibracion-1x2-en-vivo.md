# Calibración del primer pronóstico 1X2 frente al cierre

- **Fecha:** 2027-01-02
- **Tipo:** medición en vivo y experimento retrospectivo con evaluación temporal
- **Commits:** `e81d7b4` (base), `e72b83e` (criterios), `cfc4be0` (ejecución y pruebas)
- **Capítulo de la memoria:** 7, 8 y 9
- **Veredicto:** indicio condicionado sin confirmar. Recalibración descartada.

## Contexto

Una media global puede ocultar un error sistemático en los partidos donde dos pronósticos discrepan. Se estudia el primer 1X2 registrado en vivo, antes de las revisiones matinales y de alineaciones. La unidad de evaluación es un partido. Este corte incluye versiones distintas del motor y es independiente del benchmark de seis temporadas.

## Hipótesis u objetivo

Cuando el motor asigna a su clase favorita al menos tres puntos porcentuales más que la referencia normalizada, se espera que sobreestime su frecuencia. Se compara siempre la misma clase en ambos vectores, incluso si el favorito del mercado es otro. Se prueba además si una temperatura global entrenada en el pasado mejora la distribución completa.

## Criterio de éxito

El [protocolo](../../../scripts/calibration_1x2_live/PROTOCOL.md) se registró antes de calcular los contrastes, con conocimiento de resultados agregados anteriores. Para detectar sobreestimación se exigían 50 casos, error superior a +3 puntos, signo positivo en los dos meses y límite inferior del intervalo del 95 % mayor que cero. Para conservar la temperatura se exigían al menos 0,001 de reducción del RPS conjunto, mejora en ambos bloques, límite superior del intervalo de la diferencia negativo y log loss sin aumento.

## Datos y diseño

Log público de `e81d7b4` y CSV 2627 de Football-Data disponibles al 1 de enero de 2027. En octubre a diciembre había 797 registros iniciales de 1X2. Se descartaron 288 europeos, seis sin cruce exacto y uno sin metadatos completos. Quedaron 502, de los que 178 eran de octubre. Los 324 evaluados entre el 1 de noviembre y el 30 de diciembre proceden de Premier League (92), Serie A (66), LaLiga (64), Bundesliga (55) y Ligue 1 (47). Solo ligas de clubes masculinos.

Se exige fecha y ambos clubes, tres probabilidades, hora de registro anterior al comienzo, corte de entrenamiento compatible, resultado y cierre completo. Se normalizan las tres inversas de Bet365 por su suma. El cierre se usa para evaluar y puede incorporar noticias posteriores al registro. No se le atribuye la misma información al motor.

La temperatura se ajustó por log loss en 141 partidos anteriores al 26 de octubre para noviembre y 287 anteriores al 24 de noviembre para diciembre. El límite es anterior al primer registro de cada bloque. T fue 0,78 en ambos casos. El escalado eleva cada probabilidad a 1/T y renormaliza. Para T menor que 1 concentra la distribución. Los intervalos son percentiles de 5000 remuestreos de semanas ISO completas con semilla 20270102. Se conservan las parejas de predicciones.

## Resultado

| Partidos con discrepancia ≥ 3 pp | n | Motor | Cierre | Observado | Exceso del motor |
|---|---:|---:|---:|---:|---:|
| Noviembre | 34 | 53,35 % | 45,26 % | 41,18 % | +12,18 pp |
| Diciembre | 56 | 52,68 % | 43,73 % | 46,43 % | +6,25 pp |
| Conjunto | 90 | 52,93 % | 44,31 % | 44,44 % | +8,49 pp |

Se acertaron 40 de los 90. El intervalo del exceso va de −3,81 a +18,15 pp. El signo coincide en los dos meses, pero el intervalo incluye cero. En el conjunto de 324 el motor asignó un 51,56 % medio a su favorito y acertó 171 veces (52,78 %), un error de −1,21 pp. Al seleccionar por discrepancia se condiciona la medición. La diferencia de ese estrato no debe trasladarse a todos los partidos.

| Distribución sobre los 324 partidos | RPS | Log loss | Brier | ECE |
|---|---:|---:|---:|---:|
| Motor | 0,20381 | 0,98369 | 0,58411 | 0,04772 |
| Cierre normalizado | 0,19856 | 0,96757 | 0,57351 | 0,05022 |
| Motor con temperatura | 0,20419 | 0,98603 | 0,58459 | 0,06498 |

RPS de dos acumuladas normalizado, Brier como suma de tres errores cuadrados, logaritmo natural y ECE con diez intervalos de igual anchura para la clase máxima de cada método. Menor es mejor. El cierre redujo el RPS en ambos bloques, con diferencia conjunta cierre menos motor de −0,00525 (IC del 95 % de −0,01191 a +0,00158). El ECE favoreció ligeramente al motor.

## Veredicto

La temperatura mejoró el RPS en uno de dos bloques (−0,00021 en noviembre y +0,00093 en diciembre). La diferencia conjunta fue +0,00038 (IC de −0,00423 a +0,00398). También empeoró el log loss y aumentó el exceso del estrato hasta +13,28 pp. Se descarta este ajuste global. No se cambia el motor.

## Qué quedó fuera

La evaluación es temporal respecto al ajuste de la temperatura. La hipótesis nació tras ver resultados agregados y todavía necesita una comprobación prospectiva. Se reservan los registros desde el 3 de enero hasta el 31 de marzo de 2027, con T fijada en 0,88 sobre los 502 partidos anteriores. Aún sin medir. No se ensayaron otros umbrales ni correcciones por liga.

## Trampas encontradas

- Solo hay nueve semanas de evaluación. Los intervalos son aproximados y condicionados a los ajustes realizados. Los cambios de versión y los desfases entre fechas de emisión y cierre pueden explicar parte del resultado.
- No se puede reconstruir el vector de tres clases a partir de una sola probabilidad histórica. Septiembre no entra en el experimento.
- Los nombres con apóstrofos requieren normalización. No se admite buscar por un fragmento ni desplazar el partido a otra fecha. La fecha de corte del entrenamiento tiene precisión diaria.

[Reproducción y pruebas](../../../scripts/calibration_1x2_live/README.md) · [Resultados de ejecución](../../../scripts/calibration_1x2_live/results.json)
