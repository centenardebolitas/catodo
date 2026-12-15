Iconos de [Simple Icons](https://simpleicons.org) (CC0 1.0), solo el trazado:
https://cdn.jsdelivr.net/npm/simple-icons@16.41.0/icons/<nombre>.svg
(Apple Podcasts, Spotify, Pocket Casts, RSS, Telegram, Instagram, Facebook y YouTube son iguales
en la 13.21.0; Bluesky y Threads, los dibujos actuales de la 16.41.0).

Dos que no están en Simple Icons como icono:
- ivoox.svg: el icono oficial de iVoox (static-nweb.ivoox.com) en una sola tinta, con la «i» calada.
- amazonmusic.svg: la marca del icono de la app de Amazon Music («music» con la sonrisa con
  flecha debajo), compuesta con los trazados de su logotipo oficial (Simple Icons 13.21.0; la 16
  lo quitó): la palabra «music» tal cual y la sonrisa, al 125 % y centrada debajo. El kit de
  podcasters.amazon.com (Herramientas de promoción) solo trae botones «Escuchar en» con el
  logotipo entero, sin icono suelto.

`src/feed.py` los mete en línea (con `currentColor`): en los botones «Escúchalo en» y «Síguelo en»
(`escucha_y_sigue`) y en el pie. Cada uno, en `config/podcast.yaml` (`escuchar` y `redes`, campo
`icono`). Las marcas son de sus titulares; Apple Podcasts y Spotify se usan como piden sus guías
(en una fila de iconos de forma y tamaño parecidos, sin recolorear: blanco y, al pasar el ratón,
su color).
