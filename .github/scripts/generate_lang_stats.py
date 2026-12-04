#!/usr/bin/env python3
"""
Genera anillos de progreso (SVG) con los lenguajes más usados en tus
repositorios públicos. Lo ejecuta una GitHub Action de forma automática.

Salida:
    assets/lang-stats-dark.svg   (para el tema oscuro de GitHub)
    assets/lang-stats-light.svg  (para el tema claro de GitHub)

Solo usa la librería estándar de Python: no hay nada que instalar.
"""

import hashlib
import json
import math
import os
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

# ───────────────────────── Configuración ─────────────────────────
USUARIO = os.environ.get("GH_USER", "Javivi0626")
TOKEN = os.environ.get("GITHUB_TOKEN")

# "bytes" -> % según la cantidad de código escrito en cada lenguaje (como GitHub)
# "repos" -> % según cuántos repositorios tienen ese lenguaje como principal
MODO = os.environ.get("STATS_MODE", "bytes")

MAX_LENGUAJES = 6          # cuántos anillos mostrar como máximo
IGNORAR = set()            # lenguajes a ocultar, ej: {"HTML", "CSS"}
CARPETA_SALIDA = Path("assets")

# ───────────────────────── Colores de lenguajes ─────────────────────────
COLORES = {
    "C#": "#A371F7", "C": "#555555", "C++": "#f34b7d", "Python": "#3572A5",
    "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "HTML": "#e34c26",
    "CSS": "#563d7c", "SCSS": "#c6538c", "Java": "#b07219", "Kotlin": "#A97BFF",
    "Swift": "#F05138", "Go": "#00ADD8", "Rust": "#dea584", "PHP": "#4F5D95",
    "Ruby": "#701516", "Dart": "#00B4AB", "Shell": "#89e051",
    "PowerShell": "#012456", "Batchfile": "#C1F12E", "TSQL": "#FACC15", "SQL": "#FACC15",
    "PLpgSQL": "#336790", "Jupyter Notebook": "#DA5B0B", "Vue": "#41b883",
    "Lua": "#000080", "R": "#198CE7", "Visual Basic .NET": "#945db7",
}

# ───────────────────────── Temas (claro / oscuro) ─────────────────────────
TEMAS = {
    "dark": {"pct": "#e6edf3", "nombre": "#c9d1d9", "pista": "#30363d"},
    "light": {"pct": "#1f2328", "nombre": "#57606a", "pista": "#d0d7de"},
}

# ───────────────────────── Medidas del dibujo ─────────────────────────
ANCHO_CELDA = 140
ALTO_CELDA = 150
RADIO = 44
GROSOR = 10
CIRCUNFERENCIA = 2 * math.pi * RADIO
FUENTE = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"


# ═════════════════════════ Consulta a la API ═════════════════════════
def api(url):
    """GET a la API de GitHub y devuelve el JSON."""
    cabeceras = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "lang-stats-generator",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if TOKEN:
        cabeceras["Authorization"] = f"Bearer {TOKEN}"
    peticion = urllib.request.Request(url, headers=cabeceras)
    try:
        with urllib.request.urlopen(peticion, timeout=30) as respuesta:
            return json.load(respuesta)
    except urllib.error.HTTPError as error:
        sys.exit(f"Error {error.code} al consultar {url}: {error.reason}")


def repos_publicos():
    """Repos propios, públicos y que no sean forks."""
    repos, pagina = [], 1
    while True:
        lote = api(
            f"https://api.github.com/users/{USUARIO}/repos"
            f"?per_page=100&type=owner&page={pagina}"
        )
        if not lote:
            break
        repos.extend(lote)
        pagina += 1
    return [r for r in repos if not r["fork"]]


def calcular_totales():
    """Devuelve un Counter {lenguaje: valor} según el modo elegido."""
    repos = repos_publicos()
    totales = Counter()
    if MODO == "repos":
        for repo in repos:
            if repo["language"]:
                totales[repo["language"]] += 1
    else:
        for repo in repos:
            for lenguaje, cantidad in api(repo["languages_url"]).items():
                totales[lenguaje] += cantidad
    for lenguaje in IGNORAR:
        totales.pop(lenguaje, None)
    return totales


# ═════════════════════════ Dibujo del SVG ═════════════════════════
def color_de(lenguaje):
    if lenguaje in COLORES:
        return COLORES[lenguaje]
    tono = int(hashlib.md5(lenguaje.encode()).hexdigest(), 16) % 360
    return f"hsl({tono}, 65%, 55%)"


def formatear_porcentaje(valor):
    texto = f"{valor:.1f}".rstrip("0").rstrip(".")
    return f"{texto}%"


def recortar(nombre, maximo=18):
    return nombre if len(nombre) <= maximo else nombre[: maximo - 1] + "…"


def anillo(indice, x_centro, y_centro, lenguaje, porcentaje, tema):
    color = color_de(lenguaje)
    desplazamiento = CIRCUNFERENCIA * (1 - porcentaje / 100)
    retraso = 0.15 * indice
    return f"""
  <g>
    <circle cx="{x_centro:.1f}" cy="{y_centro}" r="{RADIO}" fill="none"
            stroke="{tema['pista']}" stroke-width="{GROSOR}"/>
    <circle class="anillo" cx="{x_centro:.1f}" cy="{y_centro}" r="{RADIO}" fill="none"
            stroke="{color}" stroke-width="{GROSOR}" stroke-linecap="round"
            stroke-dasharray="{CIRCUNFERENCIA:.2f}" stroke-dashoffset="{desplazamiento:.2f}"
            transform="rotate(-90 {x_centro:.1f} {y_centro})"
            style="animation-delay:{retraso:.2f}s"/>
    <text class="pct" x="{x_centro:.1f}" y="{y_centro + 8}" text-anchor="middle"
          font-size="22" font-weight="700" fill="{tema['pct']}"
          style="animation-delay:{retraso + 0.5:.2f}s">{escape(formatear_porcentaje(porcentaje))}</text>
    <text x="{x_centro:.1f}" y="{y_centro + RADIO + 30}" text-anchor="middle"
          font-size="14" font-weight="600" fill="{tema['nombre']}">{escape(recortar(lenguaje))}</text>
  </g>"""


def construir_svg(items, tema):
    """items = lista de (lenguaje, porcentaje) ya ordenada de mayor a menor."""
    if not items:
        ancho, alto = 3 * ANCHO_CELDA, 90
        cuerpo = (
            f'<text x="{ancho / 2}" y="50" text-anchor="middle" font-size="14" '
            f'fill="{tema["nombre"]}">Aún no hay lenguajes para mostrar 🌱</text>'
        )
    else:
        por_fila = len(items) if len(items) <= 4 else math.ceil(len(items) / 2)
        filas = [items[i : i + por_fila] for i in range(0, len(items), por_fila)]
        ancho = max(por_fila, 3) * ANCHO_CELDA
        alto = len(filas) * ALTO_CELDA + 10
        piezas, indice = [], 0
        for n_fila, fila in enumerate(filas):
            x_inicio = (ancho - len(fila) * ANCHO_CELDA) / 2
            y_centro = 16 + RADIO + GROSOR // 2 + n_fila * ALTO_CELDA
            for n_col, (lenguaje, porcentaje) in enumerate(fila):
                x_centro = x_inicio + n_col * ANCHO_CELDA + ANCHO_CELDA / 2
                piezas.append(anillo(indice, x_centro, y_centro, lenguaje, porcentaje, tema))
                indice += 1
        cuerpo = "".join(piezas)

    descripcion = ", ".join(f"{l} {formatear_porcentaje(p)}" for l, p in items) or "sin datos"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}"
     viewBox="0 0 {ancho} {alto}" role="img" aria-label="Lenguajes más usados: {escape(descripcion)}"
     font-family="{FUENTE}">
  <title>Lenguajes más usados: {escape(descripcion)}</title>
  <style>
    @keyframes llenar {{ from {{ stroke-dashoffset: {CIRCUNFERENCIA:.2f}; }} }}
    @keyframes aparecer {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
    .anillo {{ animation: llenar 1.4s ease-out both; }}
    .pct {{ animation: aparecer 0.8s ease-out both; }}
  </style>{cuerpo}
</svg>
"""


def main():
    totales = calcular_totales()
    suma = sum(totales.values())
    principales = totales.most_common(MAX_LENGUAJES)
    items = [(lenguaje, valor / suma * 100) for lenguaje, valor in principales] if suma else []

    CARPETA_SALIDA.mkdir(exist_ok=True)
    for nombre_tema, tema in TEMAS.items():
        ruta = CARPETA_SALIDA / f"lang-stats-{nombre_tema}.svg"
        ruta.write_text(construir_svg(items, tema), encoding="utf-8")
        print(f"Escrito {ruta}")

    print(f"Modo: {MODO}")
    for lenguaje, porcentaje in items:
        print(f"  {lenguaje}: {formatear_porcentaje(porcentaje)}")
    if not items:
        print("  (sin lenguajes todavía)")


if __name__ == "__main__":
    main()
