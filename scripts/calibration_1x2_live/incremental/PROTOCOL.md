# Protocolo complementario de señal incremental · 2 de enero de 2027

Estudio retrospectivo sobre la muestra conocida de 324 partidos de noviembre y diciembre de 2026. Se conocen el rendimiento agregado y las discrepancias publicadas en esta rama. Estos criterios se fijan antes de ejecutar los nuevos contrastes. Se mantiene reservado el trimestre prospectivo. No se modifica la referencia publicada, el motor ni la aplicación.

## Pregunta principal

¿Añade señal la distribución inicial P al vector A de la primera referencia B365 normalizada? Comparar A con 0,8 A + 0,2 P, peso fijo moderado sin optimización. Evaluar los tres desenlaces de cada encuentro, RPS y log loss emparejados. Exigir reducción de RPS ≥ 0,001, signo favorable en noviembre y diciembre, extremo superior del intervalo del 95 % negativo y log loss sin aumento. Repetir como sensibilidad con B365C y AvgC. Medir también la derivada media de RPS en el peso cero en dirección a P. Una estimación positiva implica que ningún peso positivo de esa mezcla convexa mejora el RPS en esta muestra. No implica ausencia de información en modelos no lineales.

## Diagnósticos exploratorios

Fijar la clase favorita de P. Medir diferencias en P menos acierto y P menos A. No modificar la clase con datos posteriores. Examinar los 324 partidos y documentar exclusiones.

1. xG. Hipótesis de sobreestimación cuando el favorito tiene mejor diferencial xG que diferencial de goles, relativo al otro club. Últimos cinco encuentros ligueros anteriores o iguales al corte de entrenamiento, anteriores al día de emisión. Contrastar diferencia positiva frente al resto. Los xG de Football-Data son una aproximación externa a los del motor.
2. Rivales y calendario. En la misma ventana comparar dificultad media de los rivales según puntos por partido previos a cada cruce, mínimo tres encuentros y sin el propio cruce. Examinar si el exceso crece con rivales más fáciles. Para carga comparar más partidos de liga del favorito frente al rival en los 14 días anteriores a la emisión. Solo información histórica. No inferir descanso en otras competiciones.
3. Bajas y rotación. En repasos XI válidos medir si la clase favorita propia baja más cuando tiene mayor proporción ausente. Comparar por separado el número de cambios respecto al partido de liga inmediatamente anterior. Requerir dos onces completos por club para medir rotación y la identidad temporal exacta. Comparar RPS antes y después en cada intersección. No inferir traspasos a partir de ausencias.

Para los contrastes descriptivos exigir al menos 30 partidos por grupo y un intervalo del 95 % que no incluya cero con signo previsto para destacar una pista. Remuestrear conjuntamente por semanas ISO del partido, 5000 réplicas y semilla 20270102. Presentar resultados aunque no se cumplan los mínimos. Son comparaciones múltiples exploratorias sin interpretación causal.
