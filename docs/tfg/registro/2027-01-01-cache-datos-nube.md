# La nube perdió su copia de los datos

- **Fecha:** 2027-01-01
- **Tipo:** defecto
- **Capítulo de la memoria:** 7 (operación)
- **Veredicto:** corregido

## Qué pasaba

La ejecución diaria guarda sus datos en la caché de GitHub y los recupera al día siguiente. El
28 de diciembre no los encontró y lo reconstruyó todo: tardó 2 h 4 min en vez de unos 12
minutos. Terminó en verde y sin avisar.

GitHub da 10 GB por repositorio y, al llenarse, borra lo que lleva más tiempo sin usarse. Las
pruebas automáticas guardaban capas de Docker en cada cambio:

| Qué ocupa la caché (1 de enero) | Tamaño |
|---|---:|
| Capas de Docker de las pruebas | 9,1 GB |
| Datos de la ejecución diaria (10 copias) | 1,1 GB |
| Dependencias de Python y Node | 0,5 GB |

La noche del 27 al 28 se fusionaron varios cambios seguidos. Que esa fuera la causa se deduce del
tamaño y de las fechas; GitHub no dice qué borra ni por qué.

## Qué se ha cambiado

- Las pruebas ya no guardan capas de Docker.
- La ejecución diaria avisa cuando empieza sin datos.

## Comprobación

- **No se perdió ningún pronóstico:** el 28 se publicó, con la misma huella de modelo que
  el 27 (`d46376cdd395`).
- **Ese día fallaron cinco pasos opcionales más que de costumbre**, entre ellos el xG de texto y
  los ratings. El 1 de enero ya solo fallaban los dos habituales.
- **Quitar la caché de Docker no alarga las pruebas:** sin ella tardaron 60 y 66 segundos en los
  cambios #71 y #74; con ella iban de 57 a 208.

## Qué quedó fuera

- Las capas ya guardadas no se borran a mano. GitHub las retira al cabo de 7 días sin uso.
