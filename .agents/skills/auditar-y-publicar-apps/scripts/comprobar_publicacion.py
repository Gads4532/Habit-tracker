"""Compara una compilación local con sus archivos públicos sin enviar contenido local."""
import argparse
import hashlib
import secrets
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class SinRedirecciones(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def huella(fuente, limite):
    suma = hashlib.sha256()
    total = 0
    while True:
        parte = fuente.read(65536)
        if not parte:
            return suma.hexdigest(), total
        total += len(parte)
        if total > limite:
            raise ValueError("el archivo supera el límite de lectura")
        suma.update(parte)


def comprobar():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="URL base pública con el subdirectorio de la app")
    parser.add_argument("--raiz", type=Path, default=Path("."))
    parser.add_argument("--archivo", action="append", help="Ruta relativa. Puede repetirse")
    parser.add_argument("--sin-cache", action="store_true")
    args = parser.parse_args()
    base = urlsplit(args.url)
    local = base.scheme == "http" and base.hostname in {"localhost", "127.0.0.1", "::1"}
    if (not base.hostname or base.username is not None or base.password is not None
            or base.query or base.fragment or (base.scheme != "https" and not local)):
        parser.error("Usa HTTPS o un servidor local, sin credenciales, consulta ni fragmento.")
    raiz = args.raiz.resolve()
    rutas = []
    for nombre in dict.fromkeys(args.archivo or ["index.html"]):
        if (set(nombre.split("/")) & {"", ".", ".."} or "\\" in nombre
                or any(ord(c) < 32 for c in nombre)):
            parser.error("Se necesitan rutas relativas sin segmentos vacíos, punto ni retroceso.")
        ruta = (raiz / nombre).resolve()
        if not ruta.is_relative_to(raiz) or not ruta.is_file():
            parser.error("Falta un archivo local o la ruta sale de la raíz.")
        rutas.append((nombre, ruta))
    cliente = build_opener(SinRedirecciones())
    estado = 0
    sufijo = "?revision=" + secrets.token_hex(8) if args.sin_cache else ""
    cabeceras = {"Accept-Encoding": "identity"}
    if args.sin_cache:
        cabeceras["Cache-Control"] = "no-cache"
    for nombre, ruta in rutas:
        url = args.url.rstrip("/") + "/" + quote(nombre) + sufijo
        try:
            with ruta.open("rb") as archivo:
                esperado, _ = huella(archivo, 128 * 1024 * 1024)
            with cliente.open(Request(url, headers=cabeceras), timeout=25) as respuesta:
                if respuesta.status != 200:
                    raise ValueError(f"HTTP {respuesta.status}")
                recibido, cantidad = huella(respuesta, 128 * 1024 * 1024)
            if esperado != recibido:
                estado = max(1, estado)
                print(f"DIFERENTE  {nombre}  local {esperado[:16]}  remoto {recibido[:16]}")
            else:
                print(f"OK  {nombre}  {cantidad} bytes  SHA-256 {esperado[:16]}")
        except HTTPError as exc:
            estado = 2
            print(f"ERROR  {nombre}  HTTP {exc.code}", file=sys.stderr)
        except (URLError, OSError, ValueError) as exc:
            estado = 2
            print(f"ERROR  {nombre}  {exc}", file=sys.stderr)
    return estado


if __name__ == "__main__":
    sys.exit(comprobar())
