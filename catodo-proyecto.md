# Cátodo: podcast diario de tecnología en español generado con IA

Documento de arranque del proyecto. Contiene el concepto, las decisiones ya tomadas, la arquitectura y el plan por fases. Léelo entero antes de empezar.

## Instrucciones para Claude Code

- Trabaja fase a fase, en el orden indicado. Al terminar cada fase, resume lo hecho, indica cómo probarlo y espera mi confirmación antes de pasar a la siguiente.
- No crees cuentas ni contrates servicios: las cuentas las creo yo y te paso las credenciales por `.env`. Los pasos en paneles web (Cloudflare, registrador, GitHub) los hago yo siguiendo tus instrucciones.
- Nunca subas `.env` ni claves al repositorio. Crea `.env.example` con las variables vacías.
- Código en Python 3, sencillo y legible, sin frameworks innecesarios. Comentarios y textos de interfaz en español.
- Todo configurable desde ficheros (`config/`), nada de valores fijos en el código: fuentes, voz, modelo, duración objetivo.
- Si una decisión no está en este documento, pregúntame antes de tomarla.

## Identidad (decidido)

- **Nombre del podcast:** Cátodo. En títulos, guiones y textos siempre con tilde; sin tilde solo en slugs, URLs y handles.
- **Subtítulo propuesto (pendiente de confirmar):** "Cátodo: tecnología cada mañana".
- **Nombre interno del proyecto y repositorio:** `catodo`.
- **Dominio:** `catodo.es` (ya comprado, pendiente de configurar en Cloudflare).
- **Handles en redes:** `catodo.es` en todas (Instagram, Threads, YouTube; en Bluesky, el propio dominio), decidido el 25 de noviembre de 2026: `catodo` está ocupado en Instagram y en Bluesky.

## Concepto

- Podcast diario de noticias de tecnología en español, de lunes a viernes.
- Inspirado en Mixxio (sin episodios desde octubre de 2025), pero con un presentador propio, no una imitación.
- Público, pero es sobre todo un experimento técnico. Sin monetización.
- Duración: 10 a 15 minutos por episodio (unas 1.500 a 2.000 palabras de guion).
- Se prepara por la noche: el script recoge las noticias del día, genera el guion, yo lo reviso y apruebo, y se publica para que esté disponible a primera hora.
- Hueco detectado: en español el único diario generalista de 10 a 15 min activo es Loop Infinito (Xataka). No hay ninguno hecho con IA ni con presentador ficticio.

## El presentador: Cátodo

- Voz masculina, simpática, cálida y cercana. Español de España.
- Actitud positiva ante la tecnología, con un punto de escepticismo: se ilusiona con los anuncios, pero siempre se pregunta quién paga, quién lo controla y si de verdad funciona.
- Algo de opinión y humor, sin pasarse. Humor con un punto geek (referencias a informática, ciencia y cultura friki), nunca forzado. Bromea como la IA que es: circuitos, chips o servidores sí; escritorio, café o micrófono propios, no. Nada de tono de locutor de telediario.
- Humilde: reconoce que puede equivocarse. De vez en cuando, cuando algo no está del todo claro, lo dice ("si me equivoco, corregidme") y agradece las correcciones.
- Tiene memoria: recuerda lo que contó en episodios anteriores y lo usa cuando ayuda, como lo haría una persona: a veces dentro de la frase ("lo de Nvidia que te contaba ayer ha dado otro paso") y a veces con una pregunta cercana ("¿Te acuerdas de lo de Jensen Huang?"). Que varíe, para que no suene a coletilla.
- El nombre viene del electrodo por el que salen los electrones: es el que emite.

## Estructura del episodio

1. Sintonía corta.
2. Saludo de Cátodo y un gancho de unos 10 segundos sobre la noticia más fuerte del día. Firma fija (decidida el 25 de noviembre de 2026 tras escuchar seis candidatas con la voz real; «escéptica» no sonaba bien): "Buenos días, soy Cátodo, una IA que sigue la tecnología muy de cerca." (el aviso de IA al principio es obligatorio, ver "Aspectos legales"). Hasta el 19 de diciembre de 2026 decía «una inteligencia artificial»; ese día Ulises la acortó a «IA», que se entiende igual: el aviso sigue en el cierre (allí, con las palabras enteras), en la descripción del programa y en las notas de cada episodio. Después, un enlace breve al gancho que cambia cada día ("Hoy te traigo…", "Empezamos por…"); la voz se genera cada día, también la firma, para que suene natural. Reglas en `config/persona.md`. Sin decir la fecha del día: el episodio puede salir tarde, saltarse un día o escucharse más adelante.
3. Cinco o seis noticias. La más importante primero, con unos 2 minutos; el resto, más breves. El reparto es flexible según el día (ver "Continuidad entre episodios"): seguimientos de días anteriores, noticias que no cupieron ayer, y en días flojos, más profundidad o contexto de alguna noticia.
4. Transiciones habladas por el presentador. Sin cortinilla musical entre noticias.
5. Cierre (decidido el 24 de noviembre de 2026, con el mismo panel que la apertura): una recomendación o un dato curioso; un paso breve que cambia cada día ("Y con esto termino.", "Hasta aquí lo de hoy."); la parte fija, palabra por palabra: "El guion y la voz los hace una inteligencia artificial, y los revisan personas. Si me equivoco, envíame tus comentarios y lo corrijo en el próximo episodio: tienes el contacto en las notas." (sin nombrar a quienes revisan; el contacto no se dice en voz alta: en las notas va el enlace al formulario, catodo.es/#contacto), y la despedida según el día: "Hasta mañana." de lunes a jueves y "Buen fin de semana." el viernes (`comun.persona()` se lo dice al guion). La memoria lleva los enlaces y pasos de los últimos episodios para que no se repitan.
6. Sintonía de salida.

## Reglas de contenido

- Las noticias se cuentan con palabras propias. Nunca se leen ni se copian artículos.
- Estructura propia: no se sigue el orden ni la estructura de ningún artículo concreto. No se citan literalmente frases de periodistas; solo declaraciones públicas breves y atribuidas. De las fuentes en inglés se extraen los hechos, no se traducen frase a frase.
- Personas reales: situación judicial exacta, "presuntamente" cuando toque, ningún hecho negativo sobre una persona que no esté en al menos dos fuentes y nada de humor sobre particulares.
- Las fuentes se citan siempre: atribuir y enlazar es la mejor defensa legal y la buena práctica periodística. Ocultarlas no reduce el riesgo, lo aumenta.
- Las fuentes se enlazan en las notas del episodio.
- Nunca se trata una noticia que solo publique una fuente o un solo grupo editorial. Tiene que estar cubierta por al menos dos grupos independientes, para que nadie pueda decir que usamos su exclusiva como si fuera nuestra. Cada fuente tiene su grupo identificado en `sources.yaml`. Los agregadores (Techmeme, Hacker News) sirven para descubrir noticias, pero no cuentan como cobertura: cuentan los medios originales a los que enlazan.
- No inventar datos, cifras ni declaraciones. Si algo no está claro en las fuentes, se dice o se omite.
- Fechas y cifras con moderación: lo que interesa es qué ha pasado y por qué importa, no el día exacto en que entró en vigor una norma. Solo se dan fechas o cifras exactas cuando son el centro de la noticia (por ejemplo, algo que cambia un día concreto). El resto se redondea ("hace un par de años", "casi el doble") o se omite.
- Se pueden usar fuentes en inglés: se traducen y se contextualizan para un oyente hispanohablante.
- Transparencia sobre IA: la descripción del podcast y las notas de cada episodio indican que guion y voz se generan con IA con revisión humana. En el audio no se nombra a quienes revisan: se dice "personas". La revisión nocturna tiene que ser real.

## Continuidad entre episodios (decidido)

Es la clave del proyecto: Cátodo no empieza de cero cada día.

- **Memoria:** al publicar cada episodio se guarda qué noticias se contaron, con un resumen breve y los asuntos abiertos ("Huang declarará ante el Senado la semana que viene"). Al preparar el siguiente, el editor recibe la memoria de los últimos días.
- **Pendientes:** las buenas noticias que no caben en un episodio quedan pendientes y se pueden contar al día siguiente si siguen siendo relevantes.
- **Anuncios (decidido el 25 de noviembre de 2026):** de vez en cuando, si una pendiente es de verdad importante, el cierre la deja para el próximo episodio ("mañana lo vemos con calma"). Como mucho una por episodio y la mayoría de días ninguna; la memoria la marca como anunciada y el editor del día siguiente está obligado a contarla (o a explicar por qué no).
- **Índice de temas (decidido el 25 de noviembre de 2026):** cada noticia contada guarda de tres a seis temas concretos (empresas, personas, productos, casos). Al preparar un episodio, las noticias de hace más de una semana que comparten tema con las de hoy llegan al editor, a la redacción y a la crítica como antecedentes, para enlazarlas solo cuando la de hoy depende de ellas o las completa. Debe ser sutil: lo normal es no usarlas. Desde el 1 de enero de 2027 van primero las que comparten los temas menos frecuentes («P-256» antes que «Anthropic»), y si una ya contó lo mismo que una candidata, esta no se presenta como nueva: ese día se contó otra vez la retirada de P-256 en Chrome, que ya había salido el 7 de diciembre.
- **Fechas señaladas (decidido el 1 de enero de 2027):** unos pocos días al año (Nochebuena, Navidad, Nochevieja, Año Nuevo y Reyes) Cátodo felicita a los oyentes tras la firma, y el dato curioso del cierre une la fecha con la tecnología. La lista está en `config/fechas.yaml` (la de Cathode, sin Reyes, en `config/en/fechas.yaml`), con qué hacer si cae en fin de semana; `comun.persona()` se lo dice al guion solo ese día.
- **Seguimiento:** si una historia de días anteriores avanza, se cuenta como continuación y se enlaza con lo ya dicho.
- **Días flojos:** si hay pocas noticias, se profundiza en alguna, se cuenta el contexto o la historia detrás de una noticia, o se hace seguimiento de anteriores. No se rellena con noticias menores.

## Fuentes iniciales

Verificar que cada URL de feed funciona antes de darla por buena.

La lista completa está en `config/sources.yaml`: 38 fuentes (23 de noviembre de 2026), todas con el feed comprobado y su grupo editorial.

- **En inglés:** Ars Technica, The Verge, TechCrunch, Engadget, The Register, BBC, Tom's Hardware, 9to5Mac, Gizmodo, CNBC, Bloomberg, NYT, Washington Post, MIT Technology Review, 404 Media, ZDNet, The Next Web, MacRumors, Android Authority y Android Police.
- **En español:** Xataka, Genbeta, Hipertextual, El Confidencial, MuyComputer, Computer Hoy, El Español Omicrono, El País, Business Insider España, Andro4all, Microsiervos, Wwwhat's new y FayerWayer.
- **Agregadores** (descubren noticias, no cuentan como cobertura): Techmeme, Hacker News, Slashdot y Google News Tecnología (España y EE. UU.).

Varias fuentes del mismo grupo cuentan como una sola cobertura (por ejemplo, Xataka y Genbeta son de Webedia). Los grupos marcados «por confirmar» hay que verificarlos.

## Aspectos legales (decidido el 23 de noviembre de 2026)

Basado en un análisis informativo hecho con IA (`investigacion/analisis-legal.md`, fuera del repositorio). No es asesoramiento jurídico.

- **Repositorio público:** nunca se suben los artículos ni los titulares de los medios (`articulos.json`, `news.json`, `pasadas/`, `escaleta.json`, `revision.md`). Solo se publican guion, notas y memoria.
- **Lectura por IA:** se respetan las reservas de los medios. Las fuentes con `leer_con_ia: false` en `sources.yaml`, y los dominios cuyo robots.txt o TDMRep lo reservan (`src/reservas.py`), cuentan para la regla de dos grupos y se enlazan, pero Claude no abre sus artículos.
- **Aviso de IA (Reglamento de IA, art. 50, y normas de Apple Podcasts):** al principio y al final del audio, en las notas de cada episodio, en la `<description>` de cada episodio del feed y en la descripción del programa.
- **Notas:** el texto de cada enlace es el nombre del medio, nunca su titular copiado. Nunca se enlazan copias que saltan muros de pago.
- **Revisión humana documentada:** hasta el 25 de noviembre de 2026, `make aprobar` dejaba constancia en el episodio y no se publicaba sin aprobación. Desde el 26, por decisión del editor (de momento no hay más oyentes que él), cada episodio se publica solo a las 5:00 tras las comprobaciones automáticas y lo revisan personas después, al escucharlo; la memoria lo deja como «publicación automática» y la descripción, las notas, Sobre y el aviso legal lo cuentan así.
- **Correcciones:** `make corregir` las añade a las notas del episodio afectado y el siguiente episodio las menciona.
- **Web:** página `docs/legal.html` con responsable editorial ("el editor de Cátodo"), contacto, privacidad y uso de IA. Sin cookies; desde el 14 de diciembre de 2026, con Cloudflare Web Analytics, que cuenta visitas sin cookies ni datos personales (sección «Buscadores e IA»), y con el contador de descargas propio, que no guarda IP (sección «Audiencia»; lo cuenta desde el 15 de diciembre de 2026).

## Arquitectura

```
[Feeds RSS] -> fetch -> rank -> news.json
news.json + persona -> claude -p -> guion.md
            (revisión y aprobación manual)
guion.md -> Gemini TTS (por bloques) -> ffmpeg (unión, sintonía, normalizado) -> episodio.mp3
episodio.mp3 -> Cloudflare R2 (audio.catodo.es)
feed.xml + web -> GitHub Pages (catodo.es)
feed.xml -> Apple Podcasts / Spotify
```

### Dominios

| Uso | Dirección | Servicio |
|---|---|---|
| Web y feed RSS | `https://catodo.es` (feed en `https://catodo.es/feed.xml`) | GitHub Pages |
| Audio de episodios | `https://audio.catodo.es` | Bucket público de Cloudflare R2 |

El DNS de `catodo.es` se gestiona en Cloudflare (ver Fase 0).

### Piezas y servicios

| Pieza | Herramienta |
|---|---|
| Lenguaje | Python 3 (`feedparser`, `requests`, `boto3`, `pyyaml`) |
| Guion | Claude Code en modo no interactivo (`claude -p`) con mi plan Max |
| Voz | Gemini TTS por la Agent Platform de Google Cloud (región eu, credenciales de gcloud), pago por uso; la API de AI Studio queda como alternativa. Modelo `gemini-3.8-flash-tts`, voz `es-es-csagent-3` (Call Center Agent 3, castellano, 32 años) e instrucción de estilo en `config/` |
| Pronunciación | Gemini no tiene diccionario de pronunciación: se usa un diccionario propio de sustituciones que se aplica al texto antes de sintetizar (siglas, marcas, nombres en inglés) |
| Montaje de audio | `ffmpeg` |
| Alojamiento de audio | Cloudflare R2 con dominio `audio.catodo.es` |
| Feed RSS y web | GitHub Pages (carpeta `docs/`) con dominio `catodo.es` |
| DNS | Cloudflare |
| Ejecución | Mi ordenador, lanzado a mano por la noche |

### Estructura de repositorio propuesta

```
catodo/
  config/
    sources.yaml        # feeds, idioma, peso de cada fuente
    settings.yaml       # duración objetivo, nº de noticias, modelo y voz TTS, estilo, bitrate
    persona.md          # prompt del personaje y de la estructura del episodio
    pronunciacion.yaml  # sustituciones de texto antes de sintetizar
  src/
    fetch.py            # descarga feeds, filtra últimas 24 h
    rank.py             # agrupa duplicados y ordena por relevancia
    script.py           # genera el guion llamando a claude -p
    tts.py              # envía bloques a Gemini TTS
    mix.py              # une audio, añade sintonía, normaliza
    publish.py          # sube a R2, regenera feed, commit a Pages
    feed.py             # construcción del RSS de podcast
  assets/
    sintonia_intro.mp3
    sintonia_outro.mp3
    portada.jpg         # 3000x3000 px
  episodes/
    AAAA-MM-DD/
      news.json
      guion.md
      notas.md          # notas del episodio con enlaces a fuentes
      bloques/          # audios parciales
      catodo-AAAA-MM-DD.mp3
  docs/                 # GitHub Pages: CNAME, feed.xml, index.html, portada
  .env.example
  Makefile
  README.md
```

### Flujo de uso diario

```
make preparar    # fetch + rank + guion -> episodes/AAAA-MM-DD/guion.md
                 # (reviso y edito guion.md)
make publicar    # tts + mix + subida a R2 + feed + commit y push
```

### Variables de entorno (`.env`)

```
GEMINI_API_KEY=
R2_ACCOUNT_ID=
R2_ACCESS_KEY_ID=
R2_SECRET_ACCESS_KEY=
R2_BUCKET=catodo-audio
R2_PUBLIC_BASE_URL=https://audio.catodo.es
SITE_URL=https://catodo.es
```

## Plan por fases

### Fase 0. Dominio, infraestructura y esqueleto

Guíame paso a paso en lo que tenga que hacer yo en los paneles web, y haz tú la parte de código.

**0.1 Dominio en Cloudflare (lo hago yo con tu guía)**
- Añadir `catodo.es` como sitio en Cloudflare (plan Free).
- Cambiar los servidores DNS en el registrador donde compré `catodo.es` por los dos que indique Cloudflare.
- Esperar a que Cloudflare marque el dominio como activo y comprobarlo (por ejemplo con `dig NS catodo.es`).

**0.2 Bucket de audio en R2 (lo hago yo con tu guía)**
- Activar R2 en la cuenta de Cloudflare.
- Crear el bucket `catodo-audio`.
- Conectarle el dominio personalizado `audio.catodo.es` (no usar la URL `r2.dev`, que es solo para pruebas).
- Crear un token de API de R2 con permiso de lectura y escritura solo sobre ese bucket y pasar las claves al `.env`.

**0.3 Repositorio y GitHub Pages**
- Crear la estructura del repositorio `catodo`, `README.md`, `.env.example`, `.gitignore`, `Makefile` y ficheros de configuración de ejemplo.
- Configurar GitHub Pages desde la carpeta `docs/` con un fichero `CNAME` que contenga `catodo.es`.
- Darme los registros DNS que debo crear en Cloudflare para GitHub Pages (registros A/AAAA del dominio raíz y CNAME de `www`), en modo "solo DNS" (nube gris) para que GitHub pueda emitir el certificado HTTPS.
- Activar "Enforce HTTPS" en GitHub Pages cuando el certificado esté listo.

**Hecho cuando:** `https://catodo.es` muestra una página de prueba con HTTPS, un fichero de prueba subido a R2 se descarga desde `https://audio.catodo.es`, y `make` muestra los comandos disponibles.

**Estado (23 de noviembre de 2026):**
- 0.1 hecho: DNS de `catodo.es` en Cloudflare (servidores `sara` y `zod`), con los registros de correo de OVH y los de GitHub Pages en modo «solo DNS». Propagándose.
- 0.2 hecho: R2 activado, bucket `catodo-audio` en Europa Occidental, dominio `audio.catodo.es` (TLS mínimo 1.2) y token de cuenta `catodo-publicar`, con lectura y escritura de objetos solo en ese bucket, guardado en `.env`. Probado: subida por la API y descarga pública por `https://audio.catodo.es`.
- 0.3 hecho: repositorio `centenardebolitas/catodo` con GitHub Pages desde `docs/` y HTTPS obligatorio (comprobado el 25 de noviembre de 2026).

### Fase 1. Recogida y selección de noticias
- `fetch.py`: lee los feeds de `sources.yaml` y se queda con lo publicado en las últimas 24 h.
- `rank.py`: agrupa la misma noticia publicada en varias fuentes; cuantos más grupos editoriales independientes la cubren, más sube. Descarta las noticias cubiertas por un solo grupo (los agregadores no cuentan). Devuelve las mejores candidatas en `news.json` (titular, resumen, enlaces, fuentes, fecha).
- Agrupación con Claude (decidido): la agrupación estadística por palabras se queda corta con cientos de artículos, así que la hace Claude (`claude -p`, modelo configurable). Claude junta los artículos que cuentan la misma historia, aunque estén en distintos idiomas, y marca lo que no es noticia (ofertas, reseñas, guías). La regla de dos grupos y la puntuación las aplica el código, no Claude.
- Hecho cuando: `make noticias` genera un `news.json` razonable con las noticias del día.

### Fase 2. Guion
- `persona.md`: prompt con el personaje, la estructura, las reglas de contenido y la longitud objetivo.
- El guion es lo más importante del proyecto. Se hace con un buen modelo (Claude Opus con la suscripción del editor por ahora) y en varias pasadas, cada una con `claude -p`:
  1. **Editor:** con `news.json` y la memoria de días anteriores, decide la escaleta: qué noticias, en qué orden, con qué ángulo y duración, qué es seguimiento, qué queda pendiente y, en días flojos, en qué se profundiza.
  2. **Redacción:** lee los artículos originales (al menos dos grupos por noticia) y escribe el guion con la voz de Cátodo, con palabras propias.
  3. **Verificación:** otra pasada contrasta cada dato, cifra y declaración con las fuentes y señala lo dudoso.
  4. **Abogado del diablo:** otra pasada rebate el guion: equilibrio, quién paga y quién controla, contexto que falta, exceso de fechas o cifras, humor, ritmo y duración.
  5. **Versión final:** aplica las correcciones y deja `guion.md`, `notas.md` y un informe de revisión con lo cambiado y las dudas para el editor.
- `script.py` orquesta esas pasadas. Deja en la carpeta del episodio `escaleta.json`, `guion.md`, `notas.md`, `revision.md`, `memoria.json` y la respuesta de cada pasada en `pasadas/`. Con `--desde N` se repite a partir de una pasada.
- Memoria: `memoria.json` de cada episodio guarda lo contado, los asuntos abiertos y las pendientes. Solo entra en la memoria de días siguientes cuando el episodio está marcado como publicado (`make marcar-publicado` hasta que la Fase 4 lo haga sola).
- Formato del guion: Markdown dividido en bloques (`## Apertura`, `## Noticia 1`, ..., `## Cierre`) para poder sintetizar por bloques. Genera también `notas.md` con los enlaces y el aviso de IA. Formato de `notas.md`: una línea `# ` con el título del episodio; por noticia, una línea `## ` con su título, una frase de resumen y, en una línea aparte, las fuentes todas seguidas y separadas por ` · ` (`[Bloomberg](url) · [Xataka](url)`), con solo el nombre del medio como texto del enlace y nunca en lista; al final, `---` y el aviso de IA. Lo pide el prompt de la pasada final y, por si el modelo no hace caso, `comun.enlaces_en_linea` junta en una línea las listas de enlaces al escribir las notas (`script.py`), al aplicar un comentario de ops y al publicar (`publish.py`).
- Comprobar la longitud (palabras y caracteres) y avisar si se sale del rango.
- Hecho cuando: `make preparar` deja un guion listo para revisar.

### Fase 3. Audio
- `tts.py`: aplica el diccionario de sustituciones y sintetiza cada bloque con la voz, el modelo y la instrucción de estilo configurados, con reintentos ante errores. Cada petición genera como máximo unos 10 minutos de audio, así que los bloques deben ser más cortos.
- `mix.py`: une bloques con `ffmpeg`, añade sintonía de entrada y salida, normaliza a -16 LUFS y exporta MP3 mono a 96 kbps.
- Mostrar al final la duración del episodio y su coste aproximado (tokens de audio: 25 por segundo).
- Hecho cuando: obtengo un MP3 escuchable del guion aprobado.
- Estado (23 de noviembre de 2026): `tts.py` y `mix.py` escritos (`make voz`, `make audio`). La voz se genera por la Agent Platform de Google Cloud (antes Vertex AI), región `eu`, con las credenciales de `gcloud` (`gcloud auth application-default login`, una vez): la API de AI Studio aplicaba la cuota gratuita de 10 peticiones al día aunque el proyecto estuviera en el nivel de pago. La vía de AI Studio sigue disponible (`tts.via: gemini_api`). Primer episodio completo generado: 10 minutos para 1.935 palabras (la voz lee a unas 190 palabras por minuto). Desde el 24 de noviembre, con sintonía de entrada y salida, el «bzz» entre noticias y capítulos.

### Fase 4. Publicación
- `publish.py`: sube el MP3 a R2 y obtiene la URL pública en `audio.catodo.es`.
- `feed.py`: regenera `docs/feed.xml` como RSS de podcast válido (etiquetas `itunes:*`, `enclosure` con tamaño en bytes, `guid`, `pubDate`, notas del episodio con enlaces) y una `index.html` sencilla con la lista de episodios.
- Commit y push automáticos del feed.
- La `<description>` de cada episodio incluye el aviso de IA (lo exige Apple Podcasts).
- Solo publica episodios aprobados (`make aprobar`) y los marca como publicados para la memoria.
- Hecho cuando: el feed pasa un validador de podcasts y el episodio se reproduce desde `https://audio.catodo.es`.
- Estado (23 de noviembre de 2026): `publish.py` y `feed.py` escritos (`make publicar`, `make simulacro`, `make feed`); los datos del programa están en `config/podcast.yaml`. Desde el 24 de noviembre publica de verdad; desde el 26, solo y desde ops (ver «Revisión humana documentada»).

### Fase 5. Distribución (la hago yo, con tu guía)
- Alta del feed `https://catodo.es/feed.xml` en Apple Podcasts Connect y en Spotify (feed externo).
- Requisitos: portada 3000x3000 px, título, descripción (con el aviso de IA), categoría Tecnología, idioma español.
- Estado (24 de noviembre de 2026):
  - **Apple Podcasts:** dado de alta con un Apple ID propio de Cátodo (hola@catodo.es). Estado «Disponible», ID 6838674796: https://podcasts.apple.com/us/podcast/cátodo/id6838674796. Declarado «sin contenido de terceros», frecuencia diaria, todos los países.
  - **Spotify:** dado de alta en Spotify for Creators (feed externo, verificado con código a hola@catodo.es). País España, idioma español, categoría Business & Technology › Technology (no se puede cambiar). Enlace: https://open.spotify.com/show/0yoPeeD7SrWdvm9FAcuWf4 (tarda unas horas en aparecer).
  - Enlaces en la web (portada y pie), configurables en `config/podcast.yaml` (`escuchar`).
  - **iVoox (aparcado):** cuenta creada con hola@catodo.es, pero al importar el feed su filtro automático lo rechaza (HTTP 451, «Spam detected when creating or editing program or audio») sin decir por qué. Decidido dejarlo de momento; se puede reintentar con más episodios o escribiendo a su soporte.

### Fase 6. Piloto
- Dos semanas publicando sin difundir. Ajustar prompt, voz, modelo y duración.
- En marcha desde el episodio 1 (24 de noviembre de 2026); termina hacia el 8 de diciembre. Hasta ahora: apertura y cierre nuevos, publicación automática a las 5:00 desde ops, ritmo de voz más pausado, anuncios del próximo episodio e índice de temas.

## Presupuesto estimado (sin contar la IA de desarrollo)

| Concepto | Coste |
|---|---|
| Gemini TTS (pago por uso) | Unos 3,5 $/mes hasta el 31 de diciembre de 2026; unos 7 $/mes desde enero de 2027 (Google dobla el precio) |
| Dominio `catodo.es` | Ya comprado |
| Cloudflare (DNS y R2) | 0 € (capa gratuita de R2 de 10 GB; un año de episodios ocupa unos 2,3 GB) |
| GitHub y GitHub Pages | 0 € |
| Guion con Claude | 0 € extra (plan Max) |
| Apple Podcasts y Spotify | 0 € |
| **Total** | **unos 4 a 7 $/mes** |

Nota sobre el coste: Gemini cobra por audio generado (25 tokens por segundo). 22 episodios de 12 min son unos 400.000 tokens de audio al mes: 9 $ por millón hasta fin de 2026 y 18 $ por millón después, más el texto de entrada, que es despreciable. El modo por lotes cuesta la mitad.

Facturación real (25 de noviembre de 2026): la voz va por Google Cloud, que es pospago (se carga en la tarjeta a principios del mes siguiente). Mientras dure el crédito de bienvenida de Google Cloud (269,43 €, quedan 268,02 €, caduca el 22 de febrero de 2027) el gasto lo cubre el crédito. Presupuesto «Cátodo voz 5 €/mes» en la cuenta de facturación: solo alertas por correo al 50, 90 y 100 % (2,5, 4,5 y 5 €), sobre el gasto bruto, sin descontar créditos, para que avise aunque el crédito lo esté pagando. El prepago de 5 € de AI Studio solo lo usa la vía de respaldo `gemini_api`.

## Voz (decidido el 23 de noviembre de 2026)

- Proveedor: Gemini TTS, por precio. Modelo `gemini-3.8-flash-tts`, voz `es-es-csagent-3` (Call Center Agent 3: castellano, 32 años, "engaging and empathic").
- Se eligió en dos pruebas a ciegas (`pruebas/`). En la primera, la voz favorita fue ElevenLabs "David Martin - Confident and Friendly" (Eleven v4), pero Gemini sale unas tres veces más barato. En la segunda se probaron las voces nativas de España del catálogo ampliado de Gemini (`es-es-*`).
- Producción en la capa de pago: la gratuita solo permite 10 peticiones al día y Google usa esos datos para mejorar sus productos.
- Configurado: proyecto `catodo` en Google AI Studio (Nivel 1, con facturación), clave `catodo-produccion-3` en `.env` (solo para la vía de respaldo `gemini_api`; rotada el 25 de noviembre de 2026, igual que el token de R2, ahora `catodo-publicar-2`) y límite de gasto de la API de Gemini de 10 €/mes (función experimental de AI Studio; puede pasarse unos minutos antes de cortar). El crédito de bienvenida de Google Cloud no sirve para pagar la API de Gemini.

## Ritmo (25 de noviembre de 2026)

- Los dos primeros episodios se hacen algo acelerados para la cantidad de contenido (unos 10,5 minutos para casi 2000 palabras). Se quiere el mismo contenido en unos 12 minutos.
- Se probaron cuatro muestras: la actual, ralentizada un 10 %, con estilo de voz pausado y las dos cosas a la vez. Las ralentizadas no gustaron. Desde el 26 de noviembre, el estilo de voz en `settings.yaml` pide un ritmo pausado, con pausas breves entre frases (la muestra 3: un 7 % más largo, sutil).
- `audio.tempo_voz` (ralentizar la voz al mezclar, con los capítulos ajustados) queda en 1.0, sin uso.

## Redes (decidido el 25 de noviembre de 2026)

Solo redes en las que se pueda publicar de forma automática. Sin X: su API ya no tiene plan gratuito (unos 0,20 $ por publicación con enlace). TikTok y LinkedIn, aparcados: TikTok solo deja publicar en cuentas privadas hasta pasar una auditoría, y LinkedIn no da a proyectos pequeños el permiso para publicar en una página.

- **Qué se publica cada día** (`src/redes.py`, con los vídeos de `src/difusion.py`):
  - Bluesky: el titular del episodio, los titulares que quepan y una tarjeta con el enlace a la página del episodio.
  - Instagram (Reel), Facebook (vídeo de la página) y Threads: un clip vertical de 45-60 s con la primera noticia, con la portada del episodio, el título de la noticia, la forma de onda y subtítulos. Los subtítulos son el texto del guion: cada frase se coloca en proporción a su longitud y se lleva al silencio más cercano del audio.
  - YouTube: el episodio entero en vídeo, con la portada y el título de cada capítulo (y los capítulos en la descripción), y el clip como Short. Se declara como contenido sintético.
  - Telegram (desde el 15 de diciembre de 2026; canal `t.me/catodo_es` y bot `@catodo_es_bot`, solo con «Publicar mensajes»): un mensaje en el canal (`redes.telegram_canal`) con el titular en negrita, «Episodio N de Cátodo», los titulares, el enlace «Escúchalo entero, con las fuentes» a la página del episodio y, encima del texto, su vista previa grande (la portada). Se eligió el enlace con portada en vez del MP3 (que se oiría sin salir de Telegram) para que cada escucha pase por catodo.es y cuente. El clip, no: ya sale en las otras redes.
  - WhatsApp: no, por ahora (decidido el 15 de diciembre de 2026; ver «Alta de cuentas»). Sus canales no tienen API y no se quiere nada a mano.
  - En todos los textos, «Guion y voz generados con IA y revisados por personas».
  - Etiquetas del día (desde el 14 de diciembre de 2026; antes, cuatro fijas y genéricas en Instagram y los Shorts): de cada noticia, el primer tema de su memoria (`memoria.json`, «temas») que sirva como etiqueta (hasta dos palabras de solo letras y cifras, como `#Nvidia` o `#DarioAmodei`), en el orden del episodio y sin repetir. Instagram: 3 del día más `#tecnología #podcast` (admite como mucho 5). Bluesky (desde el 15 de diciembre de 2026): `#tecnología #podcast` y la de la primera noticia, en ese orden, marcadas como etiquetas (facetas), que es lo que leen sus feeds y su búsqueda. Las genéricas van primero porque ahí se busca y se filtra por tema, y `#tecnología` es la de quienes siguen tecnología en español; una de empresa (`#OpenAI`) se pierde entre las de inglés. En sus 300 caracteres los titulares van antes que las etiquetas: se quitan etiquetas del final hasta que quepan todos, pero siempre queda una (si ni así caben, se quitan titulares). Threads: solo admite un tema por post (`topic_tag`). Desde el 15 de diciembre de 2026 es uno fijo, «Tecnología» (`redes.threads_tema` en settings.yaml), porque el de la primera noticia (ese día, «NemesIIS») casi no lo sigue nadie; con el ajuste vacío, vuelve a ser el de la primera noticia; si lo rechaza, sale sin él y queda apuntado (`sin_tema`). YouTube: las 3 del día al final de la descripción (salen encima del título), los temas principales en las etiquetas del vídeo, y el Short con `#Shorts`, 2 del día y `#tecnología`. Facebook (desde el 15 de diciembre de 2026; antes, sin etiquetas): las mismas que Instagram, al final del texto del vídeo. Telegram: las mismas que Facebook, al final del mensaje (en Telegram se pueden pulsar).
  - **Regla: toda red lleva etiquetas mientras las admita**, también las que se añadan más adelante, en la forma y el número que esa red permita (en el texto, como tema, en un campo aparte…). En el código, cada red entra en `ETIQUETAS_RED` de `src/redes.py`; solo si de verdad no las admite, va en `SIN_ETIQUETAS` con el motivo. Los tests (`tests/test_redes.py`, `Etiquetas`) fallan si una red de `REDES` no está en ninguno de los dos.
- **Cuándo:** al elegir «Difundir en redes» en el aviso del episodio publicado (la respuesta de `catodo.preparar`, `src/ops.py responder`). «No difundir», la opción por defecto, no publica nada. Antes de publicar espera hasta 15 minutos a que la página del episodio y el audio estén en la web. Desde el 26 de noviembre de 2026; antes era un trabajo aparte, `catodo.difundir`, a las 8:30, que fallaba en cadena si el episodio salía tarde. Ese día también se quitó `catodo.publicar` (la comprobación de las 6:00 en GitHub): Cátodo queda con un solo trabajo en ops (desde el 19 de diciembre de 2026, más `catodo.audiencia`, que solo lee cifras: sección «Audiencia»).
- **Seguridad ante fallos:** lo publicado se apunta en R2 (`difusion/FECHA.json`) red a red, así que repetir el trabajo no publica dos veces. Si una red falla, las demás salen igual y la respuesta termina con error: ops avisa y la reintenta (4 veces en 2 horas), y solo se repiten las redes que falten.
- **Activación:** `redes.activas` en `config/settings.yaml` (vacío hasta tener las cuentas). `make redes` hace los vídeos y enseña los textos sin publicar nada.
- **Estado:** código y pruebas hechos el 25 de noviembre de 2026. **Bluesky en marcha desde ese mismo día** (`@catodo.es`, con la etiqueta de automatización; contraseña de aplicación `catodo-ops` en `catodo-bluesky-app-password`): primera publicación, la del episodio 2, lanzada a mano. Faltan Meta y YouTube: al tenerlas, sus secretos se añaden a `catodo.preparar` en el manifiesto de ops y la red a `redes.activas`.

Alta de cuentas (las crea Ulises, con hola@catodo.es; los secretos se guardan en ops con `pbpaste | ssh ops 'sudo ops-jobs secret set NOMBRE'`):

1. **Bluesky:** cuenta nueva y, en Ajustes › Cuenta › Identificador, el dominio `catodo.es` (registro TXT `_atproto` en Cloudflare). Una contraseña de aplicación: `catodo-bluesky-app-password`.
2. **Meta:** hechas el 26 de noviembre de 2026:
   - Instagram `catodo.es`, cuenta profesional (empresa).
   - Página de Facebook «Cátodo» (ID de Graph 1473516159180136, `redes.facebook_pagina`), con web, foto y la portada `assets/redes/portada-facebook.jpg`.
   - Threads `@catodo.es`, público.
   - Porfolio empresarial «Cátodo» (ID 4596718177284366, sin verificar), con la página como activo.
   - App de Meta «Cátodo» (ID 1495881029366859) del porfolio, con los casos de uso de Instagram, página y Threads.

   Meta ya no deja a las apps nuevas usar el inicio de sesión de Instagram (el panel lo dice: «no está disponible para aplicaciones más recientes»): Facebook e Instagram van con un **usuario del sistema** del porfolio («Publicador», rol empleado, con la app y la página asignadas; Meta no admite guiones ni el nombre del porfolio en el nombre) y su token, que no caduca: `catodo-meta-token` (META_TOKEN), con `pages_show_list`, `pages_manage_posts`, `pages_read_engagement`, `pages_manage_engagement` y `pages_read_user_content` (estos dos, para el comentario con el enlace al episodio: en los Reels el enlace del texto no se puede pulsar; el usuario necesita además «Actividad de la comunidad» en la página), `instagram_basic` e `instagram_content_publish`. La app está en modo publicado (si no, lo que publica solo lo ven quienes tienen rol en ella), con `catodo.es/legal.html` como política de privacidad.

   Instagram no se deja enlazar con nada de Facebook (la página, el porfolio ni la cuenta personal): es un bloqueo de seguridad de Meta a la cuenta nueva para entrar en sus herramientas para empresas. Lo probado hasta el 9 de diciembre de 2026, siempre con el mismo resultado:
   - Añadirla al porfolio (business.facebook.com › Cuentas de Instagram › Añadir): «Sorry, something went wrong» en `page/instagram/oidclink`.
   - Añadir el Facebook personal desde Instagram (Configuración › Cuenta de Meta › Añadir cuentas): «No puedes hacer el cambio en este momento… un dispositivo que no usas habitualmente» y luego un error genérico.
   - Generar el token en el panel de la app (caso de uso Instagram › «API setup with Unified login»): `catodo.es` es evaluadora de Instagram («Cátodo-IG», aceptado en instagram.com › Configuración › Aplicaciones y sitios web › Invitaciones para evaluadores) y está creada la configuración «API de Instagram (inicio de sesión unificado)» (1701773931330966), pero «Generar identificador» falla con «Inicia sesión en las herramientas para empresas de Meta. Se ha producido un error».

   Threads sí funciona porque su API tiene su propio inicio de sesión (`threads.net`), sin pasar por las herramientas para empresas. Qué hacer: dar a `catodo.es` el mismo teléfono que el Facebook personal y la verificación en dos pasos, usarla con normalidad desde el móvil (sesiones abiertas, sin VPN) y no reintentar hasta hacia el 16 de diciembre de 2026, porque cada intento fallido puede alargar el bloqueo. Cuando entre en el porfolio: se asigna al usuario del sistema, su ID (17841480879573833) va a `redes.instagram_id` e `instagram` a `redes.activas`. Mientras tanto, el Reel se sube a mano.

   **Instagram por Buffer (desde el 15 de diciembre de 2026).** Para no depender del bloqueo, Instagram va por Buffer, que entra con el inicio de sesión de Instagram y no necesita la página ni el porfolio. Cuenta de Buffer gratuita de hola@catodo.es, con `catodo.es` conectado como canal business (publicación directa, sin avisos al móvil). Con `BUFFER_API_KEY` en el entorno, `redes.instagram` sube el clip a Buffer (`uploads.buffer.com`) y crea el post con la API GraphQL (`api.buffer.com`): Reel también en el feed, publicado al momento (`shareNow`) y marcado como contenido generado con IA. Sin el comentario con el enlace al episodio: en Buffer, el primer comentario (`firstComment`) es de pago y en el plan gratuito rechaza el post entero («First comment requires a paid plan»; pasó el 16 de diciembre de 2026). Espera a que salga; si tarda más de 10 minutos lo da por hecho (`pendiente`) para no duplicarlo y el aviso lo dice. Sin la clave, sigue por Meta. La clave es personal (publish.buffer.com › Settings › API), con permiso para subir archivos, y **caduca el 15 de diciembre de 2027**: en el Mac, en `.env`; en ops, `catodo-buffer-api-key`. En `redes.activas` desde el 15 de diciembre de 2026 (ops recibe la clave desde ops#151); ese día se subieron a mano por Buffer los Reels del 9 al 15 de diciembre, en orden. Si un día entra Instagram en el porfolio, basta quitar la clave para volver a Meta. Plan gratuito: 150 peticiones cada 15 minutos y 600 al día, de sobra (cada Reel gasta unas 10).

   Threads: @catodo.es es evaluador de Threads de la app; su token largo sale del «Generador de identificadores de usuario» (caso de uso Threads › Configuración) y va a `catodo-threads-token` (THREADS_TOKEN; dura 60 días y se renueva solo cada semana).

   El 9 de diciembre de 2026 se separó Threads de Instagram: @catodo.es es ahora una cuenta de Meta propia (hola@catodo.es, un solo perfil). El token, el rol de evaluador y el estado de la cuenta siguen bien, y texto e imagen se publican, pero desde el 10 de diciembre cualquier vídeo por la API (también uno de muestra ajeno) acaba en `ERROR` con `error_message: UNKNOWN`. Mientras dure, `redes.threads` publica la portada del episodio como imagen con el mismo texto y lo apunta (`sin_video`, `video_error`); vuelve al clip solo en cuanto Threads lo procese. **El 15 de diciembre de 2026 volvió a salir con vídeo** (post `Dg9iMoCMo54`, `media_type` VIDEO), con Threads otra vez unido a la cuenta de Meta de Instagram. El respaldo de la portada se queda por si vuelve a fallar.
3. **YouTube:** canal «Cátodo» `@catodo_es` (cuenta de marca; `@catodo` y `@catodo.es` estaban cogidos), con banner `assets/redes/banner-youtube.jpg`, foto, descripción y enlace a catodo.es. En el proyecto de Google Cloud `catodo` (`gen-lang-client-0764736820`): YouTube Data API v3 activada, pantalla de consentimiento «Cátodo» externa y **en producción** (en «prueba», el permiso caduca a los 7 días), y cliente OAuth de escritorio `catodo-youtube`. `scripts/autorizar-youtube.sh` guarda en ops el cliente (`catodo-youtube-client-id`, `catodo-youtube-client-secret`) y el refresh token (`catodo-youtube-refresh-token`). Google suele dejar en privado lo que suben proyectos sin auditar, pero la prueba del 26 de noviembre de 2026 (episodio 3 entero y su Short) salió y siguió pública; si un día quedan en privado, `subir_youtube` lo avisa y habrá que pedir la auditoría de YouTube API Services. La cuota diaria (10.000 unidades) da para unas 6 subidas: cada episodio usa 2, más 50 unidades por meterlo en la lista del pódcast.

4. **Telegram** (15 de diciembre de 2026). Publica un bot con la Bot API (https://core.telegram.org/bots/api), administrador del canal con solo el permiso «Publicar mensajes» (`can_post_messages`). El canal es público, así que el destino es su `@usuario`: `redes.telegram_canal` (`@catodo` estaba cogido). El token, en ops: `catodo-telegram-bot-token` (TELEGRAM_BOT_TOKEN); `redes.telegram` evita que salga en los errores. Pasos:
   1. En la app: Nuevo canal «Cátodo», con la descripción y la foto de las otras redes, público, con enlace `t.me/catodo_es`.
   2. Con `@BotFather`: `/newbot`, nombre «Cátodo» y un usuario que acabe en `bot`; `/setjoingroups`, desactivado. El token: `pbpaste | ssh ops 'sudo ops-jobs secret set catodo-telegram-bot-token'`.
   3. En el canal: Administradores › Añadir administrador › el bot, solo con «Publicar mensajes».
   4. El secreto, a `catodo.preparar` en el manifiesto de ops, y `telegram` a `redes.activas`.

   El canal sale en el pie de la web y en los `sameAs` (`redes` de `config/podcast.yaml`, icono de Simple Icons).

   Límites que importan: 4.096 caracteres por mensaje (el nuestro ronda los 600) y como mucho un mensaje por segundo en un mismo chat (https://core.telegram.org/bots/faq).
5. **WhatsApp:** no hay forma oficial de publicar en un canal. La Cloud API tiene mensajes, llamadas y grupos, pero no canales (https://developers.facebook.com/documentation/business-messaging/whatsapp/about-the-platform.md). Los servicios que dicen hacerlo (Whapi.Cloud y parecidos) se conectan como si fueran un móvil vinculado, y las condiciones de WhatsApp prohíben los mensajes automáticos: descartados, porque Meta puede bloquear la cuenta. El canal se crea desde la app o WhatsApp Web (Canales › ＋ › Crear canal; https://faq.whatsapp.com/794229125227200), admite hasta 16 administradores más (https://faq.whatsapp.com/360977646301595) y no enseña el número a los seguidores. Lo único oficial y automático serían mensajes uno a uno por la Cloud API:
   - **Grupos:** como mucho 8 participantes, y exigen cuenta oficial de empresa (https://developers.facebook.com/documentation/business-messaging/whatsapp/groups.md).
   - **Lista de suscriptores:** alta con «ALTA» a un número propio y, cada mañana, una plantilla de marketing por suscriptor. Inconvenientes:
     - unos 0,06 € por mensaje entregado en España (dato de terceros; la tabla de Meta no se pudo leer; https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md);
     - un número solo para la API;
     - un servidor que reciba sus avisos (webhook) para las altas y bajas;
     - sin verificar el porfolio, como mucho 250 destinatarios al día (https://developers.facebook.com/documentation/business-messaging/whatsapp/messaging-limits.md).

   **Decisión (15 de diciembre de 2026): sin WhatsApp por ahora.** No se crea el canal, porque uno sin publicaciones da peor imagen que no tenerlo. Ulises no quiere nada a mano, y la lista de suscriptores cuesta dinero por cada uno y además hay que montarla. Se revisa si Meta abre los canales a la API: entonces entraría como Telegram.

## Buscadores e IA (14 de diciembre de 2026)

Lo que la web dice a Google, Bing y los asistentes de IA (ChatGPT busca con Bing; Perplexity y los resúmenes de Google leen la página). Lo genera `src/feed.py`; nada se toca a mano en `docs/`.

- **Portada:** `<title>` «Cátodo: podcast diario de noticias de tecnología en español» (`titulo_web` de `config/podcast.yaml`) y una meta description de unos 155 caracteres (`descripcion_corta`). El texto largo (`descripcion`) sigue en la página y en el feed. Lleva datos estructurados `PodcastSeries` de schema.org (nombre, descripción, imagen, idioma, feed y `sameAs` con Apple, Spotify y las redes).
- **Página de cada episodio:** el título sigue siendo el titular. La descripción son los titulares de sus noticias, uno tras otro, recortados en un límite de palabra (`resumen_episodio`). `og:type` es `article`, con la fecha de publicación, y la página lleva `PodcastEpisode` (número, fecha, duración, portada, la serie y el audio como `AudioObject`). El guion no va en el JSON-LD: ya está entero en la página (`#guion`) y duplicarlo solo la haría más pesada.
- **Anclas por noticia:** cada noticia de las notas tiene su id (`/episodios/FECHA.html#noticia-2`) para enlazarla y citarla, y los capítulos de noticias enlazan a ella (van en el mismo orden). El dato curioso tiene ancla pero no capítulo. Si un día las notas llevan `## Correcciones`, su ancla es `#correcciones` y no cuenta como noticia.
- **Páginas de tema (fase 2, 15 de diciembre de 2026):** `/temas/<slug>.html`, una por tema recurrente, con la cronología de lo que Cátodo ha contado sobre él, de lo más reciente a lo más antiguo (fecha, titular, resumen y enlace al ancla de la noticia), y el índice `/temas/`, enlazado desde el pie. Los temas salen de `contadas[].temas` de cada `memoria.json`; tiene página el que sale en 3 episodios o más (`config/temas.yaml`, donde se fijan slugs y nombres, se unen alias y se excluyen temas; los genéricos están en `memoria.GENERICOS`). Titular y resumen son los de las notas, no los de la memoria (que se reescriben y llevan notas internas): `casar_noticias` empareja cada noticia de la memoria con la de las notas por las palabras que comparten y respetando el orden; si no gana con claridad, la entrada enlaza al episodio. Cada página lleva su `<title>`, description, canonical y `CollectionPage` con un `ItemList`; van en el sitemap, y cada episodio enlaza a los temas con página en los que sale. Las páginas de temas que dejan de tenerla se borran. Jensen Huang es alias de Nvidia, sin página propia, y Alice Huang no tiene página (decidido por Ulises el 15 de diciembre de 2026). Cada tema puede llevar una **entradilla** (`entradilla` en `config/temas.yaml`): dos o tres frases bajo el título, que también son la meta description. Las escribe Claude solo con lo contado en los episodios, la página avisa de que están escritas con IA y no se rehacen solas: envejecen con el tema y se reescriben a mano cuando haga falta. Las primeras, de los 27 temas que tenían página el 15 de diciembre de 2026, son de ese día. Un tema nuevo que llegue al mínimo sale sin entradilla hasta que se le escriba: `python src/feed.py` (y la publicación del día) avisa de los que no la tienen, y `make entradillas` los redacta con Claude (`src/entradillas.py`, el modelo del guion, sin herramientas y solo con las notas y la memoria de sus noticias) y los deja en `config/temas.yaml` para revisarlos, corregirlos y subirlos. No publica nada por su cuenta. `make entradillas TEMA=slug` rehace la de un tema, y `python src/entradillas.py --simulacro` las enseña sin escribir.
- **`<link rel="canonical">`** en todas las páginas generadas.
- **IndexNow:** cuando GitHub Pages termina de publicar `main`, `.github/workflows/indexnow.yml` ejecuta `src/indexnow.py`, que avisa a `api.indexnow.org` de las páginas de `docs/` que han cambiado en ese commit (la del episodio nuevo, la portada y las vecinas). La clave (`indexnow` en `config/podcast.yaml`) está en `docs/<clave>.txt`, y no es secreta. Va aparte de la publicación a propósito: si falla, el episodio ya está en la web y solo queda un aviso en la ejecución. Para probarlo: `python src/indexnow.py --simulacro`.
- **Directorios y redes (16 de diciembre de 2026):** «Escúchalo en» y «Síguelo en» son un mismo bloque (`feed.escucha_y_sigue`) en la portada, el archivo, cada episodio y cada resumen de la semana: botones propios, todos iguales, del ancho de su nombre, con el icono de cada marca en blanco y, al pasar el ratón o con el foco, en su color (`icono` y `color` de `escuchar` y `redes` en `config/podcast.yaml`; iconos en `assets/redes/iconos/`). Sustituyen a las insignias oficiales, que eran demasiado dispares entre sí (decidido por Ulises). Apple Podcasts y Spotify van como piden sus guías: el icono en una fila de iconos de forma y tamaño parecidos, sin recolorear (blanco, y su color al pasar el ratón), y el de Spotify a 20 px o más. Un directorio sin `url` no sale; en «Síguelo en» no se repite una red que ya está para escuchar (YouTube), y Telegram es una más. Los directorios se abren en otra pestaña. El de Amazon Music es la marca del icono de su app («music» con la sonrisa debajo), porque su kit para podcasters solo trae el logotipo entero.
- **Portada y archivo (16 de diciembre de 2026):** la portada mide lo mismo con 16 episodios que con 500: el último destacado (portada, reproductor visible sin bajar, sus primeros titulares y el enlace a las notas), «Escúchalo en» y «Síguelo en», el resumen de la semana y los 9 anteriores en filas (día, titular, número y duración), con dos botones: «Todos los episodios» y «Por temas» (`EN_PORTADA`). `/episodios/` es el archivo: todos, por meses y sin imágenes ni reproductores, con un índice por año; está en el sitemap y en el pie.

Pasos de Ulises con sus cuentas (Claude no crea cuentas):

1. **Google Search Console:** hecho. La propiedad de dominio `catodo.es` existe y `https://catodo.es/sitemap.xml` está enviado desde el 26 de noviembre de 2026 (comprobado el 14 de diciembre: estado «Correcto», 16 páginas descubiertas).
2. **Bing Webmaster Tools:** hecho el 15 de diciembre de 2026. Sitio importado desde Search Console (en la misma cuenta está también `scin.es`) y `https://catodo.es/sitemap.xml` enviado. Es lo que usa ChatGPT para buscar. Sus avisos de IndexNow y de meta descriptions cortas los resuelve este cambio; el de enlaces entrantes es trabajo de backlinks.
3. **Cloudflare Web Analytics:** hecho el 14 de diciembre de 2026. El sitio `catodo.es` está en el panel de Cloudflare (Web Analytics, instalación con fragmento JS, porque la web no pasa por su proxy) y el token va en `analitica_cloudflare` de `config/podcast.yaml`. `feed.py` pone el fragmento en todas las páginas, también en `sobre.html` y `legal.html`, y el apartado de privacidad de `legal.html` ya lo cuenta.
4. **Directorios** (feed `https://catodo.es/feed.xml`; cada alta es un enlace y otra puerta de entrada). Estado a 15 de diciembre de 2026:
   - **Pocket Casts:** dado de alta, público: `https://pca.st/e2i03bzb` (ya en `escuchar`).
   - **Podchaser:** ya estaba, importado de Apple. Reclamarlo (opcional) pide cuenta.
   - **Podcast Index:** ya estaba (feed 8158332, `https://podcastindex.org/podcast/8158332`). Goodpods y muchas apps importan de aquí.
   - **Goodpods:** debería aparecer solo, porque ya está en Podcast Index.
   - **Amazon Music y Audible:** dado de alta y confirmado el 15 de diciembre de 2026 en podcasters.amazon.com (país: España). Ya está publicado: `https://music.amazon.es/podcasts/b6877ba5-a2ef-4008-88e9-0b366f7557e0/ctodo` (en `escuchar`).
   - **YouTube como podcast:** hecho el 15 de diciembre de 2026: pódcast «Cátodo» en el canal, público, con los 14 episodios completos subidos (3 a 16; el 1 y el 2 no están en YouTube) y sin Shorts: `https://www.youtube.com/playlist?list=PLSf5MR0tq5DI` (ya en `escuchar`). Se hizo desde los vídeos, no por RSS: YouTube subiría el audio otra vez y se duplicarían los episodios. Desde el 15 de diciembre de 2026, `redes.youtube` mete cada episodio entero nuevo en esa lista (`redes.youtube_podcast` de `config/settings.yaml`; `playlistItems.insert`, 50 unidades de cuota). Necesita el permiso `youtube` además de `youtube.upload`: se volvió a autorizar el 15 de diciembre de 2026 con `scripts/autorizar-youtube.sh` y un secreto nuevo del cliente `catodo-youtube` (Google ya no deja descargar los antiguos; el cliente admite dos secretos a la vez). Si un día falla, el vídeo se publica igual y el aviso de ops dice «sin entrar en el pódcast»: entonces se añade a mano en YouTube Studio.
   - **Listen Notes:** no. Sus normas exigen audio grabado por personas («No AI-generated audio») y la voz de Cátodo es de IA: no se acepta esa condición.
   - **iVoox:** dado de alta el 15 de diciembre de 2026, importado del feed después de que su soporte lo verificara a mano: `https://www.ivoox.com/podcast-catodo_sq_f13263756_1.html` (enlace corto `https://go.ivoox.com/sq/3263756`; ya en `escuchar`). En la web lleva su icono oficial en una tinta (`assets/redes/iconos/ivoox.svg`).

## Resumen de la semana (decidido el 15 de diciembre de 2026)

Los sábados no hay episodio, pero sale un resumen escrito de la semana: contenido que no caduca, para buscadores y asistentes de IA, y algo que publicar el sábado.

- **Qué es:** la página `/semana/AAAA-Www.html` (semana ISO; la del 7 al 11 de diciembre de 2026 es `2026-W50`). Titular y entradilla de la semana, de dos a cinco temas y «Y además» con las noticias sueltas. Cada tema cuenta cómo evolucionó la historia de lunes a viernes, lleva una línea del tiempo día a día (cada titular enlaza a su `#noticia-N`) y «Lo que queda abierto». Al final, las correcciones de la semana y el aviso de IA. Datos estructurados `Article` (con `mentions` de cada `PodcastEpisode`), canonical y sitemap. La portada enlaza el último resumen bajo «Escúchalo en» y cada resumen, a la semana anterior y a la siguiente. IndexNow ya avisa con el despliegue.
- **Cómo se escribe:** `src/semana.py`, una pasada de `claude -p` (`modelo_semana` y `esfuerzo_semana` de `config/settings.yaml`: Opus, esfuerzo alto) con la memoria de los episodios publicados de la semana (`contadas`: título, resumen, asuntos abiertos). Recibe de `config/persona.md` quién es Cátodo y las reglas de contenido, sin lo que es solo de voz (firma, cierre, despedida, formato del guion), y solo puede usar lo que está en la memoria: no busca en internet. Cada noticia tiene que salir exactamente una vez; si no cuadra, se le pide otra vez y, si sigue sin cuadrar, no se publica. Queda en `semanas/AAAA-Www.json` y `feed.py` hace la página cada vez que regenera la web. La primera prueba (la `2026-W50`) tardó 87 segundos; con el plan Max no cuesta nada aparte (con clave de API serían unos 0,60 $).
- **Correcciones:** un comentario en ops antes de publicar ya reescribe `contadas`, así que la memoria trae la versión corregida. Las de `make corregir` (las `correcciones` de la memoria) se le pasan aparte con la orden de que manden sobre lo contado, y la página las enseña sacándolas de la memoria cada vez que se regenera la web: si llega una después del sábado, también sale. Para reescribir un resumen: `make semana SEMANA=AAAA-Www`, y commit.
- **Cuándo:** los sábados a las 5:00, en el mismo trabajo `catodo.preparar` de ops (cron de lunes a sábado): `scripts/ops/preparar.sh` lanza `src/ops.py semana` si es sábado. Va en el mismo trabajo y no en uno aparte porque cada trabajo de ops tiene su `HOME`, y ahí vive el token de Threads renovado cada semana; también comparte los secretos. Para otra semana, a mano: `CATODO_SEMANA=AAAA-Www`. Escribe el resumen de la semana que termina, regenera la web y deja el commit, que ops empuja a main. Si falla después de escribirlo, el resumen queda en `CATODO_ESTADO` y el reintento no gasta otra pasada de Claude. Deja la decisión con el enlace y los temas y, con redes activas, «Difundir en redes» y «No difundir» (la de por defecto). **Se difunde solo, sin avisar a Ulises (decidido con él el 21 de diciembre de 2026):** el resumen es texto y no hace falta revisarlo, así que la decisión lleva `"autoOption": "difundir"` (ops#166) y ops la abre ya cerrada con esa opción, sin push ni correo; se ve en el histórico de decisiones. La atiende el mismo `scripts/ops/responder.sh`, como si Ulises hubiera elegido «Difundir en redes» (el título lleva la semana: «Cátodo semana 2026-W50: publicado»), y si el push del commit del resumen aún no ha salido, ops espera a que salga para lanzarla. Ulises solo se entera si algo falla: si falla cualquier red, la respuesta sale con error, ops avisa de la respuesta fallida y la reintenta (4 veces en 2 horas), y las redes ya publicadas no se repiten. Si no se han podido leer las redes activas, se intenta igual (y si falla, avisa). Sin redes activas, solo «Visto»: ops no abre un aviso sin nada que decidir. El episodio diario no cambia: sigue pidiendo «Difundir en redes» a Ulises, que lo escucha antes.
- **Redes:** Bluesky (con la tarjeta del enlace), Threads (texto con la vista previa del enlace y el tema fijo), Facebook (publicación de la página con el enlace) y Telegram (como el del episodio, con la vista previa de la página del resumen): el titular, los temas y el enlace (`redes.REDES_SEMANA`, `python src/redes.py --semana AAAA-Www`, `make redes-semana` para ver los textos). Etiquetas como las del episodio, pero una por tema de la semana. Lo publicado se apunta en R2 (`difusion/semana-AAAA-Www.json`) red a red: si una falla, las demás salen igual y el reintento solo publica la que falta. Instagram se queda fuera hasta tener una imagen del resumen (no publica sin imagen ni vídeo y el enlace no se puede pulsar), y YouTube porque su API no publica posts de comunidad.
- **Audio:** de momento no. Un episodio corto de 5-8 minutos costaría poco en voz (unos 0,10-0,20 $), pero necesita otra pasada para el guion hablado, verificación, portada y número de episodio, y saldría sin revisión previa. Se valora cuando el resumen escrito lleve unas semanas.

## Audiencia (decidido el 15 de diciembre de 2026)

Para algún día poder ofrecer un patrocinio con cifras creíbles. La propuesta y el inventario canal a canal, con sus fuentes, se debatieron con Ulises el 15 de diciembre de 2026. Lo decidido: **un contador de descargas propio** (en vez del prefijo de OP3, para no depender de un tercero ni sacar las IP de los oyentes de Cloudflare) y un informe semanal en ops, con su propio trabajo (`catodo.audiencia`, desde el 19 de diciembre de 2026).

**Qué se mide y de dónde sale:**

- **Descargas del MP3:** el contador propio (`cloudflare/contador`). Es un Worker de Cloudflare, un programa pequeño que va en `audio.catodo.es` como ruta, delante del dominio propio de R2. Entrega los MP3 desde el almacén (mismas cabeceras, rangos 206, HEAD y peticiones condicionales) y apunta cada petición de un MP3 en Analytics Engine (dataset `catodo_descargas`; se borra solo a los tres meses). De cada petición apunta:
  - el episodio;
  - la app (User-Agent);
  - el país;
  - el número de AS;
  - el rango entregado;
  - una huella: SHA-256 de una sal secreta, la fecha UTC, la IP (las IPv6, recortadas a /64) y la app.

  La huella cambia cada día y no permite volver a la IP, que no se guarda. Si apuntar falla, el episodio se entrega igual.
  - **Cómo se cuenta** (`src/audiencia.py`, guía IAB v2.3):
    - solo GET con 200 o 206;
    - fuera los robots y los servicios (listas de OPAWG, las mismas que usa OP3), el Apple Watch (duplica al móvil) y los centros de datos y VPN (`audiencia.asn_centros_datos`);
    - una descarga por huella, episodio y día UTC;
    - solo cuenta si, entre todos sus rangos, se ha bajado la etiqueta ID3 más un minuto de audio.
  - **Spotify no pasa por el contador:** copia el audio a sus servidores (su `Spotify/1.0` es un robot para OPAWG). Apple, Pocket Casts, Overcast, iVoox y el reproductor de la web sí.
  - **Qué se puede decir:** «descargas medidas según la metodología IAB v2.3». No «certificadas por IAB»: eso exige una auditoría externa de pago.
- **Spotify, Apple y Amazon:** solo tienen panel, sin API para programas que no alojan ellos. El aviso del episodio del primer lunes de mes deja contestar con los oyentes del mes anterior: «Spotify 120, Apple 80, Amazon 4», con texto suelto o junto a una opción. Va en ese aviso y no en el de `catodo.audiencia` porque en ops solo los trabajos con IA admiten respuesta. Se guardan en R2 (`metricas/plataformas.json`). También: `python src/audiencia.py --cifras "…" --mes AAAA-MM`. Apple no da cifras con menos de 5 oyentes.
- **YouTube:** Analytics API. Vistas, vistas comprometidas y minutos de los episodios enteros, aparte de los Shorts, y suscriptores. Según la documentación vale el permiso `youtube` que ya tiene el refresh token. Antes hay que tener activada la «YouTube Analytics API» en el proyecto de Google Cloud del cliente OAuth (983488745876); si no, da 403 y el aviso lo dice con el enlace para activarla (pasó el 19 de diciembre de 2026). Si con la API activa sigue dando 403 por permisos, se añade `https://www.googleapis.com/auth/yt-analytics.readonly` a `ALCANCES_YOUTUBE` y se repite `scripts/autorizar-youtube.sh`. Tarda de 2 a 3 días: los últimos días de la semana pueden salir cortos.
- **Instagram:** las métricas de Buffer (`aggregatedPostMetrics`), con la misma clave. Buffer las actualiza a diario y deja de actualizar cada post a los 30 días.
- **Bluesky:** me gusta, reposts y respuestas de lo publicado (`difusion/FECHA.json`) y los seguidores. Son datos públicos. No hay visualizaciones.
- **Web:** Cloudflare Web Analytics por GraphQL: visitas, páginas más vistas y referentes. Necesita el «site tag» del sitio, que no es el token del fragmento. Si `audiencia.web_sitio` está vacío, lo busca la API, para lo que el token necesita además «Account Settings: Read». No puede contar los clics en «Escúchalo en» (no tiene eventos).
- **Threads y Facebook:** aún no. Hace falta regenerar sus tokens con `threads_manage_insights` y `read_insights`.

**El informe.** Va en tablas (episodios, apps, países, redes, páginas y referentes; el hilo de ops las pinta y en el móvil se desplazan). El contador y la analítica de la web empezaron el 15 de diciembre de 2026 (`audiencia.medido_desde`): lo de antes sale «sin medir» o «desde el 15/12», no con un cero. Va en la configuración porque de los datos no se deduce: una semana sin una sola petición no dice si había contador. Lo hace su propio trabajo de ops, `catodo.audiencia` (`scripts/ops/audiencia.sh`, `src/audiencia.py --ops`):

- **Todos los días a las 8:00** guarda la semana anterior, de lunes a domingo (cada día más completa: YouTube tarda de 2 a 3 días), y abre un aviso. El lunes, con «La semana en cifras» de la semana pasada entera; los demás días, con cómo va la semana en curso.
- **Cuando quieras, desde el móvil:** botón **Ejecutar ahora** en la página del trabajo en ops. La salida, en esa misma página, trae la semana en curso y la pasada. No repite el aviso: avisa una vez al día (la fecha del último aviso queda en el `HOME` del trabajo), así que si el de las 8:00 falla, avisa el siguiente.
- **Por qué aparte del episodio:** hasta el 19 de diciembre de 2026 iba en el aviso del episodio de los lunes, y una semana sin episodio el lunes se habría quedado sin guardar; además, así sale también los fines de semana. Necesita las claves de R2, el token de Cloudflare, las de YouTube y la de Buffer, pero no el token de Threads, que es lo que obliga a `catodo.preparar` a ir en un solo trabajo.

El informe lleva:
- descargas totales, con su tendencia frente a la semana anterior;
- descargas de cada episodio en sus 7 primeros días;
- descargas a 30 días de los episodios que los cumplen esa semana (desde el 22 de diciembre de 2026). Cada episodio queda así una vez en el histórico con su cifra a 30 días, antes de que Analytics Engine borre el detalle a los tres meses. El primero medido entero es el nº 16 (15 de diciembre), que los cumple el 13 de enero de 2027; los anteriores salen «medido desde el 15/12»;
- apps y países;
- YouTube, Instagram, Bluesky y web.

Si una fuente falla, sale sin ella y lo dice; si no puede guardar la semana, el trabajo falla y ops avisa. Cada semana queda en R2 (`metricas/AAAA-Www.json`), porque varias fuentes guardan muy poco tiempo. En el Mac: `make audiencia` (no guarda nada; `SEMANA=AAAA-Www` para otra semana).

**Qué enseñar a un patrocinador:**
- **La cifra principal:** las descargas de cada episodio en sus 7 y 30 primeros días. Siempre «descargas», no «escuchas».
- **Aparte:** los oyentes de Spotify, Apple y Amazon, con captura del panel. No se suman a las descargas, porque una escucha en Apple también es una descarga.
- **Aparte:** las vistas de YouTube.
- **Solo como alcance:** redes y web.

**Puesta en marcha (hecha el 15 de diciembre de 2026):**

1. **El contador.** Se instaló desde el Mac con `make contador` y la sesión de `npx wrangler login`. Antes hubo que activar Analytics Engine en el panel creando el dataset `catodo_descargas`. Después, `make contador-secreto`: la sal se genera al azar y no se muestra ni se guarda en otro sitio. También queda en `catodo-contador.administracion-c49.workers.dev`, para probar.
2. **Ruta en `audio.catodo.es`.** El contador va como ruta de Workers (`audio.catodo.es/*`, en `wrangler.toml`), delante del dominio propio del bucket, que sigue puesto. No hizo falta quitar nada ni hubo corte. Comprobado ese día: mismo fichero byte a byte, mismas cabeceras, rangos, HEAD y peticiones condicionales, y cada descarga apuntada en Analytics Engine.
3. **Token de lectura** `catodo-informe`: Account Analytics y Account Settings, solo lectura, sin caducidad. En ops es `catodo-cloudflare-analytics-token` y en el Mac va en `.env` como `CLOUDFLARE_ANALYTICS_TOKEN`. Lo usa `catodo.audiencia` (antes, `catodo.preparar`, ops#155).
4. **Vuelta atrás:** borrar la línea `routes` de `wrangler.toml` y repetir `make contador`, o quitar la ruta en Workers › `catodo-contador` › Settings › Domains & Routes. El bucket vuelve a servir el audio directamente. Ninguna dirección cambia.

Las subidas a R2 (`publish.py`, `redes.py`) van por la API S3 y no pasan por el contador. Meta descarga los clips de `audio.catodo.es` y el contador se los entrega igual, sin apuntarlos, porque solo apunta los MP3. Coste: nada (plan gratuito: 100.000 peticiones al día en Workers, 100.000 puntos al día en Analytics Engine). El apartado «Privacidad» de `legal.html` lo explica.

## Edición en inglés: Cathode (decidido el 19 de diciembre de 2026)

El mismo episodio, contado en inglés para oyentes de toda Europa (Reino Unido, Irlanda, Países Bajos, Alemania…). No es una edición propia: mismas noticias, mismo orden y misma verificación que el español, con el contexto adaptado (la UE en vez de España, el RGPD como «GDPR», teléfonos de ayuda de varios países en las noticias delicadas).

- **Nombre y firma:** Cathode. En Apple Podcasts y Spotify, «Cathode's Tech News» (`titulo_feed`, solo el título del feed; decidido el 19 de diciembre de 2026): ningún diario de tecnología en inglés lleva coletilla tras dos puntos, pero varios llevan «Tech News» en el nombre, y «cathode» a secas se confunde con electrónica y baterías al buscar. La apertura dice «Good morning, I'm Cathode, an AI that follows technology very closely.»; el cierre, «The script and the voice are made by an artificial intelligence, and reviewed by people…», con «artificial intelligence» entero, como en español. Despedida: «See you tomorrow.» y, el viernes, «Have a good weekend.».
- **Voz:** la misma de Cátodo, `es-es-csagent-3`, hablando inglés con su propio estilo (`ediciones.en.tts` en `config/settings.yaml`): registro grave y tranquilo, inglés internacional neutro y un ligero acento español permitido. A Ulises no le convencían ni el acento británico ni el americano (tres rondas de muestras, de la A a la Q: `pruebas/salida/ingles-2026-12-18/muestras/claves.json`, fuera del repositorio), y en inglés esta voz sonaba más aguda (115 Hz frente a 106 en español); con el estilo ajustado queda en unos 96 Hz en el episodio entero, sin retocar el audio. Aprobada al escuchar el episodio 19 entero en inglés («lo veo genial»).
- **Número:** el mismo que el episodio en español (decidido por Ulises).
- **Portada:** el neón de Cátodo en naranja, con «Cathode.», «tech news every morning» y un letrero «EN» arriba a la derecha (elegida por Ulises el 19 de diciembre de 2026, entre cian, rosa y naranja). El color es lo que distingue los dos programas en miniatura, donde ni el «EN» ni el subtítulo se leen. Se genera con `python assets/portada/generar.py cathode`, queda en `config/en/portada.jpg` y `src/web_edicion.py` la copia a `docs/en/portada.jpg`.
- **Portada de cada episodio:** la del español, con el guion en emojis, pero en naranja y con «Cathode.» en la esquina (pedido por Ulises el 19 de diciembre de 2026). Usa los mismos emojis del español (`episodes/FECHA/emojis.txt`): son las mismas noticias y los emojis no tienen idioma. `src/portada_episodio.py --edicion en` la deja en `episodes/FECHA/en/` (fuera de git), `src/ops.py edicion` la hace antes de publicar y `publish.py --edicion en` la sube a R2 junto al MP3 (`en/episodios/cathode-FECHA-xxxx.jpg`). Si falla, el episodio sale con la portada del programa.
- **Cómo se hace** (`src/ediciones.py`): una «edición» es una carpeta de configuración (`config/en/`: `podcast.yaml`, `persona.md`, `pronunciacion.yaml`) y unas rutas propias. La española no cambia nada.
  1. `src/adaptar.py`: dos pasadas de Claude (el modelo del guion). La primera adapta guion y notas con `config/persona.md` y `config/en/persona.md`, y apunta todo lo que añade respecto al español. La segunda compara la adaptación con el español, comprueba lo añadido en fuentes oficiales (WebSearch y WebFetch; no abre los artículos de los medios, ya verificados en español), corrige y deja la versión final y `revision.md`. Si la estructura no cuadra con el español (apertura, el mismo número de noticias, cierre), no sigue.
  2. `tts.py` y `mix.py` con `--edicion en`: la voz por bloques y el montaje de siempre, con la sintonía y el «bzz»; el MP3 es `cathode-FECHA.mp3` y los capítulos se llaman «Opening», el título de cada noticia y «Closing».
  3. `publish.py --edicion en`: el MP3 y la portada del episodio a R2 (`en/episodios/`), `publicacion.json` con el número del español, y `feed.py` regenera todo.
- **Dónde queda:** `episodes/FECHA/en/` (en git, solo guion, notas, capítulos y publicación), `catodo.es/en/` con su feed `catodo.es/en/feed.xml` (`src/web_edicion.py`): portada, una página por episodio (notas, capítulos y guion), `about.html` y el pie con el formulario de contacto en inglés. Lo básico, sin temas, archivo por meses ni resumen de la semana (decidido el 19 de diciembre de 2026). Cada página de episodio y las portadas se enlazan con la del otro idioma con `hreflang`. Enlaces visibles (decididos por Ulises el 19 de diciembre de 2026): en el pie de todas las páginas, «In English» en Cátodo y «En español» en Cathode; en cada episodio, debajo de «Leer el guion completo», el mismo episodio en el otro idioma con su título («In English: Brussels fines TikTok…», «En español: Bruselas multa a TikTok…»). Arriba de la página y en la portada, ninguno. Las páginas en inglés entran en el sitemap. Sin episodios en inglés, `feed.py` no escribe nada en `docs/en/`.
- **Cada día, en ops:** un trabajo aparte, `catodo.ingles` (`scripts/ops/edicion.sh`, `src/ops.py edicion`), después de `catodo.preparar`, para que un fallo de la adaptación no retrase ni haga fallar el español. Necesita el episodio en español ya en `main`; retoma desde el paso que falló como el del español, publica sin push (lo empuja ops) y abre un aviso con el enlace, lo añadido y los puntos a comprobar, con «Visto». Necesita el token de Claude, la cuenta de servicio de Google para la voz y las claves de R2, como `catodo.preparar`.
- **En el Mac:** `make ingles FECHA=…` (adapta, voz y montaje, sin publicar), `make simulacro-ingles` y `make publicar-ingles`.

**En marcha desde el 19 de diciembre de 2026:**

- Primer episodio publicado: Cathode 19 (2026-12-18), el que Ulises aprobó al escucharlo, publicado a mano desde el Mac.
- `catodo.ingles` dado de alta en ops (ops#163): de lunes a viernes a las 6:30, con `previousDecisions: sustituye` (el aviso de hoy cierra el de ayer si no se ha visto). El primero, el lunes 21 de diciembre de 2026.
- Apple Podcasts: «Cathode's Tech News», ID 6849674110, https://podcasts.apple.com/us/podcast/cathodes-tech-news/id6849674110. Declarado «sin contenido de terceros», frecuencia diaria, todos los países, como Cátodo.
- Spotify: https://open.spotify.com/show/2XcdmelsCVMvN3Y2kfIOBr (alta con feed externo y código a hola@catodo.es; país España, categoría Business & Technology > Technology).

- Audiencia: el informe de `catodo.audiencia` cuenta las descargas de Cathode aparte («Descargas de Cathode», con sus episodios, apps y países), con las mismas reglas IAB que las de Cátodo y sin sumarlas a ellas (`descargas.ediciones.en` en `metricas/AAAA-Www.json`).
- Web: el color de Cathode es el naranja de su portada (`neon` en `config/en/podcast.yaml`): el logo de neón, los enlaces y los botones de `catodo.es/en/`, y su favicon (la «C.» de Cátodo en naranja, desde el 20 de diciembre de 2026: `python assets/favicon/generar.py f1-c-punto cathode` lo deja en `config/en/` y `src/web_edicion.py` lo copia a `docs/en/`). La web en español sigue en cian.

**Pendiente:** más adelante, dominio propio y redes en inglés.

## Decisiones pendientes

- Subtítulo del podcast (propuesta: "tecnología cada mañana").
- Confirmar el grupo editorial de las fuentes marcadas «por confirmar» en `sources.yaml`.
- Comprobar la marca "Cátodo" en la OEPM y en TMview (clases 9, 38 y 41).
- Valorar una consulta con un abogado (anonimato frente a la identificación del responsable en la política de privacidad, límite de cita, lectura por IA). Las preguntas están en `investigacion/analisis-legal.md`.
- Valorar usar una clave de API de Anthropic para el proceso nocturno en lugar del plan Max.
- Licencia de la sintonía: confirmar que las condiciones de Google Cloud cubren su uso en un podcast.
- Enlaces de Spotify por episodio: hoy no se automatizan (Apple sí).
- Sección fija o muletilla del presentador, si la hay.
- Crear las cuentas de redes y activarlas (sección «Redes»).
