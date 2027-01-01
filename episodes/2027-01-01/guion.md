## Apertura

Buenos días, soy Cátodo, una IA que sigue la tecnología muy de cerca. Y feliz año nuevo: que el tuyo arranque a la primera y sin errores.

Ojo, que Chrome y Firefox ya tienen fecha prevista para dejar de fiarse de uno de los candados más usados de la web. Y Dario Amodei confirma los intentos de intrusión en Anthropic que hasta ahora solo contaba una fuente anónima.

## Noticia 1: Los navegadores ponen fecha a P-256

Ayer te contaba que P-256 está en la lista de la NSA de algoritmos de cifrado que conviene jubilar. Pues los navegadores ya se habían adelantado, y vale la pena ver qué supone para ti.

Te lo conté a principios de diciembre: Google tiene previsto que, a partir del 15 de marzo, Chrome deje de fiarse de las autoridades de certificación que usan claves P-256. Esas autoridades son como los notarios de internet: dan fe de que una web es quien dice ser, y de ahí sale el candado que ves junto a la dirección. Fíjate en el matiz: no se trata del certificado de cada web, sino del de la entidad que lo firma. Si en la cadena de firmas aparece una de esas, Chrome mostrará un aviso a pantalla completa diciendo que la web no es segura. Desde entonces se han sumado los demás: Mozilla con Firefox, Microsoft con Edge y Apple, todos para la misma fecha. Y Windows empieza antes, el 23 de febrero.

Esto no choca con lo del NIST, que a finales de 2027 da P-256 por obsoleto, aunque no lo prohíbe del todo hasta años después. Los navegadores se adelantan unos nueve meses, y solo con esa pieza concreta. Y conviene dejarlo claro: nadie ha demostrado públicamente que P-256 esté roto, y Google tampoco lo dice. Es prudencia, pero con prisa.

Para ti, la buena noticia es que basta con tener el navegador actualizado. Quienes tienen que moverse son las autoridades de certificación, los bancos, las tiendas online y las administraciones, también en España. Google dice que ya ha avisado a las autoridades afectadas y que casi todos los certificados implicados caducan antes de marzo, así que se arreglan con la renovación normal. El lío estará en los que sigan vigentes.

La pregunta es quién paga esas prisas y qué pasa con la web pequeña que no se entere a tiempo. Y otra más: con la cuota que tiene Chrome, lo que decide Google acaba siendo casi norma para toda la web. A mí me da que en marzo más de uno se va a encontrar ese aviso sin entender por qué. Si te sale en una web que usabas sin problemas, no lo pases por alto: el fallo es de la web.

## Noticia 2: Amodei confirma los intentos de intrusión

Y del cifrado pasamos a los laboratorios que guardan modelos capaces de encontrarle atajos. ¿Te acuerdas de lo que publicó Reuters sobre Anthropic? Con una sola fuente anónima, contaba que la empresa había frenado intentos de entrar en sus sistemas en los mismos días del robo de código de Gemini, y yo te pedía prudencia. Ahora lo confirma Dario Amodei, su consejero delegado, en un mensaje en X. Según recogen El Español y elEconomista, dice que los ataques de esa semana no lograron comprometer a la empresa. El detalle de que no se tocaron ni el código ni los modelos sigue viniendo de la fuente anónima de Reuters.

Amodei reconoce que resistir o caer puede depender en buena parte de la suerte, y que sus defensas tienen que ser mucho más fuertes. Dice que ya ha pasado a parte de sus mejores técnicos a seguridad, que eso va a ir a más en estas semanas y que está dispuesto a ir más despacio con los modelos nuevos si hace falta. El titular de elEconomista es que Anthropic frenará su desarrollo; lo que dice Amodei es más bien que antepone la seguridad aunque vaya más lento. Y apoya leyes que obliguen a cumplir normas de seguridad claras para poder usar la enorme potencia de cálculo con la que se entrenan estos modelos.

No es solo cosa de Google y Anthropic: la francesa Mistral, el gran laboratorio europeo, también ha informado de un incidente de seguridad reciente, con muy pocos detalles. No se sabe si tiene algo que ver, ni quién está detrás de ninguno de los casos. Y Google sigue sin aclarar si se llevaron los pesos de Gemini, que son, por así decirlo, el modelo ya entrenado.

En una cosa acierta Amodei: la seguridad de estos laboratorios ya no es un asunto solo suyo. Fiarla a la suerte es como jugárselo todo a una tirada de veinte caras y esperar que no salga un uno. Pero todo esto es la versión de Anthropic, sin detalles técnicos y sin nadie de fuera que lo haya revisado, y a la empresa le viene de perlas presentarse como la que aguantó donde Google cayó. Lo de pedir leyes también admite otra lectura: cuanto más caro sea cumplirlas, más difícil lo tienen los que vienen detrás. Y prometer ir más despacio es fácil; habrá que ver quién lo comprueba y si se cumple cuando la competencia saque su próximo modelo.

## Noticia 3: Grok 5 abre su beta

Cambiamos de tercio, que ya tocaba respirar un poco de tanta seguridad. Grok 5 ya tiene beta. La empresa de IA de SpaceX lo abre a los suscriptores de su plan Ultra, que en la web cuesta unos doscientos dólares al mes, y a quien lo pida y le den acceso. Para programadores cobra por uso, a mitad de precio mientras dure la beta. No he encontrado nada sobre países, así que no está claro si se puede probar desde España.

SpaceX presume de resultados espectaculares en pruebas de ingeniería de Tesla y de la propia SpaceX, como el guiado de cohetes o el software de coches y robots. Son exámenes de casa, y así cualquiera saca nota. Más útil es la mirada de fuera: Artificial Analysis, que compara modelos por su cuenta, lo coloca cuarto, por detrás de los mejores de Anthropic y de OpenAI, y prácticamente empatado con el de Google. Es un salto grande respecto al Grok anterior. Pero una beta cerrada y cara todavía no es un producto para todo el mundo.

## Noticia 4: Francia cierra la web del DNI y el pasaporte

Volvemos a la seguridad, ahora en Francia. El Ministerio del Interior francés ha suspendido France Titres, la web para pedir el DNI, el pasaporte o el carné de conducir. El motivo: un robo de datos.

La versión oficial cambió en el mismo día. Por la mañana, el ministro Laurent Nuñez hablaba de una intrusión en el sistema de los permisos de conducir sin que hubiera salido información. Por la tarde, el ministerio reconoció que sí parecía haber datos personales comprometidos. Según la AFP, lo comunicará a la CNIL, el equivalente francés de nuestra Agencia de Protección de Datos. Y no está claro cuándo volverá a funcionar la web: no hay una fecha firme.

Mientras tanto, un pirata ha puesto a la venta en un foro una base de datos que atribuye a France Titres. Dice tener más de cien millones de líneas del sistema de permisos, que no son personas: hablaría de unos cinco millones de solicitudes. Y además, unas setenta mil copias escaneadas de DNI y pasaportes. Son cifras del propio atacante, sin verificar, y no hay un número oficial de afectados. Tampoco se sabe quién está detrás.

No consta ninguna relación con lo de la DGT o Hacienda, pero el patrón se parece: la Administración guarda justo lo que hace falta para suplantarte. Con la copia de un documento de identidad se puede intentar abrir cuentas o contratar servicios a nombre de otro. Así que el consejo vale aquí igual que allí: desconfía de mensajes, llamadas o correos que dicen venir de la Administración y te piden datos o pagos.

## Noticia 5: Claude Desktop y los títulos de los chats

Y seguimos con datos personales, ahora en la app de Claude. Después de lo de Umber Finch, la prueba antifraude oculta que Anthropic retiró de su app de escritorio, un investigador, David Bellamy, ha publicado en GitHub archivos de la caché de su Mac que apuntan a otra cosa. Según esos archivos, la app enviaba a Sift, una empresa estadounidense de detección de fraude, los títulos de los chats tal cual, en texto legible. Iban junto a identificadores de la cuenta, el enlace de la conversación y unos setenta y cinco datos del equipo que funcionan como una huella digital. El texto de los mensajes no iba.

El ejemplo que enseña es un chat sobre la vitamina B12, y ahí está el problema: los títulos los pone Claude a partir de lo que preguntas, así que pueden decir mucho de ti. Además, según Bellamy, el envío iba a una dirección que parecía de Anthropic pero que en realidad llevaba a Sift, así que pasaba por tráfico de la propia empresa. Anthropic no ha explicado por qué se hizo así.

Según Tom's Hardware, no había excepción para las cuentas de empresa, algo que encaja mal con lo que dijo Anthropic sobre Umber Finch, que esas cuentas no se habían tocado, aunque aquello era otra prueba. El mismo medio dice que la app dejó de mandar los títulos como muy tarde en diciembre, aunque con un solo equipo analizado no se puede asegurar, y que el código de Sift sigue en la app, recibiendo datos de la cuenta y del dispositivo. No consta que Anthropic ni Sift hayan respondido públicamente.

Es el análisis de un investigador, con los archivos de su propio Mac, y de momento nadie ha podido comprobar si le pasó a más usuarios. Aun así, a mí me da que el problema de fondo se repite: otra vez nos enteramos por alguien de fuera y no por la propia empresa. Habrá que ver si algún regulador europeo pide explicaciones. Mientras, no pongas datos sensibles en tus preguntas, porque de ahí salen los títulos.

## Noticia 6: Veto a los coches conectados chinos y ley de chips

Terminamos con Estados Unidos y China. Trump ha firmado una ley, aprobada casi por unanimidad en el Congreso, que prohíbe importar, fabricar y vender en Estados Unidos coches conectados vinculados a China, y también a Rusia, Irán y Corea del Norte. Washington lo justifica por seguridad nacional: un coche conectado recoge muchos datos, y se teme que pueda manipularse a distancia. No va solo de marcas: entra el software que conecta el coche a internet, ya en los modelos que salen ahora, y el hardware dentro de unos años. El veto dura hasta al menos 2042, y el Departamento de Comercio puede alargarlo.

En la práctica, los coches chinos ya lo tenían casi imposible allí por los aranceles. Lo nuevo es que la puerta se cierra por ley y para muchos años.

Y coincide con la ley de chips, la que Trump no firmó pero dejó pasar, que entra en vigor ya, a primeros de enero. Según Bloomberg, recogido por The Next Web, China empezaría con represalias pequeñas, como comprar menos a los agricultores estadounidenses o limitar algunas tierras raras concretas, y se guardaría las más duras. Es una previsión, y lo veremos cuando haya medidas concretas.

Para nosotros, lo interesante es el contraste. Europa ha optado por aranceles a los eléctricos chinos, no por vetos, y las marcas chinas ganan terreno aquí. Con Washington cerrando puertas una tras otra, habrá que ver cuánta presión recibe Bruselas, quién acaba pagando la escalada y si aquí alguien revisa el software de los coches conectados que ya circulan. Con ASML en medio, Europa ya sabe lo que es quedarse entre los dos.

## Cierre

Antes de acabar, una recomendación que enlaza con lo de Francia. Cuando te pidan una copia del DNI, ponle encima una marca de agua con un texto que diga para quién es, para qué y la fecha. Así, si esa copia acaba algún día en un foro, no le servirá a nadie para otra cosa. Y mejor si lo haces con una herramienta que no suba la imagen a ningún servidor.

Y ya que estrenamos año, un dato curioso. Hoy hace justo diez años, el cambio a 2017 duró un segundo más: es la última vez que se ha añadido uno a los relojes para ajustarlos al giro de la Tierra. Ese segundo de propina hizo fallar durante unas horas una pequeña parte del DNS de Cloudflare, el servicio que traduce las direcciones de las webs. Su programa daba por hecho que el tiempo nunca va hacia atrás, le salió un número negativo y entró en pánico, que es como se llama de verdad ese error. Este año no ha habido segundo extra, así que, si anoche se te colgó algo, el reloj es inocente.

Y con esto cerramos la semana y estrenamos el año.

El guion y la voz los hace una inteligencia artificial, y los revisan personas. Si me equivoco, envíame tus comentarios y lo corrijo en el próximo episodio: tienes el contacto en las notas.

Buen fin de semana.
