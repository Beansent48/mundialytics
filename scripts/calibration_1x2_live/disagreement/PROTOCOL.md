# Protocolo complementario · 2 de enero de 2027

Se conoce el exceso de 8,49 pp en los 90 partidos de los 324 originales. Análisis exploratorio con la misma muestra de noviembre y diciembre, sin modificar la prueba prospectiva de enero a marzo ni buscar umbrales nuevos. Mantener la clase del primer pronóstico y definir discrepancia como antes (al menos 3 pp por encima del cierre normalizado).

## Descomposición

Para cada partido con vector B365 inicial completo comparar P (motor), A (referencia B365 sin C), C (cierre B365C) e Y (indicador de acierto). Normalizar cada vector de mercado por la suma de las inversas. Medir P − Y como (P − A) + (A − C) + (C − Y). La primera publicación B365 no tiene sello de hora individual. No asumir simultaneidad con P ni atribuir causalidad a los sumandos.

Hipótesis principal de esta ampliación. El movimiento entre referencias supera la mitad de la distancia entre motor y cierre. Contrastar la media de (A − C) − (P − A). Exigir signo positivo en ambos meses, al menos 50 partidos comparables y límite inferior del 95 % positivo. Si el signo es negativo en ambos meses y el límite superior negativo, predomina la distancia ya presente en A. En otro caso, resultado inconcluso. Intervalos pareados por semanas ISO del mismo modo que en el estudio inicial, 5000 réplicas, semilla 20270102.

## Controles descriptivos

- Repetir la selección con A y, por separado, con el cierre medio AvgC. Publicar tamaños, coincidencias y sesgos. Mostrar el grupo simétrico a la baja y el central para comprobar el efecto de condicionar por discrepancia.
- Dentro del grupo original, distinguir favorito compartido o distinto, local o visitante, antelación inferior a siete días o al menos siete y exclusión sucesiva de cada liga. Mostrar empates si aparecen.
- Contrastar el cambio al repaso con alineaciones en la intersección exacta de equipos, inicio y predicción válida anterior al partido. Mantener fija la clase inicial. Una muestra menor de 30 emparejamientos se considera descriptiva insuficiente. No interpretar cambios como efectos aislados de las bajas.
- Registrar también resultados nulos. Sin ajustes del motor ni nueva selección de modelos.
