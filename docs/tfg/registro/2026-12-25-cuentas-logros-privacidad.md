# Cuentas: dependencias vulnerables, logros falseables y texto de privacidad falso

- **Fecha:** 2026-12-25
- **Tipo:** corrección
- **Commits:** `92b013f`
- **Capítulo de la memoria:** 5
- **Veredicto:** verificado en local, sin desplegar

## Contexto

Una revisión de la capa de cuentas, hecha leyendo el código, encontró defectos
que ningún test cubría y que ninguna alarma señalaba.

## Criterio de éxito

Sin umbral pre-registrado: es una corrección, no un experimento. Se exige que
los tests de cuentas pasen contra un servidor y una base reales, incluidos los
casos nuevos.

## Defectos y por qué no saltó ninguna alarma

| Defecto | Corrección | Por qué no se veía |
|---|---|---|
| Media, tipo y liga de cada carta venían del navegador | se leen del catálogo por identificador | el partido sí se jugaba en el servidor, y el comentario del código afirmaba que nada dependía del cliente |
| Dos envíos simultáneos de una partida podían puntuar dos veces | decide la propia escritura en base de datos | el test repetía el envío en serie, no a la vez |
| En una base nueva no se podía conceder ningún logro | el catálogo se carga solo | el error se capturaba y la partida se guardaba sin XP |
| «10 partidas» se concedía en la novena | la partida recién acabada ya no se cuenta dos veces | el logro llegaba, solo que antes |
| El texto de privacidad negaba guardar IP y navegador, y las copias de seguridad | la sesión ya no los guarda y el texto describe lo que hay | un texto no se ejecuta |
| Next.js y Better Auth con avisos de seguridad | actualizados | la CI no ejecuta `npm audit` |

## Resultado

- `npm audit`: de 10 avisos (1 crítico, 4 altos) a 4 moderados, solo en una
  herramienta de desarrollo.
- Tests de cuentas: 18 de 18, más el de borrado en cascada, contra el build de
  producción.
- Migraciones `0000` a `0005` aplicadas desde cero.

## Límites

- La base de la prueba fue PGlite (Postgres embebido), no el contenedor del
  proyecto: Docker estaba apagado.
- No se comprobó qué avisos de Next.js eran explotables aquí.
- El servidor no comprueba que las cartas de un draft salieran de su reparto. No
  da ventaja, porque el modo sandbox deja elegir libremente y puntúa igual.
- Siguen pendientes la recuperación de contraseña y el envío real de correo.
