# Cuándo aparece la discrepancia del primer 1X2

- **Fecha:** 2027-01-02
- **Tipo:** ampliación exploratoria de la medición en vivo
- **Commits:** `db7101f` (protocolo) y `d5c7a26` (ejecución y pruebas)
- **Capítulo de la memoria:** 7 y 8
- **Veredicto:** la mayor parte de la diferencia ya figura en la primera referencia disponible. No se identifica una causa del error.

## Contexto

El [análisis previo](2027-01-02-calibracion-1x2-en-vivo.md) detectó 90 partidos de 324 en los que el motor daba al favorito propio al menos tres puntos porcentuales más que el cierre normalizado. Se conocía su error medio de +8,49 pp. Este nuevo trabajo usa los mismos encuentros, sin extraer conclusiones prospectivas.

## Hipótesis u objetivo

Comprobar si el desplazamiento del mercado entre las dos referencias explica más de la mitad de la distancia entre el motor y el cierre. La diferencia entre dos referencias y el error del pronóstico son preguntas distintas.

## Criterio de éxito

Se fijó en el [protocolo](../../../scripts/calibration_1x2_live/disagreement/PROTOCOL.md) antes de calcular la descomposición. Sean P la probabilidad del motor, A la del vector inicial B365, C la del cierre B365C e Y el indicador observado, siempre sobre la clase elegida por el motor. Se exigían 50 partidos, signo positivo de (A − C) − (P − A) en ambos meses y límite inferior del 95 % positivo. El criterio simétrico negativo indica que predomina la distancia presente en A.

## Datos y diseño

Los mismos 324 partidos de las cinco grandes ligas masculinas de clubes. Noviembre y diciembre de 2026. Mismo filtro temporal de primeros registros. Normalización proporcional independiente de cada tripleta completa B365, B365C y AvgC. No se mezclan fuentes para suplir ausencias. El remuestreo conserva juntas las observaciones de cada semana ISO, 5000 réplicas con semilla 20270102. Se reutilizan las nueve semanas del estudio previo.

## Resultado

| Periodo | n | P − A | A − C | Contraste |
|---|---:|---:|---:|---:|
| Noviembre | 34 | +6,41 pp | +1,67 pp | −4,74 pp |
| Diciembre | 56 | +8,23 pp | +0,72 pp | −7,51 pp |
| Conjunto | 90 | +7,54 pp | +1,08 pp | −6,46 pp |

El contraste queda entre −7,83 y −4,68 pp al 95 %. En los 90 partidos, el motor dio 52,93 %, la primera referencia 45,39 %, el cierre 44,31 % y se observó 44,44 %. Del diferencial de 8,62 pp entre motor y cierre, aproximadamente el 87,5 % ya está en la primera comparación. El error observado del motor se descompone en 7,54 + 1,08 − 0,13 = 8,49 pp, con redondeo. La incertidumbre del error respecto al resultado sigue siendo grande (−3,81 a +18,15 pp). No se le debe atribuir el intervalo del contraste entre referencias.

| Selección del grupo con el mismo umbral de 3 pp | n | En común con los 90 | P media | Acierto | Error medio |
|---|---:|---:|---:|---:|---:|
| B365 inicial | 86 | 76 | 52,00 % | 43,02 % | +8,98 pp |
| B365C | 90 | 90 | 52,93 % | 44,44 % | +8,49 pp |
| AvgC de cierre | 94 | 89 | 52,53 % | 42,55 % | +9,98 pp |

Los tres intervalos del error incluyen cero y las muestras se solapan. Cuando P queda al menos 3 pp por debajo de C, hay 144 partidos con previsión del 51,15 % y acierto del 61,11 %. En los 90 intermedios el error es +3,09 pp. Esta inversión del signo desaconseja una corrección fija a la baja.

Al retirar una liga cada vez, el exceso del grupo original queda entre +7,36 y +10,19 pp. Es +6,06 pp cuando motor y cierre comparten favorito (62) y +13,85 pp cuando difieren (28). Con favorito local es +7,54 pp (68) y con visitante +11,42 pp (22). No hay empates como clase máxima en este estrato. Con al menos siete días de antelación es +9,18 pp (73) frente a +5,53 pp (17) con menos de siete. Los cortes son exploratorios y no aíslan efectos.

Solo 14 de los 90 tienen un repaso compatible de alineaciones. La probabilidad media de la clase original pasa del 55,19 % al 52,27 %, una bajada de 2,92 pp. No se alcanza el mínimo descriptivo de 30. Los cambios también incluyen otras actualizaciones del modelo.

## Veredicto

Se rechaza que predomine el desplazamiento entre las referencias en este grupo. Se conserva el modelo actual. La evidencia distingue dos momentos de medición, sin demostrar por qué una estimación se apartó de la otra.

## Qué quedó fuera

No se retoca el umbral, no se ajusta un nuevo modelo y no se consulta el periodo de confirmación de enero a marzo. Para estudiar una causa hacen falta probabilidades con marcas horarias comparables y más revisiones emparejadas.

## Trampas encontradas

B365 sin C carece de hora individual. Puede reflejar información que aún no tenía el motor. Condicionar por una discrepancia observada al cierre puede inducir selección. Comparar el favorito de cada método por separado también cambiaría la variable objetivo.

[Reproducción](../../../scripts/calibration_1x2_live/disagreement/README.md) · [Métricas completas](../../../scripts/calibration_1x2_live/disagreement/results.json)
