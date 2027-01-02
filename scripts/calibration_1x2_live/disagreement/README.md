# Discrepancia en 1X2

[Registro del estudio](../../../docs/tfg/registro/2027-01-02-origen-discrepancia-1x2.md) · [Protocolo](PROTOCOL.md) · [Salida original](results.json)

Reutiliza la [preparación de la muestra](../README.md) y el mismo entorno. Fijar los registros en la revisión 0719761 de esta rama. Se usó el log completo de alineaciones de esa revisión y el extracto 1X2 del estudio inicial. El filtro ignora filas de otros mercados. Las cifras se expresan como proporciones en el JSON.

```bash
git show 0719761:data/processed/logs/predictions_log.csv > /tmp/first-1x2.csv
git show 0719761:data/processed/logs/lineup_pass_log.csv > /tmp/xi-1x2.csv
python -m unittest discover -s scripts/calibration_1x2_live/disagreement -v
python scripts/calibration_1x2_live/disagreement/explain.py --fd /ruta/football_data --log /tmp/first-1x2.csv --xi /tmp/xi-1x2.csv
```

El programa comprueba los 324 partidos y el estrato de 90 con 40 aciertos. Es una reconstrucción de un corte cerrado. El campo close siempre corresponde a B365C. Para las selecciones alternativas, reference muestra el vector que se empleó para delimitar el grupo. El campo ci de cada grupo mide incertidumbre del error frente al resultado. contrast_ci pertenece a la diferencia entre componentes. No se combinan ambos intervalos.
