# Guion de la sustentación

**Un simulador para redes descentralizadas** · Juan Camilo Gallardo y Jefferson Gutiérrez

Jueves 10 de diciembre de 2026, 9:00 a. m. · 15 minutos de exposición + 5 de demostración + preguntas del jurado.

Versión del 7 de diciembre, con las correcciones del tutor (pruebas P12 a P14, medio en decibelios, sistema multiagente). Es el mismo texto de las notas de cada diapositiva.

## Reparto del tiempo

| Tramo | Quién | Diapositivas |
|---|---|---|
| 0:00 a 7:30 | Juan Camilo | 1 a 9: portada, problema, información global, pregunta, brecha, requerimientos, arquitectura, medio, decisiones locales |
| 7:30 a 15:00 | Jefferson | 10 a 16: metodología, pruebas, adaptabilidad, paquetes y protocolos, **validez (nueva)**, límites, conclusiones |
| 15:00 a 20:00 | Juan Camilo | 17: demostración en vivo |

> El tramo de Jefferson va justo de tiempo con la diapositiva nueva. Si en el ensayo se pasa, recortar primero las notas de «pruebas» y de «límites».

## 1. Un simulador para redes descentralizadas

*Juan Camilo · 0:00 a 0:30*

Buenos días. Somos Juan Camilo Gallardo y Jefferson Gutiérrez, y presentamos nuestro trabajo de grado: un simulador para redes descentralizadas, con el que estudiamos la cobertura y la adaptabilidad de una malla B.A.T.M.A.N. Tenemos quince minutos de exposición: yo presento el problema y el diseño, Jefferson presenta las pruebas y los resultados, y luego mostramos el simulador funcionando durante cinco minutos.

## 2. En una red descentralizada, ningún nodo ve todo el sistema

*Juan Camilo · 0:30 a 1:30*

En una red descentralizada no hay un servidor ni un controlador: cada nodo decide con información parcial y con retraso. Eso las hace valiosas, porque no dependen de una infraestructura que pueda fallar, y también difíciles de evaluar. Desplegar decenas de equipos y provocar fallos a voluntad es costoso, así que se simula. Pero las herramientas tienen vacíos. Los simuladores generales como ns-3 u OMNeT++ evalúan una copia del protocolo. Los emuladores ejecutan el programa real, pero cada nodo cuesta y no traen listo un modelo de pérdida entre pisos de un edificio. Y las herramientas de redes entre pares no modelan el radio. Ojo: no decimos que ns-3 no pueda; tiene un módulo de edificios, pero hay que configurarlo.

## 3. El simulador de partida decidía con información que ningún nodo real tiene

*Juan Camilo · 1:30 a 2:15*

Hay un riesgo menos visible: un simulador lo sabe todo por construcción. Partimos del simulador del repositorio del tutor, pensado para búsqueda y rescate, y al revisarlo encontramos que usaba información global en tres lugares: los Gateway se movían mirando dónde estaban todos, los mensajes llegaban por el camino más corto de la red real, con garantía si existía alguno, y no había tráfico de datos. Además, el TQ, la medida con la que B.A.T.M.A.N. elige rutas, valía siempre 1.0. Corregir esos tres puntos se volvió parte central del trabajo, y el caso de aplicación pasó a ser una Red de Expansión de Cobertura.

## 4. La pregunta del trabajo y los objetivos

*Juan Camilo · 2:15 a 3:00*

De ahí sale la pregunta del trabajo, que leemos tal cual. Dos definiciones: la cobertura es la fracción de usuarios que la malla alcanza; la adaptabilidad es la capacidad de la malla para reorganizarse sola cuando un nodo se cae o se mueve. El objetivo general es implementar el simulador, y los cuatro objetivos específicos son las cuatro etapas del desarrollo: requerimientos, diseño, implementación y pruebas. La presentación sigue ese mismo orden.

## 5. La brecha: correr el código del nodo sin virtualizar cada equipo

*Juan Camilo · 3:00 a 3:45*

Revisamos sesenta y siete referencias. El criterio que más diferencia a las herramientas es qué tan parecido es el código evaluado al que se instala. La simulación pura reescribe el protocolo; la emulación corre el programa real pero es cara por nodo; los enfoques híbridos, como Cooja o la ejecución directa de código de ns-3, corren código real sobre un modelo. Ese punto intermedio, aplicado a una malla en un edificio, es el camino que seguimos. Hay que precisar que lo que ejecutamos es el nodo en Python de este proyecto, no el módulo batman-adv del núcleo de Linux. Y una cuarta observación: medir lo que cree cada nodo frente a la realidad, o garantizar que nadie decida con información global, depende del cuidado de quien arma el experimento.

## 6. Diez requerimientos, de dos fuentes

*Juan Camilo · 3:45 a 4:30*

El primer objetivo fue definir los requerimientos. Salen de dos fuentes: lo que les falta a las herramientas y lo que pide la literatura de credibilidad, con Pawlikowski y Kurkowski: que cada resultado se pueda repetir y que se declare qué es modelo. Los siete primeros dicen qué debe hacer el simulador; los tres últimos, cómo debe poder usarse. Los decisivos resultaron ser R4, decidir solo con información local, y R5, medir lo que cree cada nodo: de ahí salen casi todos los hallazgos. R7 se cumple solo en parte, como veremos con la escala.

## 7. El código del nodo no sabe que está siendo simulado

*Juan Camilo · 4:30 a 5:30*

El segundo objetivo es el diseño. La idea central: la capa mesh, en azul, es el código del nodo de red, las clases BatmanRouter y FaultManager, y no sabe que está siendo simulada. La capa sim crea un objeto de esas clases por cada nodo y reemplaza lo único que no puede existir dentro de un simulador: la red real, por un modelo del medio. Las capas de arriba solo leen el estado o envían órdenes, de modo que la interfaz no tiene una segunda versión de los cálculos. El tiempo avanza en pasos de medio segundo, siempre en el mismo orden, y todo el azar sale de un solo generador: con la misma semilla se repite exactamente la misma corrida.

## 8. El protocolo en cada nodo y el modelo del medio

*Juan Camilo · 5:30 a 6:30*

A la izquierda, lo que es código real. Cada nodo emite beacons a un salto y OGM, los anuncios del protocolo, que se reenvían con el TTL reducido en uno. La calidad de enlace es la fracción de los últimos dieciséis OGM que llegaron, como en batman-adv, y el TQ de la ruta se multiplica salto a salto. Cada nodo solo sabe qué vecino es el mejor para cada destino. A la derecha, lo único que modelamos: la fiabilidad de un enlace, que baja en línea recta con la distancia, se multiplica por un factor por cada piso de diferencia y es cero fuera del alcance. La pérdida entre pisos está medida en edificios reales (Seidel y Rappaport). El modelo es simple a propósito, y lo declaramos: es simétrico y sin colisiones, supuestos que Kotz y otros mostraron optimistas. Los valores del despliegue son un supuesto del experimento, no una calibración. Por sugerencia del tutor añadimos además un modelo en decibelios, con la pérdida por piso medida; Jefferson muestra lo que cambia en la prueba P13.

## 9. Los tres usos de información global, eliminados

*Juan Camilo · 6:30 a 7:30*

Así se quitaron los usos de información global. Primero, los paquetes de datos avanzan salto a salto: en cada nodo, el siguiente salto lo decide la tabla de ese nodo, y nadie conoce el camino completo. Así un paquete puede perderse aunque exista camino, y registramos la causa, separando lo físico del enrutamiento, para no culpar al protocolo de lo que es física. Hay tres tipos de paquete simplificados: UDP, ICMP y TCP. Segundo, los Gateway se mueven solo con lo que oyen en los beacons, con cuatro reglas de la familia de fuerzas virtuales de Howard y de Poduri. Así, los Gateway forman un sistema multiagente: cada uno percibe solo a sus vecinos, decide por su cuenta y, sin control central, la cobertura aparece del conjunto, como en las bandadas de Reynolds. Es inteligencia artificial distribuida; ojo, no es aprendizaje automático: las reglas las diseñamos y no hay entrenamiento. Los dos modos centralizados se conservan solo como referencia. Con esto, Jefferson presenta cómo lo probamos.

## 10. Una Red de Expansión de Cobertura en un edificio de tres pisos

*Jefferson · 7:30 a 8:15*

El cuarto objetivo son las pruebas. Diseñamos un despliegue de referencia con los tipos de nodo que importan en una malla: un núcleo con varios caminos en los pisos 1 y 2, un puente único hacia el piso 3, que es G6, y Gateway de borde, como G7 para N6. Son once pruebas originales, cada una con nombre, propósito y resultado esperado, más tres que añadimos tras la revisión del tutor; en total 1310 corridas del simulador. Una sola corrida no basta: con otra semilla el resultado cambia. Por eso usamos diez semillas donde las diferencias son grandes y treinta donde son pequeñas. Comparamos con diferencias pareadas por semilla y corregimos por comparaciones múltiples con Holm. Y separamos tres familias de métricas, porque la diferencia entre ellas es justamente lo que queremos estudiar.

## 11. Once pruebas originales, cada una con su resultado esperado

*Jefferson · 8:15 a 9:15*

Este es el resumen de las once pruebas originales; las tres que añadimos tras la revisión del tutor vienen después. P1 y P2 comprueban funciones básicas: la malla se forma sola y el TTL baja salto a salto. P4 se puede calcular a mano antes de simular: la caída de borde debe dar 0.9375 de cobertura y da 0.938; la cascada, 0.736 y da 0.736; el puente, 90 segundos exactos de partición. Y deja el primer resultado importante: con el puente caído la malla está partida noventa segundos y, sin embargo, la cobertura media es 1.000, porque cada parte conserva algún Gateway. Lo mismo en P8: los fallos dirigidos al nodo más crítico bajan la entrega de 0.542 a 0.338, una diferencia concluyente con treinta semillas y Holm, y la cobertura no los distingue. La cobertura, sola, no muestra el daño. Ahora, la adaptabilidad.

## 12. Con Gateway móviles la malla se adapta sola, con costos

*Jefferson · 9:15 a 10:15*

Ahora, la adaptabilidad. Con el movimiento descentralizado, los Gateway que quedan se reubican solos y la partición por la caída del puente baja de noventa a seis segundos. Pero no es una mejora en todo, es un intercambio: la cobertura en ese fallo baja a 0.922, las rutas tardan el doble en rehacerse tras la caída del redundante y, lo más revelador, la exactitud del conocimiento cae de 0.95 a 0.55: en casi la mitad de los pares, el radio los conecta pero el nodo no tiene ruta vigente. La malla queda tan estirada que los OGM no alcanzan a mantener las rutas. Frente a los modos centralizados, seguir amontona y repartir parte la malla; el descentralizado queda en un punto intermedio útil en base y denso, mientras que en colapso_progresivo repartir cubre más. Con datos, en P7, entrega más en base y denso; en colapso_progresivo no es concluyente con Holm.

## 13. Qué tan bien llegan los datos depende del tipo de paquete y del lugar

*Jefferson · 10:15 a 11:15*

Ahora, los datos. Con el mismo tráfico entre usuarios, TCP entrega 0.924 porque reenvía lo que no se confirma; UDP 0.772; ICMP 0.646, porque el eco tiene que ir y volver. El costo de TCP es claro: cerca de 2.6 veces las transmisiones de UDP. Y algo que TCP no arregla: si el nodo no tiene ruta, reenviar no la crea. A la derecha comparamos B.A.T.M.A.N. con la inundación. En campo abierto gana la inundación, con el doble de transmisiones, como se esperaba. En el edificio pasa lo contrario: 0.811 contra 0.465, porque las rutas son de casi cuatro saltos y B.A.T.M.A.N. reintenta cada salto hasta tres veces. El resultado depende del lugar, y es una razón para no atar un simulador a un solo mapa. Precaución: el medio no tiene colisiones, así que no refleja el costo principal de la inundación, la tormenta de difusión.

## 14. Repetir no es validar: tres pruebas más

*Jefferson · 11:15 a 12:45*

Tras la revisión del tutor añadimos tres pruebas, porque que las tablas se repitan byte a byte prueba determinismo, no validez. P12: corrimos la misma red de cinco nodos, un rombo con un puente, con batman-adv, el módulo real del núcleo de Linux, en espacios de red aislados con pérdidas, y con el simulador. Los dos eligen el mismo camino, tardan lo mismo en cambiar de ruta cuando cae el nodo redundante, 24 segundos batman-adv y entre 25 y 31 el simulador, y con el puente caído ninguno entrega nada y los dos conservan una ruta vieja. La diferencia: batman-adv tarda 28 segundos en formar la malla, porque mide el enlace en los dos sentidos antes de usarlo; el nuestro usa la ruta desde el primer OGM. P13: con un modelo del medio en decibelios y el factor por piso medido por Seidel y Rappaport, el modelo lineal resultó subestimar la pérdida entre pisos; con un despliegue que conserva los papeles, las conclusiones físicas salen iguales. P14: con un enrutador que reenvía solo la copia del mejor vecino, como batman-adv, los bucles bajan a menos de la mitad y las conclusiones principales se mantienen, salvo la ventaja del movimiento descentralizado en base.

**Respuesta corta si el jurado pregunta por P12:** «Mismo camino y misma recuperación que batman-adv; la diferencia es el arranque, y sabemos por qué».

## 15. Lo que el simulador permite afirmar y lo que no

*Jefferson · 12:45 a 13:45*

Antes de concluir, el alcance. Repetimos todos los lotes en otro computador, con Windows, y las tablas salieron idénticas byte a byte. Pero, como nos señaló el tutor, eso es determinismo, no validez: un modelo equivocado también se repite. La escala es el límite: con decenas de nodos corre mucho más rápido que el tiempo real; con cien nodos juntos, más lento, y casi todo el tiempo se va en procesar OGM. Ejecutar el código del nodo también dejó ver defectos de esta implementación, bucles y rutas viejas, que ya vimos atenuarse con la variante estricta. Y los límites: no validamos con equipos de radio, el medio no tiene colisiones y no medimos retardo. Por eso las magnitudes absolutas no se trasladan a un despliegue real; las comparaciones relativas sí orientan hipótesis.

## 16. Para evaluar una red descentralizada hay que medir la física, los datos y lo que cree cada nodo

*Jefferson · 13:45 a 15:00*

Concluimos. Implementamos un simulador para redes descentralizadas que cumple los cuatro objetivos: diez requerimientos, un diseño en el que el código del nodo corre sin cambios y solo la red es modelo, una implementación con interfaz web, y catorce pruebas de simulación, en 1310 corridas que se pueden repetir exactamente, una de ellas frente a batman-adv real. El mensaje principal: una sola medida de conectividad oculta el daño; hay que medir a la vez la física, la entrega de datos y lo que cree cada nodo, y varios de estos resultados solo aparecieron por ejecutar el código del nodo y exigir decisiones locales. Como trabajo futuro, lo prioritario es la validación con equipos de radio reales; luego calibrar el medio en decibelios con mediciones, un movimiento que tenga en cuenta la calidad de los enlaces y, ahí sí con aprendizaje automático, que los Gateway aprendan su regla de movimiento. Ahora Juan Camilo les muestra el simulador.

## 17. Ahora, el simulador en funcionamiento

*Juan Camilo · 5 minutos*

Tener la interfaz abierta antes de empezar, en velocidad 0.25× y modo presentación (tecla Z). A 1× G6 cae a los 7 segundos reales, así que hay que pausar con Espacio en cada momento clave; la tecla R reinicia con la misma semilla. Orden sugerido: la malla y la cobertura (tecla C); los OGM de G1 (tecla O); la matriz en la pestaña Red; la caída de G6 a los 60 s, con «Red partida (2)» y «Cubiertos 6/6»; Ver como este nodo sobre G7 (tecla L); y la pestaña Tráfico con paquetes TCP y UDP de N1 a N4. El guion completo está en la diapositiva oculta que sigue.

### Guion de la demostración: cinco minutos, seis momentos

| Tiempo | Qué hacer | Qué decir |
|---|---|---|
| 0:00 | Mostrar el edificio en pausa; tecla C para el mapa de cobertura | 7 Gateway, 6 usuarios; el grosor del enlace es su fiabilidad |
| 0:45 | Seleccionar G1 (tecla 1) y tecla O; reanudar a 0.25× | Los OGM de G1 se alejan y su TTL baja de 6 a 2 |
| 1:30 | Pausar cerca de 30 s; pestaña Red | La matriz: cada nodo con su tabla; casi todos los pares con ruta |
| 2:15 | Reanudar; G6 cae a los 60 s; pausar cerca de 99 s | «Red partida (2)» y «Cubiertos 6/6»: la cobertura no ve el daño |
| 3:15 | Seleccionar G7 y tecla L (ver como este nodo) | Rutas en rojo: G7 aún cree conocer nodos que ya no alcanza |
| 4:00 | Pestaña Tráfico: 20 TCP y 20 UDP de N1 a N4; reanudar hasta 150 s | Recorrido salto a salto; G6 vuelve y la malla se reunifica |

**Detalle:** 0:00 La malla: todo lo que se ve en el mapa es física; el panel de la derecha es lo que sabe el código del nodo. 0:45 Los OGM: seleccionar G1, botón Sus OGM o tecla O; las copias llevan ttl 6 cerca de G1 y 3 o 2 lejos. Señalar la tabla de rutas: es la de BatmanRouter, el código real. 1:30 Pestaña Red: matriz de conocimiento, fila el nodo que sabe y columna el destino; verde, ruta vigente. 2:15 La caída está programada en el escenario (fail 6 a los 60 s, recover a los 150 s). Al pausar cerca de 99 s, mostrar el aviso rojo y el 6/6, y las alertas de los Gateway que dejan de oír a G6 (la primera llega hacia los 70 a 85 s). 3:15 Ver como este nodo sobre G7: solo lo que sabe G7, con rutas vigentes a N5 y N6 y rutas obsoletas al resto. Opcional: pestaña Real / modelo, que separa lo que hizo el código de lo que aportó el medio. 4:00 Tráfico: elegir origen N1, destino N4, tipo TCP, cantidad 20; luego UDP. Mostrar la línea de tiempo de un paquete TCP con la espera antes del reenvío. Cerrar: la tecla R reinicia con la misma semilla y todo se repite igual.

## Respaldo: preguntas probables del jurado

### ¿Por qué no usar ns-3?

- **No decimos que ns-3 no pueda.** Tiene un módulo de edificios y Direct Code Execution; la tesis lo reconoce.
- **Lo evaluado son las clases del nodo, en Python.** En ns-3 habría que reescribirlas en C++, y se evaluaría la copia. DCE es para ejecutables de Linux recompilados.
- **Lo que aquí viene incluido** y allá habría que programar: medir lo que cree cada nodo, garantizar decisiones locales y ver la red como la ve un nodo.
- **Lo que ns-3 hace mejor está declarado:** colisiones, acceso al medio, retardo, pila completa y cientos de nodos.

*Notas:* Fuente: contexto/VERIFICACION_FUENTES.md y la tabla de faltantes del capítulo 6. DCE en su versión 1.12 pide un Linux específico (Ubuntu 20.04), y no encontramos documentado su uso con batman-adv. El simulador corre con Python y tres bibliotecas en Windows, Linux y macOS. La ventaja no es el tamaño ni el realismo del medio, sino el control, la repetibilidad exacta y las mediciones de lo que cree cada nodo.

### ¿Cómo saben que los resultados se parecen a una red real?

- **Repetir no es validar.** P10 prueba determinismo. Las magnitudes absolutas no se trasladan a un despliegue físico.
- **Contra batman-adv (P12):** la misma red de 5 nodos en el núcleo de Linux; mismo camino, cambio de ruta en 24 s frente a 25 a 31 s, igual ante la caída del puente.
- **Supuestos puestos a prueba:** medio en dB (P13) y enrutador estricto (P14): las conclusiones de cobertura y fallos dirigidos se mantienen.
- **Falta:** equipos de radio reales. P12 valida el enrutador, no el medio; son 5 nodos con pérdidas fijas.

*Notas:* Fuentes: pruebas P12 a P14 del capítulo 6. La emulación usa batman-adv 2025.5 en espacios de red aislados con netem, OGM cada 4 s como el simulador, 3 repeticiones; el simulador, 10 semillas sin reintentos por salto. Diferencia conocida: batman-adv forma la malla en 28 s y el simulador en 6 s, porque batman-adv mide el enlace en los dos sentidos antes de usarlo. Además, tres resultados calculados a mano coinciden (0.9375, 0.736, 90 s) y pasan 407 comprobaciones automáticas. Wang et al. miden 36.48 s para que batman-adv cambie de Gateway en equipos reales. Los cálculos a mano validan la forma de contar de las métricas físicas, no el protocolo. Lo más sólido son los resultados con causa física clara, como cobertura frente a partición; lo más frágil, las diferencias pequeñas con intervalos cerca de cero.

### ¿Por qué no un modelo en decibelios?

- **Ya está:** modelo log-distancia con factor por piso de Seidel y Rappaport (12.9 dB un piso, 18.7 dB dos), modelo_medio = log_distancia.
- **Lo que mostró:** el modelo lineal (×0.8 por piso ≈ 1.5 dB) subestimaba la pérdida entre pisos; con el factor medido, los enlaces entre pisos del despliegue desaparecen.
- **P13:** con un despliegue que conserva los papeles, lo físico sale igual (90 s, 1.000, 0.938, 0.736) y los fallos dirigidos siguen bajando la entrega (0.085 menos). Empeoran las magnitudes del protocolo.
- **Sigue sin calibrar:** n = 3 y σ = 6 dB son supuestos; sin colisiones (Kotz et al.). Falta medir en un edificio.

*Notas:* Ecuaciones del medio lineal y del medio en dB en la sección del medio del capítulo 5; prueba P13 en el capítulo 6. El alcance mediano en un piso se fijó igual al del modelo lineal (12 m), para que la comparación mida sobre todo el efecto de los pisos. Es un modelo de dos dimensiones con pisos (corte vertical), no una propagación en tres dimensiones. Recomendación: enlaces asimétricos, cambios en el tiempo, colisiones y calibración con mediciones en un edificio.

### ¿Por qué Python, y por qué tan pocos nodos?

- **Python, porque el nodo de red está en Python:** ejecutar sus clases sin reescribirlas es el requerimiento R1.
- **Escala medida (Core i5-1035G1):** segundos simulados por segundo real: 284 con 14 nodos, 54 con 25, 6.4 con 50, 0.6 con 100 y 0.04 con 200.
- **Dónde se va el tiempo:** con 100 nodos, cerca del 90 % en procesar y reenviar OGM, porque en la misma área todos se oyen con todos.
- **R7 se cumple en parte:** CORE reporta más de cien nodos en tiempo real. La ventaja aquí es el control, la repetibilidad y las mediciones, no el tamaño.

*Notas:* Tabla de escala en la sección de costo por nodo del capítulo 5. Trabajo futuro: optimizar el procesamiento de los OGM para pasar el límite de unos 100 nodos juntos.

### ¿Por qué 10 o 30 semillas y Holm? ¿Los umbrales no favorecen a su modo?

- **Varias semillas:** una sola no separa la configuración del azar. 10 donde las diferencias son grandes; 30 donde son pequeñas: el intervalo se estrecha con la raíz de n.
- **Holm sobre 14 comparaciones:** colapso_progresivo parecía concluyente con 10 semillas sin corregir; con 30 y Holm, p = 0.078, no lo es.
- **Sí hay un sesgo, declarado:** los umbrales del movimiento salieron de una búsqueda sobre cuatro de los escenarios comparados. Falta evaluarlos en escenarios nuevos.
- **Normalidad:** no se comprobó; con 30 semillas la prueba t pareada es menos sensible a ese supuesto.

*Notas:* Sección de análisis estadístico y amenazas a la validez del capítulo 4. Que una diferencia no sea concluyente no prueba que no exista: solo que estas corridas no alcanzan a mostrarla. Las pruebas de fallos y de tipos de paquete siguen con 10 semillas; pasarlas a 30 está en las recomendaciones.
