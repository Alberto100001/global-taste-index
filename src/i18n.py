"""Textos en español e inglés.

Una sola fuente para todo lo que se muestra. La regla que hace que esto no se
pudra: **ninguna cadena visible se escribe fuera de este archivo**. En el
proyecto anterior se filtraron cuatro textos en castellano al modo inglés
(géneros de TMDB, claves del ETL, una nota del manifest y una categoría dentro
del JSON que se le mandaba al modelo), y cada uno apareció en un lugar
distinto. Los tests verifican que no haya claves sin traducir ni claves
idénticas entre idiomas.
"""
from __future__ import annotations

IDIOMAS = {"es": "Español", "en": "English"}

TEXTOS: dict[str, dict[str, str]] = {
    "es": {
        # --- Marca y encabezado ---
        "app_titulo": "Índice de Gusto Global",
        "app_subtitulo": "Qué mira cada país en Netflix, y cuánto se parece al resto del mundo",
        "draft": "DRAFT",
        "meta_periodo": "Período",
        "meta_paises": "Países",
        "meta_semanas": "Semanas",
        "meta_datos_al": "Datos al",
        "meta_cierre_semana": "cierre de semana",
        "meta_fuente": "Fuente",

        # --- Barra lateral ---
        "idioma": "Idioma",
        "modo_oscuro": "Modo oscuro",
        "filtros": "Filtros",
        "actualizar": "Actualizar datos",
        "actualizando": "Actualizando…",
        "f_periodo": "Semanas",
        "f_categoria": "Tipo de contenido",
        "f_paises": "Países",
        "ajustes": "Ajustes",
        "sello_borrador": "Borrador",
        "franja_inicio": "Volver al inicio",
        "franja_otro": "Otro proyecto:",
        "franja_cocina": "¿Qué cocino?",
        "barra_periodo": "Período",
        "barra_contenido": "Contenido",
        "barra_mercados": "Mercados",
        "cat_ambos": "Películas y series",
        "cat_solo_films": "Sólo películas",
        "cat_solo_tv": "Sólo series",
        "grupo_hispano": "Habla hispana",
        "grupo_asia": "Asia-Pacífico",
        "f_paises_agregar": "Agregar un país…",
        "banda_frase": "Esta semana el mundo vio lo mismo: «{titulo}» entró al Top 10 de {paises} de los {total} países con datos, el {pct} del mapa.",
        "f_paises_todos": "Todos",
        "ver_presentacion": "Presentación",
        "expl_eje": "En qué porcentaje de los países del mundo entró ese título",
        "expl_promedio": "promedio ponderado: {pct}%",
        "lam_expl_rotulo": "Cómo se lee este índice",
        "lam_expl_titular": "{n} de los 10 títulos que {pais} puso en su Top 10 casi no existen fuera de {pais}.",
        "lam_expl_pie": "<b>Así se calcula.</b> De cada título del Top 10 de un país preguntamos en qué porcentaje de los países del mundo entró. Se promedian esos porcentajes, pesando más los primeros puestos. <b>El índice es lo que falta para llegar al 100%.</b> Un país que ve exactamente lo que ve el mundo da 0; uno cuyo Top 10 no aparece en ningún otro lado da 1. Aquí: 100% − {prom} = <b>{indice}</b>.",
        "lam_expl_pie_corto": "<b>Así se calcula.</b> De cada título del Top 10 preguntamos en qué porcentaje de los países del mundo entró; se promedian pesando más los primeros puestos, y el índice es lo que falta para llegar al 100%. Aquí: 100% − {prom} = <b>{indice}</b>.",
        "ficha_rinde": "lo que rinde aquí",
        "ficha_no_rinde": "lo que no",
        "lam_expl_alcance": " Ojo con el alcance: esto es <b>una semana y sólo películas</b>, porque un Top 10 es una lista semanal. El índice que usa el resto de la presentación promedia las {semanas} semanas y las dos categorías, y para {pais} da <b>{panel}</b>.",
        "lam_6_limite": "<b>Y lo que este dato no contesta.</b> Aquí no hay dinero: el Top 10 no publica ingresos ni costos, así que \"necesita catálogo propio\" es una dirección, no un presupuesto. Cuánto cuesta ese catálogo y cuánto rinde son preguntas para los números de la casa, no para esta fuente.",
        "portada_tapas": "lo más visto de la semana",
        # --- La portada ------------------------------------------------
        "esc_cero": "0 · ve lo mismo que el mundo",
        "esc_uno": "1 · no comparte nada",
        "esc_promedio": "Promedio mundial",
        "esc_latam": "LATAM",
        "esc_lectura": "Los <b>{n} países de LATAM</b> caen todos en una franja "
                       "angosta y <b>por debajo del promedio mundial</b> "
                       "({latam} contra {prom}): la región mira, en buena "
                       "medida, lo que mira el resto del planeta. Argentina "
                       "queda en el puesto {puesto} de {total}.",
        "esc_lectura_repartida": "Los <b>{n} países de LATAM</b> caen en una "
                       "franja angosta, alrededor de {latam}, con el promedio "
                       "mundial en {prom}. Argentina queda en el puesto "
                       "{puesto} de {total}.",
        "inicio_mapa_tit": "Dónde pasa",
        "inicio_mapa": "El mismo índice, país por país. Cuanto más <b>intenso</b> "
                       "el violeta, más propio es el gusto. Los mercados "
                       "que no se ven a esta escala van como un punto.",
        "inicio_mapa_pie": "Pasa el mouse o toca un país para ver su índice. "
                           "En gris, donde Netflix no publica un Top 10.",
        "mapa_menos": "Como el mundo",
        "mapa_mas": "Más propio",
        "mapa_sin_dato": "Sin semanas suficientes",
        "mapa_hover": "Gusto propio",
        "ambito_mundo": "todos los países con datos",
        "ambito_seleccion": "los países que elegiste",
        "lam_1_alcance": " El gráfico cuenta <b>{n} países</b>: {ambito}.",
        "lam_expl_por_que": " <b>¿Por qué {pais} y no {mercado}?</b> Porque el "
                            "concepto se ve mejor en el caso extremo: {pais} "
                            "es el país de gusto más propio del mundo. "
                            "{mercado} está en {suyo} — la misma cuenta, con "
                            "un resultado mucho más parejo.",
        "lam_3_formula": " <b>Lo esperable</b> sale de repartir parejo: si un "
                         "título funcionara igual en todos lados, de sus "
                         "semanas globales le tocarían a este mercado las que "
                         "dan dividiendo por la cantidad de países con datos. "
                         "La afinidad es cuántas veces se superó ese reparto. "
                         "Es una convención, no una ley: el Top 10 no publica "
                         "volumen por país, así que no se puede ponderar por "
                         "tamaño de mercado.",
        "ficha_paises_top": "países lo tuvieron en su Top 10",
        "lam_0_que_son": "Los seis títulos más vistos de la última semana, "
                         "ordenados por cuántos de los {total} países "
                         "los pusieron en su Top 10.",
        # --- La vista del modelo ---------------------------------------
        "mod_sin_modelo": "Todavía no hay modelo entrenado. Corre "
                          "<code>python -m src.modelo</code>.",
        "mod_rotulo": "El modelo, por dentro",
        "mod_titulo": "¿Sigue la semana que viene?",
        "mod_bajada": "Un título que hoy está en el Top 10 de un país, "
                      "¿sigue estando el martes que viene? El modelo "
                      "contesta con una probabilidad, y aquí está todo lo "
                      "que hace falta para discutirla.",
        "mod_ahora_tit": "Lo que dice para {pais} esta semana",
        "mod_ahora": "Es la predicción que todavía no se puede puntuar: "
                     "Netflix publica el martes y sólo entonces se sabe. "
                     "<b>Verde</b>, 80% o más; <b>rojo</b>, menos de 40%.",
        "mod_col_prob": "Probabilidad de seguir",
        "mod_cuanto_tit": "Cuánto acierta",
        "mod_cuanto": "Todo lo que sigue está medido <b>fuera de tiempo</b>: "
                      "el modelo se entrenó con los datos hasta {desde} y se "
                      "evaluó sobre las {semanas} semanas siguientes, "
                      "{casos} casos que nunca vio. Partir la serie al azar "
                      "habría dejado futuro en el entrenamiento e inflado "
                      "todos estos números.",
        "mod_accuracy": "Aciertos",
        "mod_contra_tonto": "modelo tonto: {v}",
        "mod_contra_azar": "azar: 0,5",
        "mod_pseudo": "Pseudo-R² McFadden",
        "mod_pseudo_nota": "0,2–0,4 es buen ajuste",
        "mod_no_r2": "<b>Por qué no hay R².</b> Esto es clasificación "
                     "binaria, no regresión: el R² no está definido. Sus "
                     "equivalentes son el pseudo-R² de McFadden y el Brier "
                     "score, que están arriba. Y la cifra de aciertos va "
                     "siempre con el modelo tonto al lado, porque con una "
                     "tasa base de casi 60% decir siempre «sigue» ya acierta "
                     "eso sin saber nada.",
        "mod_precision": "Precisión",
        "mod_recall": "Sensibilidad",
        "mod_auc_entrena": "AUC en entrenamiento",
        "mod_sobreajuste": "la brecha mide el sobreajuste",
        "mod_cal_tit": "¿Le creemos las probabilidades?",
        "mod_cal": "Un modelo puede acertar mucho y mentir en el número. "
                   "Esto compara lo que dijo con lo que pasó: la diagonal "
                   "es la calibración perfecta y el tamaño del punto es "
                   "cuántos casos hay en ese tramo.",
        "mod_cal_honesto": "<b>Aquí falla.</b> Entre 50% y 80% el modelo "
                           "queda <b>sobreconfiado</b>: dice 75% y pasa 68%. "
                           "Para ordenar títulos sirve igual, pero si se "
                           "usara la probabilidad como número —para "
                           "presupuestar, por ejemplo— habría que "
                           "recalibrarla antes.",
        "mod_sem_tit": "Semana por semana",
        "mod_sem": "Un promedio esconde las semanas malas, que son las que "
                   "conviene mirar. La línea punteada es el modelo tonto de "
                   "cada semana: la distancia entre las dos es lo que el "
                   "modelo aporta de verdad.",
        "mod_coef_tit": "El modelo por dentro",
        "mod_coef": "Las variables están estandarizadas, así que el "
                    "coeficiente se lee como el efecto de moverse un desvío "
                    "estándar. El signo importa más que el tamaño.",
        "mod_col_var": "Variable",
        "mod_col_coef": "Coef.",
        "mod_col_error": "Error est.",
        "mod_coef_lectura": "<b>Cómo se lee.</b> El puesto manda, y en "
                            "contra: cuanto más abajo, menos chances. Pero "
                            "el hallazgo está en la antigüedad: <b>a igual "
                            "puesto, un título veterano aguanta mucho más "
                            "que uno nuevo</b>. En el dato crudo eso no se "
                            "ve, porque los títulos viejos están en puestos "
                            "peores y los dos efectos se cancelan.",
        "mod_metodo": "<b>Método.</b> Regresión logística ajustada por "
                      "IRLS en numpy, sin scikit-learn: arrastra scipy "
                      "(~100 MB) y además no devuelve errores estándar, así "
                      "que no daría p-valores. Los de aquí salen de la "
                      "inversa del Hessiano en el óptimo, que es la matriz "
                      "de covarianzas de los coeficientes.",
        "var_(constante)": "(constante)",
        "var_constante": "(constante)",
        "var_puesto": "Puesto de esta semana",
        "var_delta_puesto": "Cuánto subió o bajó",
        "var_semanas_en_top10": "Semanas en el Top 10",
        "var_paises": "Países donde está hoy",
        "var_es_serie": "Es serie",
        "var_es_nuevo": "Entró esta semana",
        "cat_films_corto": "Película",
        "cat_tv_corto": "Serie",
        "col_titulo": "Título",
        "cal_dijo": "El modelo dijo",
        "cal_paso": "Pasó",
        "cal_casos": "casos",
        "cal_eje_x": "Probabilidad que dijo el modelo",
        "cal_eje_y": "Qué pasó en realidad",
        "acc_modelo": "El modelo",
        "acc_tonto": "Modelo tonto",
        "ver_modelo": "El modelo",
        # --- La trivia ---------------------------------------------------
        "triv_rotulo": "Doce preguntas",
        "triv_titulo": "¿Qué tan bien conoces el gusto global?",
        "triv_bajada": "Las respuestas salen del dato de esta semana, no de "
                       "un guión. Al final de cada una está el número real y "
                       "dónde vive dentro del tablero.",
        "triv_empezar": "Empezar",
        "triv_otra_vez": "Otras doce",
        "triv_siguiente": "Siguiente",
        "triv_ver_resultado": "Ver el resultado",
        "triv_progreso": "{n} de {total}",
        "triv_racha": "Racha ×{n}",
        "triv_bien": "Correcto",
        "triv_mal": "No",
        "triv_donde": "Dónde vive este dato",
        "triv_ir_tablero": "Verlo en el tablero →",
        "triv_ir_presentacion": "Verlo en la presentación →",
        "triv_ir_modelo": "Verlo en el modelo →",
        "triv_final_tit": "{aciertos} de {total}",
        "triv_final_todo": "Las doce. O ya conocías el tablero, o tienes "
                           "buen olfato para los datos.",
        "triv_final_casi": "Bien. Las que fallaste son las que más dicen: "
                           "son los lugares donde la intuición y el dato no "
                           "coinciden.",
        "triv_final_medio": "La mitad. Es el resultado esperable de alguien "
                            "que no vio el tablero: casi todas estas "
                            "preguntas tienen una respuesta intuitiva que "
                            "está mal.",
        "triv_final_pocas": "Pocas. No es un mal resultado: significa que "
                            "el dato dice algo distinto de lo que parece, "
                            "que es justo para lo que sirve medirlo.",
        "triv_sin_preguntas": "No hay datos suficientes para armar las "
                              "preguntas.",
        "ver_trivia": "Doce preguntas",

        "triv_formato_q": "A igual puesto —digamos el {puesto}—, ¿qué "
                          "aguanta más en el Top 10?",
        "triv_formato_serie": "Una serie",
        "triv_formato_peli": "Una película",
        "triv_formato_dato": "En el puesto {puesto}, una serie sigue ahí la "
                             "semana siguiente el {serie} de las veces; una "
                             "película, el {peli}.",
        "triv_gemelo_q": "¿Con qué país comparte más títulos el Top 10 de {pais}?",
        "triv_gemelo_dato": "{pais} y {otro} comparten el {pct} de los títulos "
                            "que pasaron por sus Top 10. Dos mercados así se "
                            "negocian juntos.",
        "triv_cuota_q": "¿Qué país llena más su Top 10 con contenido producido "
                        "en su propio país?",
        "triv_cuota_dato": "En {pais} el {pct} del Top 10 es producción local. "
                           "Es la medida de cuánta pantalla gana la industria "
                           "de cada país.",
        "triv_paises_q": "¿Cuántos países llegó a medir este tablero en todo "
                         "el histórico?",
        "triv_paises_dato": "{n} países con Top 10 publicado alguna vez. En una "
                            "semana dada son algunos menos: el padrón cambió, "
                            "y por eso el encabezado muestra otro número.",
        "triv_efimeros_q": "¿Qué parte de los títulos aparece una sola semana "
                           "en el Top 10 y no vuelve nunca?",
        "triv_efimeros_dato": "El {pct}. La mayor parte del catálogo que entra "
                              "al Top 10 pasa una vez y desaparece.",
        "triv_veterano_q": "¿Qué título aguantó más semanas en algún Top 10?",
        "triv_veterano_dato": "«{titulo}», con {n} semanas. Un título que "
                              "aguanta es pantalla que no hay que reponer.",
        "triv_genero_q": "¿Qué género aparece más veces en los Top 10 del mundo?",
        "triv_genero_dato": "{genero}, con el {pct} de las apariciones.",
        "triv_propio_q": "¿Qué país mira lo más distinto del resto del mundo?",
        "triv_propio_dato": "{pais}, con un índice de {v}. Es el más alto de "
                            "los {total} países con datos: lo que ve casi no "
                            "se superpone con lo que ve el resto.",
        "triv_global_q": "¿Y cuál mira lo más parecido a todos los demás?",
        "triv_global_dato": "{pais}, con {v}. Es el índice más bajo: su Top "
                            "10 es casi el Top 10 del mundo.",
        "triv_banda_q": "Entre todos los países medidos, ¿dónde cae {pais}?",
        "triv_banda_alta": "Entre los de gusto más propio",
        "triv_banda_media": "En el medio",
        "triv_banda_baja": "Entre los más alineados con el mundo",
        "triv_banda_dato": "{pais} está en el puesto {pos} de {total}.",
        "triv_latam_q": "De los {total} países de América Latina con datos, "
                        "¿cuántos están por encima del promedio mundial del "
                        "índice?",
        "triv_latam_dato": "{sobre} de {total}. El promedio mundial es "
                           "{prom}, y toda la región queda por debajo: "
                           "América Latina mira lo mismo que el resto del "
                           "mundo más que casi cualquier otra región.",
        "triv_titulo_q": "¿Qué título entró esta semana al Top 10 de más "
                         "países?",
        "triv_titulo_dato": "«{titulo}», en {paises} de los {total} países "
                            "con datos.",
        "triv_cumbre_q": "En cinco años de datos, ¿qué título llegó a ser "
                         "número uno en más países a la vez?",
        "triv_cumbre_pleno": "«{titulo}». Fue número uno en <b>los {total} "
                             "países</b> que tenían datos esa semana, la del "
                             "{fecha}: ni uno solo puso otro título primero en "
                             "esa lista. "
                             "Es el momento más global que registran estos "
                             "datos.",
        "triv_cumbre_dato": "«{titulo}», número uno en {paises} de {total} "
                            "países la misma semana, la del {fecha}. Es el "
                            "momento más global que registran estos datos.",
        "triv_aguante_q": "Un título en el puesto {puesto} que ya lleva "
                          "diecisiete semanas en el Top 10: ¿qué chance "
                          "tiene de seguir la semana que viene?",
        "triv_aguante_dato": "{viejo}. En el mismo puesto {puesto}, uno que "
                             "acaba de entrar tiene {nuevo}. Es al revés de lo "
                             "que parece: el veterano no está por caerse, "
                             "está probando que aguanta.",
        # --- Lámina: los barridos completos ------------------------------
        "lam_barr_rotulo": "Cuando el mundo entero mira lo mismo",
        "lam_barr_titular": "En {semanas} semanas de datos, el planeta se "
                            "puso de acuerdo {veces} veces: {titulos}.",
        "lam_barr_ninguno": "En {semanas} semanas de datos no hubo una sola "
                            "en que todos los países pusieran lo mismo "
                            "primero.",
        "lam_barr_pie": "Netflix publica dos listas por país, películas y "
                        "series. Un barrido es que <b>ningún</b> país haya "
                        "puesto otro título primero en una de ellas; en la "
                        "otra, cada cual siguió en lo suyo. Lo más cerca que se "
                        "estuvo sin lograrlo fue «{titulo}», el {fecha}: le "
                        "faltó {falta} de {de} países. Ese país fue "
                        "<b>Dinamarca</b>, que esa semana estaba mirando "
                        "<i>The Chestnut Man</i>, una serie danesa. Es, en "
                        "una línea, lo que mide todo este tablero.",
        "barr_paises": "países",
        "barr_pleno": "Número uno en los",
        "ficha_barrido": "países, todos",
        "bajar_csv": "Bajar CSV",
        "volver_inicio": "Portada",
        "inicio_sin_datos": "Todavía no hay datos procesados.",
        "inicio_sobretitulo": "Netflix Top 10 · 93 países · una pregunta",
        "inicio_bajada": "Todos miramos lo mismo. Este espacio mide <b>cuánto</b>.",
        "inicio_vivo": "Esta semana: <b>«{titulo}»</b> entró al Top 10 de "
                       "{paises} de los {total} países con datos.",
        "inicio_que_es_tit": "Qué mide el índice",
        "inicio_que_es": "Cada semana, cada país publica su Top 10. El índice "
                         "pregunta cuánto de ese Top 10 <b>no aparece en ningún "
                         "otro lado</b>. Va de 0 a 1: cero es un país que ve "
                         "exactamente lo que ve el mundo; uno, un país que no "
                         "comparte nada con nadie.",
        "inicio_extremo_alto": "El gusto más propio",
        "inicio_extremo_bajo": "El gusto más global",
        "inicio_extremos_pie": "Los dos extremos entre los {paises} países con "
                               "semanas suficientes para entrar al ranking.",
        "inicio_fuente_tit": "De dónde sale",
        "inicio_fuente": "Del <b>Top 10 oficial de Netflix</b>, que se publica "
                         "todos los martes, cruzado con <b>TMDB</b> para saber "
                         "género, idioma y país de origen de cada título.",
        "inicio_limite": "Mide lo que se ve <b>en Netflix</b>, no todo lo que "
                         "se ve. Un país con mucho cine en salas o TV abierta "
                         "puede tener un gusto propio que esto no captura.",
        "inicio_entrar_tit": "Cuatro formas de verlo",
        "inicio_puerta_pres": "Ver la presentación",
        "inicio_puerta_pres_sub": "Nueve láminas con los hallazgos, para pasar "
                                  "de corrido. Se descarga.",
        "rango_ok": "{n} semanas en el rango.",
        "rango_vacio": "No hay ninguna semana entre esas dos fechas. Amplía el rango.",
        "fm_titulo": "{pais} frente al mundo",
        "fm_indice": "Gusto propio",
        "fm_puesto": "Puesto",
        "fm_puesto_det": "De {top}, el más propio, a {fondo}, el más global.",
        "fm_cuota": "Cuota local",
        "fm_cuota_det": "Puesto {puesto} de {de}. La mediana es {mediana}.",
        "fm_gemelo": "Mercado más parecido",
        "fm_gemelo_det": "Comparten el {pct} de los títulos.",
        "fm_igual_mediana": "Justo en la mediana de los países.",
        "fm_sobre_mediana": "{cuanto} por encima de la mediana.",
        "fm_bajo_mediana": "{cuanto} por debajo de la mediana.",
        "fm_pie": "Sobre el período y el contenido filtrados. El puesto es "
                  "entre los países con datos en esa ventana.",
        "inicio_puerta_mod": "Ver el modelo",
        "inicio_puerta_mod_sub": "Qué títulos siguen en el Top 10 la semana "
                                 "que viene, con el acierto, la calibración y "
                                 "los coeficientes a la vista.",
        "inicio_puerta_triv": "Jugar doce preguntas",
        "inicio_puerta_triv_sub": "Doce preguntas armadas con los datos de "
                                  "esta semana. El dato se pega cuando uno se "
                                  "equivoca.",
        "inicio_puerta_tab": "Entrar al tablero",
        "inicio_puerta_tab_sub": "Todos los gráficos, con filtros por mercado, "
                                 "período y tipo de contenido.",
        "menor_que": "<{valor}",
        "expl_solo": "sólo {pais}",
        "expl_n_paises": "{n} países",
        "gloss_alto": "ve cosas que casi nadie más ve",
        "gloss_bajo": "ve casi lo mismo que el resto del mundo",
        "descargar_presentacion": "Descargar",
        "descarga_lista": "Presentación descargada",
        "pie_descarga": "Se descarga como una página web: se abre con doble clic y se imprime a PDF desde el navegador.",
        "ver_tablero": "Volver al tablero",
        "lam_6_sin_datos": "El período elegido es demasiado corto para "
                           "sacar conclusiones. Amplía la ventana.",
        "lam_3_uno_solo": "En {pais}, «{titulo}» hizo {x} lo esperable. Es el "
                          "único título con datos suficientes en este período.",
        "lam_3_uno_solo_pie": "Con un solo título no hay contraste que mostrar. "
                              "Amplía el período y aparecen los dos extremos: "
                              "lo que rinde de más aquí y lo que rinde de menos.",
        "lam_2_corto": "El período elegido es demasiado corto para comparar "
                       "el gusto de los países.",
        "lam_2_corto_pie": "El índice de un país se promedia sobre sus "
                           "semanas, y con menos de {minimo} ese promedio "
                           "mide ruido, no gusto. Elige un período más largo "
                           "y esta lámina vuelve.",
        "lam_sin_datos_rotulo": "Sin datos",
        "lam_sin_datos": "El filtro activo no deja ninguna fila. Amplía el período o quita algún país.",
        "lam_0_pie": "{periodo} · {paises} países · {semanas} semanas. Esta semana, «{titulo}» estuvo en el Top 10 del {pct} del mapa.",
        "lam_1_rotulo": "Lo que el mundo mira a la vez",
        "pantalla_completa": "Pantalla completa",
        "gr_mediana": "mediana {v}",
        "gr_con": "Lo tuvo #1",
        "mapa_sin_lugar": "⚠ {n} mercado(s) nuevo(s) sin lugar en el mapa "
                          "— falta su código en src/geo.py",
        "origen_remoto": "Dato traído del paquete publicado, generado el {cuando}.",
        "origen_bundle": "Se está mostrando el dato que viajó con la app:",
        "gr_sin": "Tuvo otro #1",
        "eje_veces_esperable": "Veces lo esperable (1× = lo esperable)",
        "lam_1_titular_films": "«{titulo}» fue la película más vista en {paises} de los {total} países.",
        "lam_1_titular_tv": "«{titulo}» fue la serie más vista en {paises} de los {total} países.",
        "lam_1_pie": "Pero no todo viaja. Netflix publica dos listas por país, películas y series: entre las dos, {distintos} títulos llegaron al #1 en alguna parte esta semana, {de_uno} de ellos en un solo país. Los que no entraron al Top 10 de ningún otro: {no_viajan}. Esta lámina es la foto de la última semana publicada, así que estos números no cambian con el período.",
        "lam_2_rotulo": "Pero cada país mira lo suyo",
        "lam_2_titular": "{alto} {g_alto}: su índice es {i_alto} sobre 1. {bajo} {g_bajo}: {i_bajo}.",
        "lam_2_titular_mi": "{mercado} está en {i_mio} sobre 1: el puesto "
                           "{puesto} de {total} mercados. {de_donde}, {alto} "
                           "es el que más mira lo suyo ({i_alto}) y {bajo} el "
                           "que menos ({i_bajo}).",
        "lam_2_entre_elegidos": "De los mercados que elegiste",
        "fuente": "Fuente",
        "lam_2_entre_todos": "En todo el mundo",
        "lam_2_contra_quien": "Índice alto = ve cosas que casi nadie más ve. "
                              "Bajo = ve casi lo mismo que el resto del mundo. "
                              "Se calcula siempre contra los {total} mercados "
                              "que publican datos: el filtro elige "
                              "<strong>a quién se nombra</strong>, no contra "
                              "quién se compara.",
        "lam_2_pie": "Un mercado con gusto propio alto no se programa con la lista global: necesita catálogo propio. Uno bajo es barato de programar y difícil de diferenciar.",
        "lam_3_rotulo": "Qué funciona en {pais} y no afuera",
        "lam_3_titular": "«{arriba}» rindió {x_arriba} lo esperable en {pais}. «{abajo}», {x_abajo}.",
        "lam_3_pie": "Lo local sobre-indexa y el tanque global sub-indexa. Esto es lo que entra en una reunión de presupuesto: no el índice del país, sino el título.",
        "lam_4_rotulo": "Qué mercados se programan juntos",
        "lam_4_titular": "El Top 10 de {pais} se parece un {pct_alto} al de {gemelo} y un {pct_bajo} al de {lejano}.",
        "lam_4_pie": "Es una decisión de compra: los mercados que comparten Top 10 se negocian como bloque, y los que no, por separado.",
        "lam_5_rotulo": "Cuánto dura el envión",
        "lam_5_titular": "El {s2} de los títulos que entran al Top 10 de {pais} sigue ahí en la semana 2. Solo el {s_fin} llega a la {n_fin}.",
        "lam_5_titular_minimo": "El {s2} de los títulos que entran al Top 10 de {pais} sigue ahí en la semana 2. Menos del 1% llega a la {n_fin}.",
        "lam_5_pie": "Esto dice cuánto espacio de programación hay que reponer por mes. El eje no es el calendario: es la edad del título. <b>Es la curva de {pais}, no la del mundo</b>: en promedio, los países retienen {global_s2} a la semana 2.",
        "lam_6_rotulo": "Qué hacer con esto",
        "lam_6_titular": "Tres decisiones salen de estos datos.",
        "lam_6_p1": "<b>Catálogo propio donde el gusto se despega.</b> {pais} no se programa con la lista global; en {mercado}, «{titulo}» es la clase de título que rinde aquí y no afuera.",
        "lam_6_p1_mismo": "<b>Catálogo propio donde el gusto se despega.</b> {pais} es el mercado que más se despega de la lista global, y «{titulo}» es la clase de título que rinde aquí y no afuera.",
        "lam_6_p2": "<b>Licencias por bloque.</b> {pais} y {gemelo} comparten buena parte del Top 10: se negocian juntos, no uno por uno.",
        "lam_6_p3": "<b>Reposición según la curva.</b> Con {s2} de supervivencia a la semana 2, el calendario de estrenos se arma por mes, no por trimestre.",
        "lam_6_pie": "Dos límites del dato, dichos de frente: el Top 10 es un <b>puesto</b> y no un volumen —el #1 de Uruguay y el de Estados Unidos no son la misma cantidad de nada— y esto mide lo que se ve <b>en Netflix</b>, no el mercado audiovisual. El cruce con TMDB cubre el {cobertura} de las filas.",
        "f_mercado": "Mi mercado",
        "g_afinidad": "Qué rinde aquí y qué no",
        "g_afinidad_sub": "Veces que el título rindió en {pais} lo que le tocaría si su éxito se repartiera parejo entre los {paises} países. El reparto parejo es una convención: el Top 10 no trae volumen por país.",
        "eje_afinidad": "Veces lo esperable",
        "af_semanas_aca": "Semanas aquí",
        "af_semanas_mundo": "Semanas en todo el mundo",
        "g_gemelos": "Mercados que se programan juntos",
        "g_gemelos_sub": "Cuánto se solapa el Top 10 de {pais} con el de cada otro mercado, sobre el período elegido.",
        "eje_solapamiento": "Top 10 compartido",
        "mg_compartidos": "Títulos en común",
        "g_curva_vida": "Cuánto dura el envión",
        "g_curva_vida_sub": "De cada 100 títulos que entran al Top 10, cuántos siguen ahí N semanas después. El eje no es el calendario: es la edad del título.",
        "eje_semana_vida": "Semana desde que entró",
        "eje_supervivencia": "Siguen en el Top 10",
        "cv_titulos": "Casos (título × país)",
        "aviso_horas_globales": "Las horas vistas son el dato global que publica Netflix. No se desagregan por país y no responden al filtro.",
        "aviso_ranking": "El Top 10 es un puesto, no un volumen: el #1 de Uruguay y el #1 de Estados Unidos no son la misma cantidad de nada.",
        "meta_publicado": "Publicado",
        "banda_sub_honesta": "Cuánto se parece lo que mira cada país en Netflix a lo que mira el resto del mundo. <b>Gusto propio alto</b> = ve cosas que casi nadie más ve.",
        "f_region": "Selección rápida",
        "ultima_actualizacion": "Última actualización",

        # --- Categorías ---
        "cat_films": "Películas",
        "cat_tv": "Series",
        "proc_local": "Local",
        "proc_importado": "Importado",
        "proc_sin_dato": "Sin dato",

        # --- Tacómetros ---
        "tablero_senales": "Tablero de señales",
        "med_gusto": "Gusto propio",
        "med_alcance": "Título más extendido",
        "med_rotacion": "Rotación del Top 10",
        "med_cobertura": "Cobertura del dato",
        "medidores_pie": (
            "Gusto propio: cuánto se despega el Top 10 de lo que ve el mundo · "
            "Título más extendido: en qué porcentaje de países entró al Top 10, "
            "no en cuántos fue #1 · Rotación: títulos nuevos respecto de la semana anterior · "
            "Cobertura: filas del ranking con género conocido"
        ),
    "lam_4_referencia": (
        "<b>Contra qué se lee.</b> La mediana de {pais} contra los otros "
        "{cuantos} mercados es {mediana}. Un porcentaje de parecido solo no "
        "se puede leer: {alto} dice algo sólo al lado de ese número."
    ),
    "lam_0_alcance": (
        "<b>De qué está hecho esto.</b> El Top 10 semanal que Netflix publica "
        "para {total} países; opera en más de 190. Es un <b>orden, no un "
        "volumen</b>: dice qué estuvo primero, no cuánta gente lo vio. El "
        "puesto 1 de Uruguay y el de Brasil pesan igual aquí, y es a "
        "propósito — sin audiencia por país, un mercado un voto es el único "
        "reparto que el dato sostiene. El índice se usa para <b>ordenar</b> "
        "mercados, no para leer su tercera cifra. Todo lo que sigue hay que "
        "leerlo así."
    ),

        # --- Actos ---
        "tab_ahora": "Qué se está viendo",
        "tab_ahora_sub": "La foto de la última semana publicada",
        "tab_gusto": "Gusto global y gusto local",
        "tab_gusto_sub": "Cuánto se parece cada país al resto del mundo",
        "tab_mercado": "Mi mercado por dentro",
        "tab_mercado_sub": "Qué mira, de dónde viene y a quién se parece",
        "tab_titulos": "Vida de los títulos",
        "tab_titulos_sub": "Cuánto duran y hasta dónde llegan",
        "tab_calidad": "Calidad de datos",

        # --- KPIs ---
        "kpi_paises": "Países con datos",
        "kpi_titulos": "Títulos distintos",
        "kpi_horas": "Horas vistas (global)",
        "kpi_gusto": "Gusto propio promedio",
        "kpi_semanas": "Semanas cubiertas",
        "sin_comparable": "sin período previo comparable",
        "sin_cambios": "sin cambios",
        "vs_previo": "vs. ventana anterior",

        # --- Gráficos ---
        "g_top_global": "Top 10 global de la semana",
        "g_top_global_sub": "Por vistas: horas vistas sobre la duración, como lo ordena Netflix. Antes de junio de 2023, por horas",
        "g_numero_uno": "Quién lidera en cada país",
        "g_numero_uno_sub": "Películas y series que fueron #1 en al menos un país esta semana. Cada país tiene dos: una por lista",
        "g_ranking_gusto": "Países ordenados por gusto propio",
        "g_ranking_gusto_sub": "1 = ve lo que no ve nadie · 0 = ve exactamente lo global. Las puntas del ranking y, resaltado, lo que elegiste; el número es su puesto",
        "g_evolucion": "Cómo evolucionó el gusto propio",
        "g_evolucion_sub": "Promedio móvil. Con más de seis países, los tres más altos y los tres más bajos",
        "g_cuota_local": "Qué parte del Top 10 es contenido del propio país",
        "g_cuota_local_sub": "Requiere el cruce con TMDB; se calcula sobre lo cruzado",
        "g_permanencia": "Los títulos que más aguantaron",
        "g_permanencia_sub": "Semanas distintas en el Top 10 de algún país",
        "g_alcance_horas": "Alcance frente a horas vistas",
        "g_alcance_horas_sub": "Cada punto es un título. Escala logarítmica en horas",
        "g_tabla_titulos": "Todos los títulos del filtro",
        "g_generos": "Qué géneros prefiere {pais}",
        "g_generos_sub": "En qué parte de su Top 10 aparece cada género, contra el país promedio. Un título puede tener varios, así que suman más de 100%",
        "g_origen": "De dónde viene lo que mira {pais}",
        "g_origen_sub": "País de origen de lo que ocupa su Top 10, según TMDB. En violeta, lo propio",
        "g_tipo": "El índice, por separado: películas y series",
        "g_tipo_sub": "En {n} de {total} países las películas son más propias que las series. Aquí, donde más se separan, y tu mercado",
        "g_buscador": "Buscar un título",
        "g_buscador_sub": "Su recorrido completo desde julio de 2021. No depende de los filtros",
        "punto_mundo": "País promedio",
        "eje_cuota_top10": "Parte del Top 10",
        "origen_otros": "Otros {n} países",
        "tipo_un_solo": "Para comparar hacen falta las dos listas:<br>elige «Películas y series» en Contenido.",
        "rec_elegir": "Escribe un título…",
        "rec_paises": "Países con el título en su Top 10",
        "rec_primeros": "Países donde fue #1",
        "rec_en_mercado": "Semanas en el Top 10 de {pais}",
        "rec_mapa_hover": "Semanas: {n} · Mejor puesto: #{mejor}",
        "rec_semana_1": "1 semana",
        "rec_semanas_n": "{n} semanas",
        "rec_det_paises": "países lo tuvieron en su Top 10",
        "rec_det_semanas": "semanas, entre {desde} y {hasta}",
        "rec_det_pico": "países a la vez en su mejor semana ({cuando})",
        "rec_det_uno": "países donde llegó al #1",
        "rec_det_mio": "mejor puesto en {pais}, en {n} semanas",
        "rec_det_nunca": "nunca entró al Top 10 de {pais}",

        # --- Ejes ---
        "eje_semana": "Semana",
        "eje_pais": "País",
        "eje_titulo": "Título",
        "eje_horas": "Horas vistas",
        "eje_vistas": "Vistas",
        "eje_puesto": "Puesto",
        "eje_indice": "Índice de gusto propio",
        "eje_paises": "Países",
        "eje_semanas": "Semanas",
        "eje_alcance_pico": "Alcance en su mejor semana (% de países)",
        "eje_horas_millones": "Horas vistas (millones)",
        "eje_categoria": "Tipo",
        "eje_genero": "Género",
        "eje_anio": "Año",
        "eje_cuota": "Cuota local (%)",

        # --- Narrativa ---
        "narrativa_titulo": "Insights y narrativa",
        "narrativa_ia": "Redactar con IA",
        "narrativa_ia_no_disp": "Sin GEMINI_API_KEY: el resumen se arma con reglas",
        "narrativa_sin_mejor": "Nada que destacar con este filtro.",
        "narrativa_sin_alerta": "Ninguna señal de alerta con este filtro.",
        "ver_pestana": "ver",
        "narrativa_mejor": "LO MÁS NOTABLE",
        "narrativa_alerta": "PARA MIRAR CON CUIDADO",
        "narrativa_fuente": "Fuente del texto",
        "fuente_reglas": "Generado por reglas deterministas",
        "fuente_llm": "Redactado por Gemini a partir de los agregados",
        "ver": "ver",

        # --- Calidad de datos ---
        "calidad_titulo": "Trazabilidad y cobertura",
        "calidad_intro": (
            "Cada número de esta app sale de una fuente pública identificada. "
            "Esta pestaña existe para que se pueda auditar sin leer el código."
        ),
        "calidad_fuentes": "De dónde sale cada cosa",
        "calidad_cobertura": "Cobertura del enriquecimiento",
        "calidad_candidatos": "Títulos candidatos",
        "calidad_cruzados": "Títulos cruzados",
        "calidad_limitaciones": "Limitaciones conocidas",
        "col_paso": "Paso",
        "col_fuente": "Fuente",
        "col_filas": "Filas",
        "col_obtenido": "Obtenido",
        "col_metrica": "Métrica",
        "col_valor": "Valor",
        "fuente_al_dia": "al día",
        "fuente_congelada": "sin actualizar",
        "fuente_sin_fecha": "sin fecha",

        # --- Avisos ---
        "aviso_top10": (
            "Esto es el Top 10, no el catálogo entero. Un título que no entró "
            "al Top 10 de un país no es un título que nadie vio: es un título "
            "del que no hay dato."
        ),
        "aviso_metodologia": (
            "Netflix no publica el detalle de cómo cuenta una «vista». Las "
            "horas vistas se usan tal como las publica, sin recalcular."
        ),
        "aviso_solo_netflix": (
            "Es Netflix, no «streaming». No están Disney+, Prime Video ni Max, "
            "así que esto no mide el consumo audiovisual de un país: mide el "
            "consumo dentro de una plataforma."
        ),
        "aviso_indice": (
            "0 = el país ve lo mismo que el resto del mundo · "
            "1 = no comparte nada. "
            "El índice de gusto propio es una métrica construida para este "
            "tablero, no un estándar de industria. Sirve para comparar países "
            "entre sí y contra su propio pasado, no contra un umbral externo."
        ),
        "aviso_denominador": (
            "El alcance se divide por los países con datos esa semana, no por "
            "94: Netflix fue sumando países con el tiempo."
        ),
        "aviso_cruce": (
            "Género, año y país de origen vienen de TMDB y se cruzan por "
            "título. Lo que no cruzó queda sin esos campos y se cuenta aparte, "
            "en vez de imputarse."
        ),
        "aviso_fuente_vieja": (
            "Netflix publica los martes. El último archivo disponible es del "
            "{publicado}, hace {dias} días: puede haber un atraso en la fuente."
        ),

        # --- Estados vacíos ---
        "sin_datos": "No hay datos para este filtro.",
        "sin_datos_ayuda": "Prueba ampliar el período o sumar países.",
        "sin_cruce": (
            "Todavía no hay suficiente cruce con TMDB para esta lectura. "
            "Cobertura actual: {cobertura}."
        ),
    },
    "en": {
        # --- Brand and header ---
        "app_titulo": "Global Taste Index",
        "app_subtitulo": "What each country watches on Netflix, and how much it matches the rest of the world",
        "draft": "DRAFT",
        "meta_periodo": "Period",
        "meta_paises": "Countries",
        "meta_semanas": "Weeks",
        "meta_datos_al": "Data through",
        "meta_cierre_semana": "week ending",
        "meta_fuente": "Source",

        # --- Sidebar ---
        "idioma": "Language",
        "modo_oscuro": "Dark mode",
        "filtros": "Filters",
        "actualizar": "Refresh data",
        "actualizando": "Refreshing…",
        "f_periodo": "Weeks",
        "f_categoria": "Content type",
        "f_paises": "Countries",
        "ajustes": "Settings",
        "sello_borrador": "Draft",
        "franja_inicio": "Back to home",
        "franja_otro": "Another project:",
        "franja_cocina": "What can I cook?",
        "barra_periodo": "Period",
        "barra_contenido": "Content",
        "barra_mercados": "Markets",
        "cat_ambos": "Films and TV",
        "cat_solo_films": "Films only",
        "cat_solo_tv": "TV only",
        "grupo_hispano": "Spanish-speaking",
        "grupo_asia": "Asia-Pacific",
        "f_paises_agregar": "Add a country…",
        "banda_frase": "This week the world watched the same thing: \"{titulo}\" charted in {paises} of the {total} countries with data, {pct} of the map.",
        "f_paises_todos": "All",
        "ver_presentacion": "Presentation",
        "expl_eje": "Share of the world's countries where that title charted",
        "expl_promedio": "weighted average: {pct}%",
        "lam_expl_rotulo": "How to read this index",
        "lam_expl_titular": "{n} of the 10 titles {pais} put in its Top 10 barely exist outside {pais}.",
        "lam_expl_pie": "<b>How it is computed.</b> For each title in a country's Top 10 we ask what share of the world's countries it charted in. Those shares are averaged, weighting the top ranks more. <b>The index is what is left to reach 100%.</b> A country watching exactly what the world watches scores 0; one whose Top 10 appears nowhere else scores 1. Here: 100% − {prom} = <b>{indice}</b>.",
        "lam_expl_pie_corto": "<b>How it is computed.</b> For each title in the Top 10 we ask what share of the world's countries it charted in; those shares are averaged, weighting the top ranks more, and the index is what is left to reach 100%. Here: 100% − {prom} = <b>{indice}</b>.",
        "ficha_rinde": "what works here",
        "ficha_no_rinde": "what does not",
        "lam_expl_alcance": " Mind the scope: this is <b>one week and films only</b>, because a Top 10 is a weekly list. The index used in the rest of this deck averages the {semanas} weeks and both categories, and for {pais} it is <b>{panel}</b>.",
        "lam_6_limite": "<b>And what this data does not answer.</b> There is no money here: the Top 10 publishes neither revenue nor cost, so \"needs its own catalogue\" is a direction, not a budget. What that catalogue costs and what it returns are questions for the company's own numbers, not for this source.",
        "portada_tapas": "most watched this week",
        # --- The landing page ------------------------------------------
        "esc_cero": "0 · watches what the world watches",
        "esc_uno": "1 · shares nothing",
        "esc_promedio": "World average",
        "esc_latam": "LATAM",
        "esc_lectura": "All <b>{n} LATAM countries</b> fall in a narrow band "
                       "and <b>below the world average</b> ({latam} against "
                       "{prom}): the region largely watches what the rest of "
                       "the planet watches. Argentina lands at number "
                       "{puesto} of {total}.",
        "esc_lectura_repartida": "The <b>{n} LATAM countries</b> fall in a "
                       "narrow band around {latam}, with the world average at "
                       "{prom}. Argentina lands at number {puesto} of {total}.",
        "inicio_mapa_tit": "Where it happens",
        "inicio_mapa": "The same index, country by country. The "
                       "<b>stronger</b> the violet, the more distinct the "
                       "taste. Markets too small to see at this scale are "
                       "drawn as a dot.",
        "inicio_mapa_pie": "Hover over or tap a country to see its index. In "
                           "grey, where Netflix does not publish a Top 10.",
        "mapa_menos": "Like the world",
        "mapa_mas": "More distinct",
        "mapa_sin_dato": "Not enough weeks",
        "mapa_hover": "Distinct taste",
        "ambito_mundo": "every country with data",
        "ambito_seleccion": "the countries you picked",
        "lam_1_alcance": " The chart counts <b>{n} countries</b>: {ambito}.",
        "lam_expl_por_que": " <b>Why {pais} and not {mercado}?</b> Because the "
                            "idea reads best in the extreme case: {pais} has "
                            "the most distinct taste in the world. {mercado} "
                            "sits at {suyo} — the same arithmetic, with a far "
                            "more even result.",
        "lam_3_formula": " <b>The expected share</b> comes from an even split: "
                         "if a title performed the same everywhere, this "
                         "market would get its global weeks divided by the "
                         "number of countries with data. Affinity is how many "
                         "times that split was beaten. It is a convention, not "
                         "a law: the Top 10 publishes no per-country volume, "
                         "so there is no way to weight by market size.",
        "ficha_paises_top": "countries had it in their Top 10",
        "lam_0_que_son": "The six most widely watched titles of the latest "
                         "week, ordered by how many of the {total} countries "
                         "charted them.",
        # --- The model view --------------------------------------------
        "mod_sin_modelo": "No trained model yet. Run "
                          "<code>python -m src.modelo</code>.",
        "mod_rotulo": "Inside the model",
        "mod_titulo": "Will it still be there next week?",
        "mod_bajada": "A title in a country's Top 10 today — will it still "
                      "be there next Tuesday? The model answers with a "
                      "probability, and everything you need to argue with "
                      "it is here.",
        "mod_ahora_tit": "What it says for {pais} this week",
        "mod_ahora": "This is the prediction that cannot be scored yet: "
                     "Netflix publishes on Tuesday and only then do we "
                     "know. <b>Green</b>, 80% or more; <b>red</b>, under 40%.",
        "mod_col_prob": "Chance of staying",
        "mod_cuanto_tit": "How often it is right",
        "mod_cuanto": "Everything below is measured <b>out of time</b>: the "
                      "model was trained on data up to {desde} and evaluated "
                      "on the following {semanas} weeks, {casos} cases it "
                      "never saw. A random split would have left future "
                      "weeks in training and inflated every one of these "
                      "numbers.",
        "mod_accuracy": "Accuracy",
        "mod_contra_tonto": "naive model: {v}",
        "mod_contra_azar": "chance: 0.5",
        "mod_pseudo": "McFadden pseudo-R²",
        "mod_pseudo_nota": "0.2–0.4 is a good fit",
        "mod_no_r2": "<b>Why there is no R².</b> This is binary "
                     "classification, not regression: R² is undefined. Its "
                     "counterparts are McFadden's pseudo-R² and the Brier "
                     "score, both above. And accuracy always carries the "
                     "naive model beside it, because with a base rate near "
                     "60% always saying “it stays” already scores that "
                     "while knowing nothing.",
        "mod_precision": "Precision",
        "mod_recall": "Recall",
        "mod_auc_entrena": "AUC in training",
        "mod_sobreajuste": "the gap measures overfitting",
        "mod_cal_tit": "Can we trust the probabilities?",
        "mod_cal": "A model can be right often and still lie about the "
                   "number. This compares what it said with what happened: "
                   "the diagonal is perfect calibration, and point size is "
                   "how many cases fall in that band.",
        "mod_cal_honesto": "<b>Here it fails.</b> Between 50% and 80% the "
                           "model is <b>overconfident</b>: it says 75% and "
                           "68% happens. For ranking titles it still works, "
                           "but using the probability as a number — for "
                           "budgeting, say — would need recalibration first.",
        "mod_sem_tit": "Week by week",
        "mod_sem": "An average hides the bad weeks, which are the ones "
                   "worth looking at. The dotted line is that week's naive "
                   "model: the gap between them is what the model really "
                   "adds.",
        "mod_coef_tit": "Inside the model",
        "mod_coef": "Variables are standardised, so each coefficient reads "
                    "as the effect of moving one standard deviation. The "
                    "sign matters more than the size.",
        "mod_col_var": "Variable",
        "mod_col_coef": "Coef.",
        "mod_col_error": "Std. error",
        "mod_coef_lectura": "<b>How to read it.</b> Rank dominates, and "
                            "negatively: the lower the rank, the worse the "
                            "odds. But the finding is in tenure: <b>at equal "
                            "rank, a veteran title holds on far better than "
                            "a new one</b>. The raw data hides this, because "
                            "older titles sit at worse ranks and the two "
                            "effects cancel out.",
        "mod_metodo": "<b>Method.</b> Logistic regression fitted by IRLS in "
                      "numpy, without scikit-learn: it pulls in scipy "
                      "(~100 MB) and does not return standard errors, so it "
                      "would give no p-values. These come from the inverse "
                      "Hessian at the optimum, which is the coefficient "
                      "covariance matrix.",
        "var_(constante)": "(intercept)",
        "var_constante": "(intercept)",
        "var_puesto": "This week's rank",
        "var_delta_puesto": "How far it moved",
        "var_semanas_en_top10": "Weeks in the Top 10",
        "var_paises": "Countries charting it today",
        "var_es_serie": "Is a series",
        "var_es_nuevo": "Entered this week",
        "cat_films_corto": "Film",
        "cat_tv_corto": "Series",
        "col_titulo": "Title",
        "cal_dijo": "The model said",
        "cal_paso": "What happened",
        "cal_casos": "cases",
        "cal_eje_x": "Probability the model gave",
        "cal_eje_y": "What actually happened",
        "acc_modelo": "The model",
        "acc_tonto": "Naive model",
        "ver_modelo": "The model",
        # --- The quiz ------------------------------------------------------
        "triv_rotulo": "Twelve questions",
        "triv_titulo": "How much do you think you know about global taste?",
        "triv_bajada": "The answers come from this week's data, not from a "
                       "script. Each one ends with the real figure and where "
                       "it lives in the dashboard.",
        "triv_empezar": "Start",
        "triv_otra_vez": "Twelve more",
        "triv_siguiente": "Next",
        "triv_ver_resultado": "See the result",
        "triv_progreso": "{n} of {total}",
        "triv_racha": "Streak ×{n}",
        "triv_bien": "Correct",
        "triv_mal": "Not quite",
        "triv_donde": "Where this figure lives",
        "triv_ir_tablero": "See it in the dashboard →",
        "triv_ir_presentacion": "See it in the presentation →",
        "triv_ir_modelo": "See it in the model →",
        "triv_final_tit": "{aciertos} out of {total}",
        "triv_final_todo": "All twelve. Either you already knew the dashboard, "
                           "or you have a good nose for data.",
        "triv_final_casi": "Good. The ones you missed are the telling ones: "
                           "they are where intuition and the data part ways.",
        "triv_final_medio": "Half. That is what someone who has not seen the "
                            "dashboard should score: almost every question "
                            "here has an intuitive answer that is wrong.",
        "triv_final_pocas": "Not many. That is not a bad result: it means "
                            "the data says something other than what it "
                            "looks like, which is exactly why it is worth "
                            "measuring.",
        "triv_sin_preguntas": "Not enough data to build the questions.",
        "ver_trivia": "Twelve questions",

        "triv_formato_q": "At the same rank — say number {puesto} — what "
                          "holds on longer in the Top 10?",
        "triv_formato_serie": "A series",
        "triv_formato_peli": "A film",
        "triv_formato_dato": "At number {puesto}, a series is still there "
                             "the following week {serie} of the time; a "
                             "film, {peli}.",
        "triv_gemelo_q": "Which country shares the most titles with {pais}'s Top 10?",
        "triv_gemelo_dato": "{pais} and {otro} share {pct} of the titles that "
                            "passed through their Top 10s. Two markets like "
                            "that get negotiated together.",
        "triv_cuota_q": "Which country fills its Top 10 most with content made "
                        "at home?",
        "triv_cuota_dato": "In {pais}, {pct} of the Top 10 is local production. "
                           "It measures how much screen each country's industry "
                           "wins.",
        "triv_paises_q": "How many countries has this dashboard measured across "
                         "its whole history?",
        "triv_paises_dato": "{n} countries with a Top 10 published at some point. "
                            "In any given week it is a few less: the roster "
                            "changed, which is why the header shows another "
                            "number.",
        "triv_efimeros_q": "What share of titles show up for one week in the Top "
                           "10 and never return?",
        "triv_efimeros_dato": "{pct}. Most of the catalogue that reaches the Top "
                              "10 passes through once and disappears.",
        "triv_veterano_q": "Which title lasted the most weeks in any Top 10?",
        "triv_veterano_dato": "\"{titulo}\", with {n} weeks. A title that holds "
                              "is screen you do not have to refill.",
        "triv_genero_q": "Which genre appears most often in the world's Top 10s?",
        "triv_genero_dato": "{genero}, with {pct} of all appearances.",
        "triv_propio_q": "Which country watches the least like the rest of "
                         "the world?",
        "triv_propio_dato": "{pais}, with an index of {v}. It is the highest "
                            "of the {total} countries with data: what it "
                            "watches barely overlaps with what everyone "
                            "else does.",
        "triv_global_q": "And which one watches most like everybody else?",
        "triv_global_dato": "{pais}, at {v}. The lowest index there is: its "
                            "Top 10 is very nearly the world's Top 10.",
        "triv_banda_q": "Among all the countries measured, where does {pais} "
                        "fall?",
        "triv_banda_alta": "Among the most distinctive",
        "triv_banda_media": "In the middle",
        "triv_banda_baja": "Among those closest to the world",
        "triv_banda_dato": "{pais} sits at number {pos} of {total}.",
        "triv_latam_q": "Of the {total} Latin American countries with data, "
                        "how many are above the world average of the index?",
        "triv_latam_dato": "{sobre} of {total}. The world average is {prom}, "
                           "and the whole region falls below it: Latin "
                           "America watches what the rest of the world "
                           "watches more than almost any other region.",
        "triv_titulo_q": "Which title entered the most countries' Top 10 "
                         "this week?",
        "triv_titulo_dato": "“{titulo}”, in {paises} of the {total} "
                            "countries with data.",
        "triv_cumbre_q": "In five years of data, which title reached number "
                         "one in the most countries at once?",
        "triv_cumbre_pleno": "“{titulo}”. It was number one in <b>all "
                             "{total} countries</b> with data that week, "
                             "{fecha}: not one of them put another title "
                             "first on that list. It is the most global moment in this "
                             "data.",
        "triv_cumbre_dato": "“{titulo}”, number one in {paises} of {total} "
                            "countries in the same week, {fecha}. It is the "
                            "most global moment in this data.",
        "triv_aguante_q": "A title at number {puesto} that has already spent "
                          "seventeen weeks in the Top 10 — what are its "
                          "chances of still being there next week?",
        "triv_aguante_dato": "{viejo}. At the same number {puesto}, one that "
                             "just arrived has {nuevo}. It is the opposite "
                             "of what it looks like: the veteran is not "
                             "about to fall, it is proving it can hold.",
        # --- Slide: the clean sweeps --------------------------------------
        "lam_barr_rotulo": "When the whole world watches the same thing",
        "lam_barr_titular": "In {semanas} weeks of data, the planet agreed "
                            "{veces} times: {titulos}.",
        "lam_barr_ninguno": "In {semanas} weeks of data there was never one "
                            "where every country put the same thing first.",
        "lam_barr_pie": "Netflix publishes two lists per country, films and "
                        "series. A sweep means <b>no</b> country put another "
                        "title first on one of them; on the other, each went "
                        "its own way. The closest miss was “{titulo}” on "
                        "{fecha}, short by {falta} of {de} countries. That "
                        "country was <b>Denmark</b>, which was watching "
                        "<i>The Chestnut Man</i>, a Danish series, that "
                        "week. That is this whole dashboard in one line.",
        "barr_paises": "countries",
        "barr_pleno": "Number one in all",
        "ficha_barrido": "countries, every one",
        "bajar_csv": "Download CSV",
        "volver_inicio": "Home",
        "inicio_sin_datos": "No processed data yet.",
        "inicio_sobretitulo": "Netflix Top 10 · 93 countries · one question",
        "inicio_bajada": "We all watch the same thing. This space measures <b>how much</b>.",
        "inicio_vivo": "This week: <b>“{titulo}”</b> charted in {paises} of "
                       "the {total} countries with data.",
        "inicio_que_es_tit": "What the index measures",
        "inicio_que_es": "Every week each country publishes its Top 10. The "
                         "index asks how much of that Top 10 <b>appears "
                         "nowhere else</b>. It runs from 0 to 1: zero is a "
                         "country watching exactly what the world watches; "
                         "one, a country sharing nothing with anyone.",
        "inicio_extremo_alto": "The most distinct taste",
        "inicio_extremo_bajo": "The most global taste",
        "inicio_extremos_pie": "The two extremes among the {paises} countries "
                               "with enough weeks to enter the ranking.",
        "inicio_fuente_tit": "Where it comes from",
        "inicio_fuente": "From <b>Netflix's official Top 10</b>, published "
                         "every Tuesday, crossed with <b>TMDB</b> for each "
                         "title's genre, language and country of origin.",
        "inicio_limite": "It measures what is watched <b>on Netflix</b>, not "
                         "everything that is watched. A country with a strong "
                         "cinema or broadcast habit may have a distinct taste "
                         "this does not capture.",
        "inicio_entrar_tit": "Four ways to see it",
        "inicio_puerta_pres": "View the presentation",
        "inicio_puerta_pres_sub": "Nine slides with the findings, made to be "
                                  "walked through. Downloadable.",
        "rango_ok": "{n} weeks in range.",
        "rango_vacio": "No week falls between those two dates. Widen the range.",
        "fm_titulo": "{pais} against the world",
        "fm_indice": "Own taste",
        "fm_puesto": "Rank",
        "fm_puesto_det": "From {top}, the most distinctive, to {fondo}, the "
                         "most global.",
        "fm_cuota": "Local share",
        "fm_cuota_det": "Rank {puesto} of {de}. The median is {mediana}.",
        "fm_gemelo": "Closest market",
        "fm_gemelo_det": "They share {pct} of their titles.",
        "fm_igual_mediana": "Right at the median of all countries.",
        "fm_sobre_mediana": "{cuanto} above the median.",
        "fm_bajo_mediana": "{cuanto} below the median.",
        "fm_pie": "Over the selected period and content. The rank is among "
                  "countries with data in that window.",
        "inicio_puerta_mod": "See the model",
        "inicio_puerta_mod_sub": "Which titles stay in the Top 10 next week, "
                                 "with accuracy, calibration and coefficients "
                                 "in plain sight.",
        "inicio_puerta_triv": "Play twelve questions",
        "inicio_puerta_triv_sub": "Twelve questions built from this week's data. "
                                  "A fact sticks when you get it wrong.",
        "inicio_puerta_tab": "Open the dashboard",
        "inicio_puerta_tab_sub": "Every chart, with filters by market, period "
                                 "and content type.",
        "menor_que": "<{valor}",
        "expl_solo": "{pais} only",
        "expl_n_paises": "{n} countries",
        "gloss_alto": "watches things almost nobody else watches",
        "gloss_bajo": "watches much the same as the rest of the world",
        "descargar_presentacion": "Download",
        "descarga_lista": "Presentation downloaded",
        "pie_descarga": "It downloads as a web page: double-click to open it and print to PDF from the browser.",
        "ver_tablero": "Back to the dashboard",
        "lam_6_sin_datos": "The selected period is too short to draw "
                           "conclusions. Widen the window.",
        "lam_3_uno_solo": "In {pais}, \"{titulo}\" did {x} what was expected. "
                          "It is the only title with enough data in this period.",
        "lam_3_uno_solo_pie": "With a single title there is no contrast to show. "
                              "Widen the period and both ends appear: what "
                              "over-indexes here and what under-indexes.",
        "lam_2_corto": "The selected period is too short to compare "
                       "countries' taste.",
        "lam_2_corto_pie": "A country's index is averaged over its weeks, and "
                           "with fewer than {minimo} that average measures "
                           "noise, not taste. Pick a longer period and this "
                           "slide comes back.",
        "lam_sin_datos_rotulo": "No data",
        "lam_sin_datos": "The active filter leaves no rows. Widen the period or drop a country.",
        "lam_0_pie": "{periodo} · {paises} countries · {semanas} weeks. This week \"{titulo}\" was in the Top 10 of {pct} of the map.",
        "lam_1_rotulo": "What the world watches at once",
        "pantalla_completa": "Full screen",
        "gr_mediana": "median {v}",
        "gr_con": "Had it at #1",
        "mapa_sin_lugar": "⚠ {n} new market(s) with no place on the map "
                          "— missing from src/geo.py",
        "origen_remoto": "Data pulled from the published package, generated {cuando}.",
        "origen_bundle": "Showing the data that shipped with the app:",
        "gr_sin": "Had another #1",
        "eje_veces_esperable": "Times expected (1x = as expected)",
        "lam_1_titular_films": "\"{titulo}\" was the most-watched film in {paises} of the {total} countries.",
        "lam_1_titular_tv": "\"{titulo}\" was the most-watched series in {paises} of the {total} countries.",
        "lam_1_pie": "But not everything travels. Netflix publishes two lists per country, films and series: across both, {distintos} titles reached #1 somewhere this week, {de_uno} of them in a single country. Those that charted in no other country's Top 10: {no_viajan}. This slide is the snapshot of the latest published week, so these numbers do not move with the period.",
        "lam_2_rotulo": "Yet each country watches its own",
        "lam_2_titular": "{alto} {g_alto}: its index is {i_alto} out of 1. {bajo} {g_bajo}: {i_bajo}.",
        "lam_2_titular_mi": "{mercado} sits at {i_mio} out of 1: rank "
                           "{puesto} of {total} markets. {de_donde}, {alto} "
                           "watches the most of its own ({i_alto}) and {bajo} "
                           "the least ({i_bajo}).",
        "lam_2_entre_elegidos": "Of the markets you selected",
        "fuente": "Source",
        "lam_2_entre_todos": "Worldwide",
        "lam_2_contra_quien": "A high index = watches things almost nobody "
                              "else watches. Low = watches much the same as "
                              "the rest of the world. It is always computed "
                              "against the {total} markets that publish data: "
                              "the filter picks <strong>who gets named</strong>, "
                              "not who they are compared against.",
        "lam_2_pie": "A market with high own taste cannot be programmed off the global list: it needs its own catalogue. A low one is cheap to programme and hard to differentiate.",
        "lam_3_rotulo": "What works in {pais} and not elsewhere",
        "lam_3_titular": "\"{arriba}\" did {x_arriba} what was expected in {pais}. \"{abajo}\", {x_abajo}.",
        "lam_3_pie": "Local content over-indexes and the global blockbuster under-indexes. This is what goes into a budget meeting: not the country's index, but the title.",
        "lam_4_rotulo": "Which markets to programme together",
        "lam_4_titular": "{pais}'s Top 10 overlaps {gemelo}'s by {pct_alto} and {lejano}'s by {pct_bajo}.",
        "lam_4_pie": "This is a buying decision: markets that share a Top 10 are negotiated as a block, and those that don't, separately.",
        "lam_5_rotulo": "How long the push lasts",
        "lam_5_titular": "{s2} of the titles entering {pais}'s Top 10 are still there in week 2. Only {s_fin} reach week {n_fin}.",
        "lam_5_titular_minimo": "{s2} of the titles entering {pais}'s Top 10 are still there in week 2. Fewer than 1% reach week {n_fin}.",
        "lam_5_pie": "This tells you how much programming space to refill each month. The axis is not the calendar: it is the title's age. <b>This is {pais}'s curve, not the world's</b>: on average, countries keep {global_s2} in week 2.",
        "lam_6_rotulo": "What to do with this",
        "lam_6_titular": "Three decisions come out of this data.",
        "lam_6_p1": "<b>Own catalogue where taste drifts.</b> {pais} cannot be programmed off the global list; in {mercado}, \"{titulo}\" is the kind of title that works here and not elsewhere.",
        "lam_6_p1_mismo": "<b>Own catalogue where taste drifts.</b> {pais} is the market that drifts furthest from the global list, and \"{titulo}\" is the kind of title that works here and not elsewhere.",
        "lam_6_p2": "<b>License by block.</b> {pais} and {gemelo} share much of their Top 10: negotiate them together, not one by one.",
        "lam_6_p3": "<b>Refill on the curve.</b> At {s2} survival by week 2, the release calendar is built by month, not by quarter.",
        "lam_6_pie": "Two limits of the data, said plainly: the Top 10 is a <b>rank</b>, not a volume —#1 in Uruguay and #1 in the United States are not the same amount of anything— and this measures what is watched <b>on Netflix</b>, not the audiovisual market. The TMDB cross-match covers {cobertura} of the rows.",
        "f_mercado": "My market",
        "g_afinidad": "What works here and what doesn't",
        "g_afinidad_sub": "How many times the title did in {pais} what it would do if its success were spread evenly across the {paises} countries. The even spread is a convention: the Top 10 carries no per-country volume.",
        "eje_afinidad": "Times expected",
        "af_semanas_aca": "Weeks here",
        "af_semanas_mundo": "Weeks worldwide",
        "g_gemelos": "Markets to programme together",
        "g_gemelos_sub": "How much {pais}'s Top 10 overlaps each other market's, over the selected period.",
        "eje_solapamiento": "Shared Top 10",
        "mg_compartidos": "Titles in common",
        "g_curva_vida": "How long the push lasts",
        "g_curva_vida_sub": "Of every 100 titles entering the Top 10, how many are still there N weeks later. The axis is not the calendar: it is the title's age.",
        "eje_semana_vida": "Week since entering",
        "eje_supervivencia": "Still in the Top 10",
        "cv_titulos": "Cases (title × country)",
        "aviso_horas_globales": "Hours viewed is the global figure Netflix publishes. It is not broken down by country and does not respond to the filter.",
        "aviso_ranking": "The Top 10 is a rank, not a volume: #1 in Uruguay and #1 in the United States are not the same amount of anything.",
        "meta_publicado": "Published",
        "banda_sub_honesta": "How much what each country watches on Netflix matches what the rest of the world watches. <b>High own taste</b> = it watches things almost nobody else watches.",
        "f_region": "Quick pick",
        "ultima_actualizacion": "Last updated",

        # --- Categories ---
        "cat_films": "Films",
        "cat_tv": "TV",
        "proc_local": "Local",
        "proc_importado": "Imported",
        "proc_sin_dato": "No data",

        # --- Gauges ---
        "tablero_senales": "Signal board",
        "med_gusto": "Own taste",
        "med_alcance": "Most widespread title",
        "med_rotacion": "Top 10 turnover",
        "med_cobertura": "Data coverage",
        "medidores_pie": (
            "Own taste: how far a Top 10 drifts from what the world watches · "
            "Most widespread title: share of countries where it charted, not "
            "where it was #1 · Turnover: titles new since last week · Coverage: ranking "
            "rows with a known genre"
        ),
    "lam_4_referencia": (
        "<b>What to read it against.</b> {pais}'s median against the other "
        "{cuantos} markets is {mediana}. A similarity figure alone cannot be "
        "read: {alto} only means something next to that number."
    ),
    "lam_0_alcance": (
        "<b>What this is made of.</b> The weekly Top 10 Netflix publishes for "
        "{total} countries; it operates in more than 190. It is a <b>ranking, "
        "not a volume</b>: it says what came first, not how many people "
        "watched. Uruguay's #1 and Brazil's #1 weigh the same here, and that "
        "is deliberate — with no audience figures per country, one market one "
        "vote is the only split the data supports. The index is for "
        "<b>ranking</b> markets, not for reading its third digit. Read "
        "everything that follows that way."
    ),

        # --- Acts ---
        "tab_ahora": "What's being watched",
        "tab_ahora_sub": "A snapshot of the latest published week",
        "tab_gusto": "Global taste and local taste",
        "tab_gusto_sub": "How closely each country tracks the rest of the world",
        "tab_mercado": "Inside my market",
        "tab_mercado_sub": "What it watches, where it comes from, who it resembles",
        "tab_titulos": "The life of a title",
        "tab_titulos_sub": "How long they last, how far they travel",
        "tab_calidad": "Data quality",

        # --- KPIs ---
        "kpi_paises": "Countries with data",
        "kpi_titulos": "Distinct titles",
        "kpi_horas": "Hours viewed (global)",
        "kpi_gusto": "Average own taste",
        "kpi_semanas": "Weeks covered",
        "sin_comparable": "no comparable prior period",
        "sin_cambios": "no change",
        "vs_previo": "vs. previous window",

        # --- Charts ---
        "g_top_global": "Global Top 10 of the week",
        "g_top_global_sub": "By views: hours viewed over running time, the way Netflix ranks it. Before June 2023, by hours",
        "g_numero_uno": "Who leads in each country",
        "g_numero_uno_sub": "Films and series that were #1 in at least one country this week. Each country has two: one per list",
        "g_ranking_gusto": "Countries ranked by own taste",
        "g_ranking_gusto_sub": "1 = watches what nobody else does · 0 = watches exactly the global list. Both ends of the ranking and, highlighted, your selection; the number is its rank",
        "g_evolucion": "How own taste evolved",
        "g_evolucion_sub": "Rolling average. With more than six countries, the three highest and three lowest",
        "g_cuota_local": "How much of the Top 10 is home-grown",
        "g_cuota_local_sub": "Needs the TMDB match; computed on matched titles only",
        "g_permanencia": "The titles that lasted longest",
        "g_permanencia_sub": "Distinct weeks inside some country's Top 10",
        "g_alcance_horas": "Reach against hours viewed",
        "g_alcance_horas_sub": "Each dot is a title. Log scale on hours",
        "g_tabla_titulos": "Every title in the filter",
        "g_generos": "Which genres {pais} prefers",
        "g_generos_sub": "How much of its Top 10 carries each genre, against the average country. A title can have several, so they add up to more than 100%",
        "g_origen": "Where what {pais} watches comes from",
        "g_origen_sub": "Country of origin of what fills its Top 10, according to TMDB. In violet, its own",
        "g_tipo": "The index, split: films and series",
        "g_tipo_sub": "In {n} of {total} countries, films are more home-grown than series. Shown: where they part the most, and your market",
        "g_buscador": "Find a title",
        "g_buscador_sub": "Its full run since July 2021. Does not depend on the filters",
        "punto_mundo": "Average country",
        "eje_cuota_top10": "Share of the Top 10",
        "origen_otros": "{n} other countries",
        "tipo_un_solo": "Comparing takes both lists:<br>choose \"Films and TV\" under Content.",
        "rec_elegir": "Type a title…",
        "rec_paises": "Countries with the title in their Top 10",
        "rec_primeros": "Countries where it was #1",
        "rec_en_mercado": "Weeks in {pais}'s Top 10",
        "rec_mapa_hover": "Weeks: {n} · Best rank: #{mejor}",
        "rec_semana_1": "1 week",
        "rec_semanas_n": "{n} weeks",
        "rec_det_paises": "countries had it in their Top 10",
        "rec_det_semanas": "weeks, between {desde} and {hasta}",
        "rec_det_pico": "countries at once in its best week ({cuando})",
        "rec_det_uno": "countries where it reached #1",
        "rec_det_mio": "best rank in {pais}, over {n} weeks",
        "rec_det_nunca": "never entered {pais}'s Top 10",

        # --- Axes ---
        "eje_semana": "Week",
        "eje_pais": "Country",
        "eje_titulo": "Title",
        "eje_horas": "Hours viewed",
        "eje_vistas": "Views",
        "eje_puesto": "Rank",
        "eje_indice": "Own-taste index",
        "eje_paises": "Countries",
        "eje_semanas": "Weeks",
        "eje_alcance_pico": "Reach in its best week (% of countries)",
        "eje_horas_millones": "Hours viewed (millions)",
        "eje_categoria": "Type",
        "eje_genero": "Genre",
        "eje_anio": "Year",
        "eje_cuota": "Local share (%)",

        # --- Narrative ---
        "narrativa_titulo": "Insights and narrative",
        "narrativa_ia": "Write with AI",
        "narrativa_ia_no_disp": "No GEMINI_API_KEY: the summary uses rules",
        "narrativa_sin_mejor": "Nothing to highlight with this filter.",
        "narrativa_sin_alerta": "No warning signals with this filter.",
        "ver_pestana": "see",
        "narrativa_mejor": "MOST NOTABLE",
        "narrativa_alerta": "WORTH A CLOSER LOOK",
        "narrativa_fuente": "Text source",
        "fuente_reglas": "Generated by deterministic rules",
        "fuente_llm": "Written by Gemini from the aggregates",
        "ver": "see",

        # --- Data quality ---
        "calidad_titulo": "Traceability and coverage",
        "calidad_intro": (
            "Every number in this app comes from an identified public source. "
            "This tab exists so it can be audited without reading the code."
        ),
        "calidad_fuentes": "Where each piece comes from",
        "calidad_cobertura": "Enrichment coverage",
        "calidad_candidatos": "Candidate titles",
        "calidad_cruzados": "Matched titles",
        "calidad_limitaciones": "Known limitations",
        "col_paso": "Step",
        "col_fuente": "Source",
        "col_filas": "Rows",
        "col_obtenido": "Fetched",
        "col_metrica": "Metric",
        "col_valor": "Value",
        "fuente_al_dia": "current",
        "fuente_congelada": "not updating",
        "fuente_sin_fecha": "undated",

        # --- Caveats ---
        "aviso_top10": (
            "This is the Top 10, not the full catalogue. A title missing from "
            "a country's Top 10 is not a title nobody watched: it is a title "
            "with no data."
        ),
        "aviso_metodologia": (
            "Netflix does not publish how it counts a \"view\". Hours viewed "
            "are used exactly as published, with no recalculation."
        ),
        "aviso_solo_netflix": (
            "This is Netflix, not \"streaming\". Disney+, Prime Video and Max "
            "are absent, so this does not measure a country's screen "
            "consumption: it measures consumption inside one platform."
        ),
        "aviso_indice": (
            "0 = the country watches what the rest of the world watches · "
            "1 = it shares nothing. "
            "The own-taste index was built for this dashboard; it is not an "
            "industry standard. It compares countries with each other and with "
            "their own past, not against an external threshold."
        ),
        "aviso_denominador": (
            "Reach is divided by the countries with data that week, not by 94: "
            "Netflix added countries over time."
        ),
        "aviso_cruce": (
            "Genre, year and country of origin come from TMDB, matched by "
            "title. Whatever did not match is left without those fields and "
            "counted separately, rather than imputed."
        ),
        "aviso_fuente_vieja": (
            "Netflix publishes on Tuesdays. The latest available file is from "
            "{publicado}, {dias} days ago: the source may be lagging."
        ),

        # --- Empty states ---
        "sin_datos": "No data for this filter.",
        "sin_datos_ayuda": "Try widening the period or adding countries.",
        "sin_cruce": (
            "Not enough TMDB coverage for this view yet. Current coverage: "
            "{cobertura}."
        ),
    },
}

# Las categorías que publica Netflix, traducidas. La clave sigue siendo el
# valor crudo, así que filtrar por "Films" funciona en los dos idiomas.
CATEGORIA_ETIQUETA = {
    "es": {"Films": "Películas", "TV": "Series"},
    "en": {"Films": "Films", "TV": "TV"},
}

# Géneros de TMDB. Se piden en español (`language=es-ES`), así que el que hay
# que traducir es el inglés. Sin esta tabla, el modo inglés mostraba géneros en
# castellano: es el error exacto que se cometió en el proyecto anterior.
GENERO_EN = {
    "Acción": "Action", "Aventura": "Adventure", "Animación": "Animation",
    "Comedia": "Comedy", "Crimen": "Crime", "Documental": "Documentary",
    "Drama": "Drama", "Familia": "Family", "Fantasía": "Fantasy",
    "Historia": "History", "Terror": "Horror", "Música": "Music",
    "Misterio": "Mystery", "Romance": "Romance",
    "Ciencia ficción": "Science Fiction", "Película de TV": "TV Movie",
    "Suspense": "Thriller", "Suspenso": "Thriller", "Bélica": "War",
    "Guerra": "War", "Western": "Western",
    # Géneros que sólo existen del lado de series.
    "Action & Adventure": "Action & Adventure", "Kids": "Kids",
    "News": "News", "Reality": "Reality",
    "Sci-Fi & Fantasy": "Sci-Fi & Fantasy", "Soap": "Soap",
    "Talk": "Talk", "War & Politics": "War & Politics",
    # Las familias de `metrics.FAMILIA_DE_GENERO`.
    "Acción y aventura": "Action & Adventure",
    "Ciencia ficción y fantasía": "Sci-Fi & Fantasy",
    "Bélico y política": "War & Politics",
    "Familiar e infantil": "Family & Kids",
}

# De dónde vienen los títulos que no vienen de un mercado con Top 10.
ORIGEN_SIN_MERCADO = {
    "CN": ("China", "China"),
    "PR": ("Puerto Rico", "Puerto Rico"),
    "XC": ("Checoslovaquia", "Czechoslovakia"),
    "GH": ("Ghana", "Ghana"),
    "NP": ("Nepal", "Nepal"),
    "KH": ("Camboya", "Cambodia"),
    "LY": ("Libia", "Libya"),
    "CU": ("Cuba", "Cuba"),
    "KZ": ("Kazajistán", "Kazakhstan"),
    "NE": ("Níger", "Niger"),
    "ZM": ("Zambia", "Zambia"),
    "FO": ("Islas Feroe", "Faroe Islands"),
    "MD": ("Moldavia", "Moldova"),
    "PS": ("Palestina", "Palestine"),
    "PW": ("Palaos", "Palau"),
    "AZ": ("Azerbaiyán", "Azerbaijan"),
    "BW": ("Botsuana", "Botswana"),
    "GE": ("Georgia", "Georgia"),
    "XI": ("Irlanda del Norte", "Northern Ireland"),
    "BA": ("Bosnia y Herzegovina", "Bosnia and Herzegovina"),
    "IR": ("Irán", "Iran"),
    "CM": ("Camerún", "Cameroon"),
    "MK": ("Macedonia del Norte", "North Macedonia"),
    "SU": ("Unión Soviética", "Soviet Union"),
    "MM": ("Birmania", "Myanmar"),
    "BN": ("Brunéi", "Brunei"),
    "MR": ("Mauritania", "Mauritania"),
    "XG": ("Alemania Oriental", "East Germany"),
    "IQ": ("Irak", "Iraq"),
}

# Nombres de países: Netflix los publica en inglés. Sólo se traducen los que
# cambian de verdad; el resto se muestra tal cual, que es lo correcto.
PAIS_ES = {
    "Argentina": "Argentina", "Brazil": "Brasil", "Spain": "España",
    "Mexico": "México", "United States": "Estados Unidos", "France": "Francia",
    "Germany": "Alemania", "Italy": "Italia", "Japan": "Japón",
    "South Korea": "Corea del Sur", "United Kingdom": "Reino Unido",
    "Chile": "Chile", "Colombia": "Colombia", "Peru": "Perú",
    "Uruguay": "Uruguay", "Canada": "Canadá", "Australia": "Australia",
    "India": "India", "Indonesia": "Indonesia", "Thailand": "Tailandia",
    "Taiwan": "Taiwán", "Turkey": "Turquía", "Netherlands": "Países Bajos",
    "Belgium": "Bélgica", "Switzerland": "Suiza", "Portugal": "Portugal",
    "Poland": "Polonia", "Sweden": "Suecia", "Norway": "Noruega",
    "Denmark": "Dinamarca", "Finland": "Finlandia", "Greece": "Grecia",
    "Croatia": "Croacia", "Hungary": "Hungría", "Bulgaria": "Bulgaria",
    "Serbia": "Serbia", "Luxembourg": "Luxemburgo", "Malaysia": "Malasia",
    "Vietnam": "Vietnam", "Philippines": "Filipinas", "Singapore": "Singapur",
    "Egypt": "Egipto", "Morocco": "Marruecos", "South Africa": "Sudáfrica",
    "Saudi Arabia": "Arabia Saudita", "Czechia": "Chequia",
    "Romania": "Rumania", "Ukraine": "Ucrania", "Israel": "Israel",
    "New Zealand": "Nueva Zelanda", "Ireland": "Irlanda", "Austria": "Austria",
    "Bahamas": "Bahamas", "Bahrain": "Baréin", "Bangladesh": "Bangladés",
    "Bolivia": "Bolivia", "Costa Rica": "Costa Rica", "Cyprus": "Chipre",
    "Czech Republic": "Chequia", "Dominican Republic": "República Dominicana",
    "Ecuador": "Ecuador", "El Salvador": "El Salvador", "Estonia": "Estonia",
    "Guadeloupe": "Guadalupe", "Guatemala": "Guatemala", "Honduras": "Honduras",
    "Hong Kong": "Hong Kong", "Iceland": "Islandia", "Jamaica": "Jamaica",
    "Jordan": "Jordania", "Kenya": "Kenia", "Kuwait": "Kuwait",
    "Latvia": "Letonia", "Lebanon": "Líbano", "Lithuania": "Lituania",
    "Maldives": "Maldivas", "Malta": "Malta", "Martinique": "Martinica",
    "Mauritius": "Mauricio", "New Caledonia": "Nueva Caledonia",
    "Nicaragua": "Nicaragua", "Nigeria": "Nigeria", "Oman": "Omán",
    "Pakistan": "Pakistán", "Panama": "Panamá", "Paraguay": "Paraguay",
    "Qatar": "Catar", "Russia": "Rusia", "Réunion": "Reunión",
    "Slovakia": "Eslovaquia", "Slovenia": "Eslovenia", "Sri Lanka": "Sri Lanka",
    "Trinidad and Tobago": "Trinidad y Tobago",
    "United Arab Emirates": "Emiratos Árabes Unidos", "Venezuela": "Venezuela",
}

# Etiqueta de cada paso del manifest. Sin esto, la tabla de fuentes del panel
# de calidad mostraba la clave cruda del ETL en los dos idiomas.
PASO_ETIQUETA = {
    "es": {
        "ranking_paises": "Top 10 por país",
        "ranking_global": "Top 10 global",
        "enriquecimiento": "Género y origen",
    },
    "en": {
        "ranking_paises": "Top 10 by country",
        "ranking_global": "Global Top 10",
        "enriquecimiento": "Genre and origin",
    },
}


def t(clave: str, lang: str = "es", **fmt) -> str:
    """Devuelve el texto. Si falta la clave, lo dice en vez de romper."""
    idioma = TEXTOS.get(lang) or TEXTOS["es"]
    texto = idioma.get(clave)
    if texto is None:
        # Un KeyError acá tumbaría una salida entera de Shiny y dejaría la
        # tarjeta en blanco sin explicación. Es preferible que se vea.
        return f"⟨{clave}⟩"
    return texto.format(**fmt) if fmt else texto


def categoria_label(categoria: str | None, lang: str = "es") -> str:
    if categoria is None:
        return t("proc_sin_dato", lang)
    return CATEGORIA_ETIQUETA.get(lang, {}).get(str(categoria), str(categoria))


def genero_label(genero: str | None, lang: str = "es") -> str:
    if genero is None:
        return "—"
    if lang == "es":
        return str(genero)
    return GENERO_EN.get(str(genero), str(genero))


def pais_label(pais: str | None, lang: str = "es") -> str:
    if pais is None:
        return "—"
    if lang == "en":
        return str(pais)
    return PAIS_ES.get(str(pais), str(pais))


def origen_label(iso2: str, lang: str = "es") -> str:
    """El país de un código ISO de dos letras, que es lo que trae TMDB."""
    from src.geo import SIGLAS

    pais = next((p for p, s in SIGLAS.items() if s == iso2), None)
    if pais:
        return pais_label(pais, lang)
    es_en = ORIGEN_SIN_MERCADO.get(str(iso2))
    return es_en[0 if lang == "es" else 1] if es_en else str(iso2)


def paso_label(clave: str, lang: str = "es") -> str:
    return PASO_ETIQUETA.get(lang, {}).get(clave, clave)
