# Protocolo del 2 de enero de 2027 · calibración 1X2 en vivo

Base pública e81d7b4. Criterios fijados antes de ejecutar este contraste. Ya se conocían resultados agregados de la temporada y del benchmark histórico. Este análisis es retrospectivo. El siguiente trimestre queda reservado para confirmación.

## Pregunta y población

¿Sobreestima el motor la probabilidad de su clase más probable cuando supera al consenso de referencia? Usar el primer pronóstico de 1X2 de cada partido de liga masculina de clubes de E0, SP1, I1, F1 y D1. No mezclar segundas divisiones, copas europeas, selecciones ni repasos de alineación. Exigir vector completo, marca anterior al inicio y corte de entrenamiento anterior a la fecha del registro o de ese mismo día. Asociar por fecha y ambos clubes mediante normalización y equivalencias explícitas, nunca por similitud parcial. Excluir duplicados ambiguos y fechas sin correspondencia.

La referencia de evaluación son los tres precios de cierre B365C de Football-Data transformados en probabilidades mediante normalización proporcional de sus inversas. No usar esos precios para entrenar ni para elegir la predicción del motor. El cierre puede contener información posterior al registro.

## Contraste principal

Elegir la clase de mayor probabilidad del motor antes de comparar. Medir su probabilidad menos el indicador observado en el estrato donde supera al cierre normalizado en al menos 3 puntos porcentuales. Publicar también el error en esas mismas clases del cierre y los datos del conjunto completo. No confundir este contraste condicionado a la discrepancia con calibración marginal. Umbral fijo, sin exploración de alternativas.

Octubre de 2026 es el periodo inicial. Evaluar noviembre y diciembre por separado y juntos. Señal de sobreestimación si el error conjunto del estrato supera +3 puntos, es positivo en ambos meses, hay al menos 50 casos y el límite inferior del intervalo del 95 % queda por encima de cero. Remuestrear semanas ISO completas con reemplazo, emparejando los métodos, 5000 réplicas y semilla 20270102. Pocas semanas implican incertidumbre adicional.

## Corrección candidata

Ajustar una única temperatura por log loss multiclase en una malla de 0,70 a 1,50 en pasos de 0,01 con desempate hacia 1. Para cada mes usar solo partidos anteriores al mes y al registro más antiguo de ese bloque. Exigir 50 ejemplos de ajuste. Medir RPS normalizado, log loss natural, Brier de tres clases y ECE de la clase máxima en diez intervalos. Para pasar a otra evaluación exigir reducción de RPS de al menos 0,001 en conjunto, mejora en ambos bloques, límite superior del intervalo de la diferencia por debajo de cero y log loss conjunto sin aumento. Sin cambios automáticos del motor.

## Confirmación prospectiva

Repetir el contraste principal con primeros pronósticos registrados desde el 3 de enero de 2027 UTC y partidos entre el 3 de enero y el 31 de marzo inclusive. Exigir signo positivo en los tres meses, al menos 100 casos y el mismo umbral e intervalo. Evaluar una sola vez tras el cierre de marzo. Congelar el ajuste con resultados de octubre a diciembre disponibles antes del 2 de enero. El resultado futuro no se puede anticipar.
