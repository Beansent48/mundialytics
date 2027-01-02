# ¿Mejora el primer 1X2 una referencia probabilística externa?

- **Fecha:** 2027-01-02
- **Tipo:** contraste retrospectivo y diagnósticos exploratorios
- **Commits:** `fa0d3dc` (protocolo) y `0a15006` (medición y pruebas)
- **Capítulo de la memoria:** 7 y 8
- **Veredicto:** la mezcla fija no supera el criterio. Se conserva el modelo actual.

## Contexto

La [descomposición previa](2027-01-02-origen-discrepancia-1x2.md) encontró que buena parte de la discrepancia con el cierre estaba presente en la primera referencia. Aquí se reutilizan los 324 partidos, incluidos aquellos en los que ambos métodos coinciden. El rendimiento global ya se conocía.

## Hipótesis u objetivo

Comprobar si la distribución de Mundialytics P aporta información adicional a la primera referencia normalizada A. Evaluar por separado posibles explicaciones del exceso de confianza del favorito y qué cambia al conocer las alineaciones.

## Criterio de éxito

El [protocolo](../../../scripts/calibration_1x2_live/incremental/PROTOCOL.md) fijó antes de este cálculo una mezcla de 80 % de A y 20 % de P. Se exigió reducir RPS en al menos 0,001, mejorar ambos meses, obtener un límite superior del 95 % negativo y mantener o reducir la pérdida logarítmica. Cada diagnóstico secundario requiere 30 encuentros por grupo y un intervalo que excluya cero en la dirección prevista.

## Datos y diseño

Cinco grandes ligas masculinas de clubes. Primer registro previo al partido, temporada 2026/27. Se normaliza cada tripleta completa por separado. Los errores se emparejan por encuentro. Remuestreo por nueve semanas ISO, 5000 réplicas y semilla 20270102. Se compara la misma clase favorita del motor antes y después de cada revisión. Cualquier diferencia del indicador se calcula entre favorito y rival. Un empate de indicador se incluye en el grupo de comparación.

## Resultado

| Periodo | n | RPS de A | RPS de la mezcla | Diferencia |
|---|---:|---:|---:|---:|
| Noviembre | 157 | 0,198183 | 0,199346 | +0,001163 |
| Diciembre | 167 | 0,201107 | 0,200164 | −0,000943 |
| Conjunto | 324 | 0,199690 | 0,199768 | +0,000077 |

Las diferencias se calculan antes del redondeo. Intervalo conjunto del 95 % de −0,001360 a +0,001388. La pérdida logarítmica sube de 0,970720 a 0,971278. La pendiente del RPS en peso cero es −0,000547 con intervalo de −0,007721 a +0,006070. Las dos referencias de cierre también dan una diferencia conjunta desfavorable, +0,000191 con B365C y +0,000239 con AvgC.

| Condición del favorito frente al rival | Sí / resto | Diferencia de error en pp | Intervalo del 95 % en pp |
|---|---:|---:|---:|
| Mayor distancia entre diferencial xG y diferencial de goles | 137 / 187 | −5,50 | −11,61 a +0,67 |
| Rivales previos con menos puntos por partido | 145 / 157 | −5,09 | −15,92 a +4,49 |
| Más partidos de liga en los 14 días anteriores a la emisión | 54 / 270 | +6,66 | −8,17 a +18,80 |

El error es probabilidad menos acierto. Los dos primeros contrastes usan cinco partidos hasta el corte de entrenamiento, excluyendo el día de emisión y los posteriores. Para medir dificultad se exigen tres partidos de cada rival antes de su cruce. Se pierden 22 observaciones.

Hay 66 revisiones comparables en seis semanas. Con mayor proporción de ausencias del favorito (28), su probabilidad baja 3,23 pp. En los otros 38 sube 2,77 pp. Diferencia de revisiones de −6,00 pp, entre −7,38 y −4,95 pp. El RPS disminuye en 0,008335 y 0,006899 respectivamente. El primer grupo no alcanza el mínimo. Solo en un encuentro se pueden reconstruir los onces completos de ambos clubes y de sus partidos de liga inmediatamente anteriores.

## Veredicto

Ninguno de los criterios se cumple. El cambio de signo entre meses y la incertidumbre desaconsejan adoptar la mezcla. El contraste tampoco descarta información en otras combinaciones. La reacción ante ausencias merece seguimiento con más revisiones emparejadas.

## Qué quedó fuera

No se infieren traspasos por la ausencia de un jugador. Faltan registros fechados de movimientos. No se cuentan otras competiciones para medir carga, no se ajustan pesos y se reserva enero–marzo para confirmación prospectiva.

## Trampas encontradas

La primera referencia carece de hora individual. Puede incorporar información posterior a la emisión. Los xG externos pueden diferir de los empleados por el motor. Las revisiones incorporan otros cambios además de las bajas. Con pocas semanas y múltiples contrastes, las asociaciones no identifican una causa.

[Reproducción](../../../scripts/calibration_1x2_live/incremental/README.md) · [Métricas completas](../../../scripts/calibration_1x2_live/incremental/results.json)
