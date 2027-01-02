# Señal incremental del primer 1X2

[Protocolo previo](PROTOCOL.md) · [Métricas completas](results.json) · [Ficha de la memoria](../../../docs/tfg/registro/2027-01-02-senal-incremental-1x2.md)

Ejecutar desde la raíz con Python 3.12.16 y NumPy 2.3.5. Se usan las mismas [cinco tablas de liga y el mismo registro inicial](../README.md) que en la medición base. Comprobar antes los SHA-256 de `files` en [el resultado base](../results.json). Las tablas de temporada 2026/27 cambian con el tiempo. Los registros de alineaciones se leen en la versión pública dc38c39. El fichero de jugadores tiene el identificador de objeto ab462a2ea369e9e669efab0e96a802eb0c7a7498. La ejecución por bloques conservó las filas de titulares y el encabezado. El programa admite también el registro entero y filtra internamente.

```bash
set -eu
dir=scripts/calibration_1x2_live/incremental
tmp=$(mktemp -d)
git show e81d7b4:data/processed/logs/predictions_log.csv > "$tmp/log.csv"
git show dc38c39:data/processed/logs/lineup_pass_log.csv > "$tmp/xi.csv"
git show dc38c39:data/processed/logs/lineup_pass_players_log.csv > "$tmp/players.csv"
python -m unittest discover -s "$dir" -v
python "$dir/study.py" --fd /ruta/football_data --log "$tmp/log.csv" \
  --xi "$tmp/xi.csv" --players "$tmp/players.csv" > "$tmp/nuevo.json"
diff -u "$dir/results.json" "$tmp/nuevo.json"
```

## Lectura

- `initial`, `closing` y `avg` comparan el vector normalizado correspondiente con la misma mezcla fija. RPS es el promedio de los dos errores cuadráticos acumulados en orden 1, X, 2. Una delta negativa favorece la mezcla. Para peso w, la diferencia media exacta de RPS es w × slope + w² × curvature. No se optimiza el peso.
- `error` es probabilidad del favorito original menos su acierto. `gap` resta la probabilidad de esa misma clase en la referencia inicial. `revision` compara la clase original tras recibir el once con la primera estimación. `rps_change` compara los dos vectores completos. Las probabilidades están en escala 0–1.
- `yes` cumple la condición relativa al rival. `no` incluye empates del indicador. `difference` resta las medias de ambos grupos en el orden sí menos no. Se usa el error para xG, dificultad y carga, y la revisión para bajas y rotación. Si falta un grupo, la diferencia queda sin calcular.
- Los bloques son semanas ISO del encuentro. El contraste omite réplicas sin alguno de los grupos e indica cuántas retiene. El cambio entre meses y la poca cantidad de semanas impiden interpretar el intervalo como prueba concluyente.
- Solo se leen datos locales. El script exige 324 encuentros y 157 en noviembre. Las fechas posteriores al 31 de diciembre quedan fuera del análisis y de los historiales. No se escriben parámetros ni predicciones.
