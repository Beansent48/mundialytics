# Bibliografía comprobada

Material para la memoria, no redacción. Son 33 referencias, también en [referencias.bib](referencias.bib)
para Zotero, Mendeley o LaTeX. Van en el mismo estilo que tu entrega inicial; si la normativa pide
otro, el gestor lo cambia solo.

**Qué está comprobado.** El 2 de enero de 2027 se comprobó que cada una existe, con su título, autores,
año y revista: 30 en Crossref, el registro oficial de DOI, y tres en la página de su editor.

**Qué no.** No se han leído los artículos. La línea «para qué» dice dónde encajan, no lo que
concluyen: **lee al menos el resumen antes de citar cada uno.**

Las cinco de tu entrega inicial son correctas y están incluidas.

## Dos avisos para la defensa

1. **El RPS está discutido.** Constantinou y Fenton lo defienden para el fútbol y Wheatcroft argumenta
   en contra, a favor de la puntuación logarítmica. Cita los dos. Tienes buena respuesta: el
   proyecto da siempre RPS y *log loss*.
2. **«Nunca validación cruzada» es demasiado rotundo.** Bergmeir, Hyndman y Koo muestran casos de series
   temporales en los que es válida. Lo defendible es que aquí se evalúa como se usa el
   sistema: con el pasado para pronosticar el futuro.

## Por capítulo

### 3.1 Modelos de goles

- Maher, M. J. (1982). Modelling association football scores. *Statistica Neerlandica*, 36(3), 109-118. <https://doi.org/10.1111/j.1467-9574.1982.tb00782.x>
  **Para qué:** Primer modelo de Poisson con ataque y defensa por equipo; es la base del motor.
- Dixon, M. J. y Coles, S. G. (1997). Modelling Association Football Scores and Inefficiencies in the Football Betting Market. *Journal of the Royal Statistical Society: Series C*, 46(2), 265-280. <https://doi.org/10.1111/1467-9876.00065>
  **Para qué:** La corrección de marcadores bajos que usa el motor. También propone dar más peso a lo reciente, cosa que el motor desplegado **no** hace.
- Karlis, D. y Ntzoufras, I. (2003). Analysis of sports data by using bivariate Poisson models. *Journal of the Royal Statistical Society: Series D*, 52(3), 381-393. <https://doi.org/10.1111/1467-9884.00366>
  **Para qué:** El Poisson bivariante que se probó y se rechazó.
- Rue, H. y Salvesen, O. (2000). Prediction and Retrospective Analysis of Soccer Matches in a League. *Journal of the Royal Statistical Society: Series D*, 49(3), 399-418. <https://doi.org/10.1111/1467-9884.00243>
  **Para qué:** Fuerza de los equipos que cambia con el tiempo; antecedente de O5-B.
- Crowder, M., Dixon, M., Ledford, A. y Robinson, M. (2002). Dynamic modelling and prediction of English Football League matches for betting. *Journal of the Royal Statistical Society: Series D*, 51(2), 157-168. <https://doi.org/10.1111/1467-9884.00308>
  **Para qué:** Otra versión dinámica, pensada para que el cálculo sea manejable.
- Koopman, S. J. y Lit, R. (2015). A Dynamic Bivariate Poisson Model for Analysing and Forecasting Match Results in the English Premier League. *Journal of the Royal Statistical Society: Series A*, 178(1), 167-186. <https://doi.org/10.1111/rssa.12042>
  **Para qué:** La referencia más cercana a O5-B: Poisson dinámico en la Premier.
- Baboota, R. y Kaur, H. (2019). Predictive analysis and modelling football results using machine learning approach for English Premier League. *International Journal of Forecasting*, 35(2), 741-755. <https://doi.org/10.1016/j.ijforecast.2018.01.003>
  **Para qué:** Aprendizaje automático con variables de partido; contraste para los árboles rechazados.

### 3.2 Fuerza de los equipos

- Hvattum, L. M. y Arntzen, H. (2010). Using ELO ratings for match result prediction in association football. *International Journal of Forecasting*, 26(3), 460-470. <https://doi.org/10.1016/j.ijforecast.2009.10.002>
  **Para qué:** Elo para pronosticar resultados, comparado con las cuotas.
- Peeters, T. (2018). Testing the Wisdom of Crowds in the field: Transfermarkt valuations and international soccer results. *International Journal of Forecasting*, 34(1), 17-29. <https://doi.org/10.1016/j.ijforecast.2017.08.002>
  **Para qué:** Los valores de Transfermarkt como pronóstico; respalda el valor de plantilla.

### 3.3 Goles esperados

- Rathke, A. (2017). An examination of expected goals and shot efficiency in soccer. *Journal of Human Sport and Exercise*, 12(Proc2). <https://doi.org/10.14198/jhse.2017.12.Proc2.05>
  **Para qué:** Qué son los goles esperados y de qué dependen.

### 3.4 Bet365 como referencia

- Forrest, D., Goddard, J. y Simmons, R. (2005). Odds-setters as forecasters: The case of English football. *International Journal of Forecasting*, 21(3), 551-564. <https://doi.org/10.1016/j.ijforecast.2005.03.003>
  **Para qué:** Las casas de apuestas como pronosticadores en el fútbol inglés.
- Štrumbelj, E. (2014). On determining probability forecasts from betting odds. *International Journal of Forecasting*, 30(4), 934-943. <https://doi.org/10.1016/j.ijforecast.2014.02.008>
  **Para qué:** Cómo pasar de cuotas a probabilidades.

### 3.5 y 4.1 Cómo se evalúa

- Epstein, E. S. (1969). A Scoring System for Probability Forecasts of Ranked Categories. *Journal of Applied Meteorology*, 8(6), 985-987. <https://doi.org/10.1175/1520-0450(1969)008%3C0985:ASSFPF%3E2.0.CO;2>
  **Para qué:** Origen del RPS.
- Murphy, A. H. (1971). A Note on the Ranked Probability Score. *Journal of Applied Meteorology*, 10(1), 155-156. <https://doi.org/10.1175/1520-0450(1971)010%3C0155:ANOTRP%3E2.0.CO;2>
  **Para qué:** La forma del RPS que se usa hoy.
- Constantinou, A. C. y Fenton, N. E. (2012). Solving the Problem of Inadequate Scoring Rules for Assessing Probabilistic Football Forecast Models. *Journal of Quantitative Analysis in Sports*, 8(1). <https://doi.org/10.1515/1559-0410.1418>
  **Para qué:** Defiende el RPS para el fútbol.
- Wheatcroft, E. (2021). Evaluating probabilistic forecasts of football matches: the case against the ranked probability score. *Journal of Quantitative Analysis in Sports*, 17(4), 273-287. <https://doi.org/10.1515/jqas-2019-0089>
  **Para qué:** **Lo critica.** Ver el aviso 1.
- Gneiting, T. y Raftery, A. E. (2007). Strictly Proper Scoring Rules, Prediction, and Estimation. *Journal of the American Statistical Association*, 102(477), 359-378. <https://doi.org/10.1198/016214506000001437>
  **Para qué:** Qué hace que una medida premie la probabilidad honesta.
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review*, 78(1), 1-3. <https://doi.org/10.1175/1520-0493(1950)078%3C0001:VOFEIT%3E2.0.CO;2>
  **Para qué:** El índice de Brier, usado en los pronósticos de liga.
- Niculescu-Mizil, A. y Caruana, R. (2005). Predicting good probabilities with supervised learning. *Proceedings of the 22nd International Conference on Machine Learning*, 625-632. <https://doi.org/10.1145/1102351.1102430>
  **Para qué:** Calibrar probabilidades, con el método de Platt que usa la capa de eventos.
- Guo, C., Pleiss, G., Sun, Y. y Weinberger, K. Q. (2017). On Calibration of Modern Neural Networks. *Proceedings of the 34th International Conference on Machine Learning*, 70, 1321-1330. <https://proceedings.mlr.press/v70/guo17a.html>
  **Para qué:** Error esperado de calibración y diagramas de fiabilidad.
- Efron, B. (1979). Bootstrap Methods: Another Look at the Jackknife. *The Annals of Statistics*, 7(1), 1-26. <https://doi.org/10.1214/aos/1176344552>
  **Para qué:** El remuestreo con el que se calculan muchos intervalos.

### 4.2 y 4.7 Validación y fugas

- Tashman, L. J. (2000). Out-of-sample tests of forecasting accuracy: an analysis and review. *International Journal of Forecasting*, 16(4), 437-450. <https://doi.org/10.1016/S0169-2070(00)00065-0>
  **Para qué:** Por qué evaluar fuera de muestra y con origen móvil.
- Bergmeir, C. y Benítez, J. M. (2012). On the use of cross-validation for time series predictor evaluation. *Information Sciences*, 191, 192-213. <https://doi.org/10.1016/j.ins.2011.12.028>
  **Para qué:** Validación cruzada en series temporales. Ver el aviso 2.
- Bergmeir, C., Hyndman, R. J. y Koo, B. (2018). A note on the validity of cross-validation for evaluating autoregressive time series prediction. *Computational Statistics & Data Analysis*, 120, 70-83. <https://doi.org/10.1016/j.csda.2017.11.003>
  **Para qué:** Cuándo sí es válida. Ver el aviso 2.
- Kaufman, S., Rosset, S., Perlich, C. y Stitelman, O. (2012). Leakage in data mining: Formulation, detection, and avoidance. *ACM Transactions on Knowledge Discovery from Data*, 6(4), 1-21. <https://doi.org/10.1145/2382577.2382579>
  **Para qué:** Qué es una fuga de datos y cómo evitarla.
- Kapoor, S. y Narayanan, A. (2023). Leakage and the reproducibility crisis in machine-learning-based science. *Patterns*, 4(9), 100804. <https://doi.org/10.1016/j.patter.2023.100804>
  **Para qué:** Cuánto daño hacen las fugas en la ciencia publicada; encaja con las que cazaste en el proyecto.

### 4.4 Pre-registro

- Nosek, B. A., Ebersole, C. R., DeHaven, A. C. y Mellor, D. T. (2018). The preregistration revolution. *Proceedings of the National Academy of Sciences*, 115(11), 2600-2606. <https://doi.org/10.1073/pnas.1708274114>
  **Para qué:** Por qué fijar la hipótesis y el criterio antes de mirar.

### 3.6, 6 y 7 Sistemas en producción

- Sculley, D., Holt, G., Golovin, D., Davydov, E., Phillips, T., Ebner, D., Chaudhary, V., Young, M., Crespo, J. F. y Dennison, D. (2015). Hidden Technical Debt in Machine Learning Systems. *Advances in Neural Information Processing Systems*, 28. <https://proceedings.neurips.cc/paper/2015/hash/86df7dcfd896fcaf2674f757a2463eba-Abstract.html>
  **Para qué:** La deuda técnica de los sistemas con aprendizaje automático; sostiene la tesis del capítulo 6.
- Breck, E., Cai, S., Nielsen, E., Salib, M. y Sculley, D. (2017). The ML test score: A rubric for ML production readiness and technical debt reduction. *2017 IEEE International Conference on Big Data*, 1123-1132. <https://doi.org/10.1109/BigData.2017.8258038>
  **Para qué:** Lista de comprobación para saber si un sistema está listo para producción.
- Kreuzberger, D., Kühl, N. y Hirschl, S. (2023). Machine Learning Operations (MLOps): Overview, Definition, and Architecture. *IEEE Access*, 11, 31866-31879. <https://doi.org/10.1109/ACCESS.2023.3262138>
  **Para qué:** Qué es MLOps y qué piezas tiene.
- Gama, J., Žliobaitė, I., Bifet, A., Pechenizkiy, M. y Bouchachia, A. (2014). A survey on concept drift adaptation. *ACM Computing Surveys*, 46(4), 1-37. <https://doi.org/10.1145/2523813>
  **Para qué:** La deriva: qué es, cómo se detecta y cómo se responde.

### 9 y 5 Otros

- Buraimo, B., Forrest, D. y Simmons, R. (2010). The 12th Man?: Refereeing Bias in English and German Soccer. *Journal of the Royal Statistical Society: Series A*, 173(2), 431-449. <https://doi.org/10.1111/j.1467-985X.2009.00604.x>
  **Para qué:** Sesgo arbitral; contexto para el experimento del árbitro.
- Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., Blondel, M., Prettenhofer, P., Weiss, R., Dubourg, V., Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M., Perrot, M. y Duchesnay, É. (2011). Scikit-learn: Machine Learning in Python. *Journal of Machine Learning Research*, 12. <https://jmlr.org/papers/v12/pedregosa11a.html>
  **Para qué:** Cita de la librería scikit-learn.

## Lo que falta

- **Platt (1999)**, el origen de la calibración de Platt. Es un capítulo de libro sin DOI y no se ha podido
  comprobar. Búscalo en la biblioteca o cita a Niculescu-Mizil y Caruana.
- **Binomial negativa**, la distribución de los pronósticos de eventos. Basta con un manual de
  estadística de tu asignatura.
- **Los datos.** Cita también cada fuente, con su fecha de consulta ([anexo B](anexos/B-fuentes.md)).
