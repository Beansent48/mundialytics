# Auditoría de la web: camino del usuario y accesibilidad

- **Fecha:** 2026-12-27
- **Tipo:** auditoría y corrección
- **Commits:** `a175c31`
- **Capítulo de la memoria:** 6 (plataforma web) y anexo de defectos
- **Veredicto:** verificado en local

## Contexto

La web creció por piezas (cuentas, SquadLab, pronósticos, logros) y nadie la había recorrido
entera como un usuario nuevo ni había medido su accesibilidad.

## Hipótesis u objetivo

Que una persona pueda registrarse, jugar y ver lo que ha ganado sin callejones sin salida, con
ratón, teclado o lector de pantalla, y que las comprobaciones automáticas de las WCAG 2.2
(niveles A y AA) salgan limpias.

## Datos y diseño

- **Medida:** axe-core sobre Edge, en 23 direcciones y cuatro configuraciones (1280 px oscuro,
  375 px claro, 1280 px claro y 320 px oscuro; dos con sesión y dos sin ella). Son 92
  mediciones, con la API real. Se mira también si la página se desborda, si tiene un solo
  título principal y si hay errores en la consola.
- **Estados del juego:** draft abierto, ficha de carta, alineación, partido y tabla final, en
  español a 375 px y en inglés a 1280 px.
- **Camino:** un guion abre una invitación a un duelo sin sesión, se registra con la red cortada
  y luego con ella, vuelve a la sala, entra al perfil y provoca un error del servidor.

Código: `web/components/ui/tabs.tsx`, `web/components/ui/table-scroll.tsx`,
`web/lib/after-sign-in.ts`, `web/lib/auth-attempt.ts`, `web/lib/stage.ts` y el perfil.

## Resultado

| Comprobación | Antes | Después |
|---|---|---|
| Mediciones con contraste insuficiente | 92 de 92 | 0 |
| Mediciones con navegación sin nombre propio | 92 de 92 | 0 |
| Tablas a las que no llega el teclado | 8 mediciones | 0 |
| Paradas invisibles del tabulador en el menú cerrado | 8 | 0 |

En los estados del juego queda un aviso de tamaño en el móvil: el botón de la ficha mide 24 px, pero la
cabecera fija tapa parte de él al desplazar la página.

Tests de la web: 59 pasados, 0 saltados, con PGlite en lugar de Postgres y un doble de la API de
modelos. Cuatro son nuevos.

## Qué quedó fuera

- Una comprobación automática no equivale a cumplir las WCAG: solo detecta una parte de los
  criterios. No se ha probado con un lector de pantalla real ni con personas.
- El duelo entre dos cuentas no se volvió a jugar; solo se comprobó la invitación.
- El color de los gráficos de análisis no se ha revisado para daltonismo.
- La XP de ligas ya jugadas entre el 2.º y el 6.º puesto no se recalcula.
- La pila de Docker, que estaba apagada. La suite de Python no se repitió: no cambia nada de Python.

## Trampas encontradas

- El motor nombra los puestos de liga de una forma y la web esperaba otra. Un valor por defecto
  («si no lo conozco, 50 XP») escondió el fallo. Un test fija ahora los nombres del motor.
- axe no ve lo que no se lee: los huecos blancos sobre blanco y el botón encima del nombre solo
  aparecieron al mirar las capturas.
- Con las animaciones reducidas, `visibility` cambia un instante más tarde, y un elemento todavía
  oculto no puede recibir el foco.
