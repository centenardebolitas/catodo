"""Avisa a los buscadores (IndexNow: Bing, Yandex, Seznam, Naver…) de las páginas nuevas de catodo.es.

Uso:
    python src/indexnow.py [--desde COMMIT] [--hasta COMMIT] [--simulacro]
    python src/indexnow.py --url https://catodo.es/episodios/AAAA-MM-DD.html

Lo lanza .github/workflows/indexnow.yml cuando GitHub Pages termina de desplegar main: así
las páginas ya están en la web cuando el buscador va a buscarlas. Avisa de las páginas de
docs/ que han cambiado en ese commit (por defecto, HEAD~1..HEAD): la del episodio nuevo, la
portada y, si se ha regenerado todo, las demás. legal.html no (lleva noindex).

La clave está en config/podcast.yaml (indexnow) y en docs/<clave>.txt, que es lo que el
buscador mira para saber que el sitio es nuestro. No es secreta.

Si el aviso falla, se apunta y ya: nunca termina con error, porque no es motivo para que
falle nada más. Bing también lee el sitemap, solo que más tarde.
"""

import argparse
import subprocess
import sys

import requests

from comun import RAIZ, cargar_yaml

API = "https://api.indexnow.org/indexnow"
NO_INDEXAR = {"docs/legal.html"}


def url_de(fichero, web):
    """docs/index.html → https://catodo.es/; docs/temas/index.html → https://catodo.es/temas/;
    docs/episodios/X.html → https://catodo.es/episodios/X.html."""
    if not fichero.startswith("docs/") or not fichero.endswith(".html") or fichero in NO_INDEXAR:
        return None
    ruta = fichero[len("docs/"):]
    if ruta == "index.html" or ruta.endswith("/index.html"):
        ruta = ruta[:-len("index.html")]
    return f"{web}/{ruta}"


def cambiadas(desde, hasta, web):
    """Las URL de las páginas de docs/ que existen en `hasta` y han cambiado desde `desde`."""
    salida = subprocess.run(["git", "diff", "--name-only", "--diff-filter=AM", desde, hasta, "--", "docs"],
                            cwd=RAIZ, check=True, capture_output=True, text=True).stdout
    urls = [url_de(f, web) for f in salida.split()]
    # La portada primero: si el buscador recorta la lista, que sea por el final.
    return sorted({u for u in urls if u}, key=lambda u: (u != f"{web}/", u))


def peticion(urls, cfg):
    web = cfg["web"].rstrip("/")
    clave = cfg["indexnow"]
    return {"host": web.split("://", 1)[1], "key": clave, "keyLocation": f"{web}/{clave}.txt", "urlList": urls}


def avisar(urls, cfg):
    """Manda las URL a IndexNow. Devuelve None si ha ido bien o el problema, sin lanzar nada."""
    if not urls:
        return None
    try:
        r = requests.post(API, json=peticion(urls, cfg), timeout=30,
                          headers={"Content-Type": "application/json; charset=utf-8"})
    except requests.RequestException as e:
        return f"IndexNow no responde: {e}"
    if r.status_code not in (200, 202):
        return f"IndexNow: HTTP {r.status_code}: {r.text[:300]}"
    return None


def main():
    parser = argparse.ArgumentParser(description="Avisa a IndexNow de las páginas nuevas de catodo.es")
    parser.add_argument("--desde", default="HEAD~1")
    parser.add_argument("--hasta", default="HEAD")
    parser.add_argument("--url", action="append", help="avisa de esta URL (se puede repetir) en vez de mirar git")
    parser.add_argument("--simulacro", action="store_true", help="enseña lo que mandaría, sin mandarlo")
    args = parser.parse_args()

    cfg = cargar_yaml("podcast.yaml")
    if not cfg.get("indexnow"):
        print("No hay clave de IndexNow (indexnow en config/podcast.yaml): nada que hacer.")
        return
    try:
        urls = args.url or cambiadas(args.desde, args.hasta, cfg["web"].rstrip("/"))
    except subprocess.CalledProcessError as e:
        print(f"::warning::IndexNow: no he podido ver qué páginas han cambiado ({e.stderr.strip()}).")
        return
    if not urls:
        print("Ninguna página nueva o cambiada: nada que avisar.")
        return
    print(f"{len(urls)} páginas:", *urls, sep="\n  ")
    if args.simulacro:
        return
    problema = avisar(urls, cfg)
    # ::warning:: lo destaca en el resumen de GitHub Actions; fuera de Actions es una línea más.
    print(f"::warning::{problema}" if problema else "IndexNow avisado.", file=sys.stderr if problema else sys.stdout)


if __name__ == "__main__":
    main()
