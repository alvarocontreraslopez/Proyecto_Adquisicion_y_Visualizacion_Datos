"""Bloque 4 · Mundial 2026: fecha de nacimiento, grandes ligas y estadios.

Todos los datos se obtienen por API:
  · football-data.org  -> convocados del Mundial, plantillas de los clubes de las
                          cinco grandes ligas y partidos (alineaciones/cambios).
  · OpenStreetMap v0.6 -> geometría de los estadios (latitud y longitud).

Uso:
    pip install pandas plotly streamlit openpyxl scipy
    export FOOTBALL_DATA_TOKEN=<tu token>     # o bien:  --token <tu token>
    python Bloque_4.py                        # descarga y prepara resultados_b4/
    streamlit run Bloque_4.py                 # abre el panel interactivo
    python Bloque_4.py --refrescar            # ignora la caché y vuelve a consultar

Opcional, junto al script: partidosWC26.xlsx (mapa de estadios) y
jugadoresWC2026.xlsx (minutos jugados del Bloque 1).
El token NO debe escribirse en el código ni subirse al repositorio.
"""

import argparse
from getpass import getpass
import hashlib
import json
import os
import re
import shutil
import sys
import time
import unicodedata
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
import plotly.express as px

BASE = Path(__file__).resolve().parent
OUT = BASE / "resultados_b4"
API = "https://api.football-data.org/v4"
# código de la competición: (nombre, nº de clubes esperados en 2025/26)
LIGAS = {"PL": ("Premier League", 20), "PD": ("La Liga", 20),
         "BL1": ("Bundesliga", 18), "SA": ("Serie A", 20), "FL1": ("Ligue 1", 18)}
MESES = "Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic".split()
DIAS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


# ───────────────────────────── Descarga con caché ─────────────────────────────
def descargar(url, token=None):
    """Descarga una URL y la guarda en caché (una por URL) para no repetir llamadas.

    El plan gratuito de football-data.org admite 10 llamadas por minuto, de ahí la
    espera entre peticiones. Ante un 429 se espera un minuto y se reintenta una vez.
    """
    carpeta = OUT / "cache"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / hashlib.sha256(url.encode()).hexdigest()
    if ruta.exists():
        return ruta.read_bytes()
    headers = {"User-Agent": "ICAI-Proyecto-Mundial-2026/1.0"}
    if token:
        headers["X-Auth-Token"] = token
        if "/matches" in url:  # desplegar alineaciones y cambios en el listado
            headers.update({"X-Unfold-Lineups": "true", "X-Unfold-Subs": "true"})
    for intento in range(2):
        if token:
            time.sleep(6.2)
        try:
            with urlopen(Request(url, headers=headers), timeout=35) as respuesta:
                contenido = respuesta.read()
            break
        except HTTPError as error:
            if error.code != 429 or intento:
                raise
            time.sleep(60)
    temporal = ruta.with_suffix(f".{os.getpid()}.tmp")
    temporal.write_bytes(contenido)
    temporal.replace(ruta)
    return contenido


def api(ruta, token):
    return json.loads(descargar(API + ruta, token))


def normalizar(texto):
    """Minúsculas, sin tildes ni signos: 'Ñandú-Ç' -> 'nandu c'."""
    ascii_ = unicodedata.normalize("NFKD", str(texto).casefold())
    return " ".join(re.findall("[a-z0-9]+", "".join(c for c in ascii_ if not unicodedata.combining(c))))


# ─────────────────── Convocados y plantillas (football-data.org) ───────────────────
def convocatoria(token):
    """Jugadores de las 48 selecciones del Mundial 2026 (una sola consulta)."""
    datos = api("/competitions/WC/teams?season=2026", token)
    filas = [(eq["name"], p["id"], p["name"], p.get("dateOfBirth"), p.get("position"), p.get("nationality"))
             for eq in datos["teams"] for p in eq.get("squad") or [] if p.get("id")]
    df = pd.DataFrame(filas, columns=["seleccion", "id", "jugador", "fecha", "posicion", "nacionalidad"])
    if df.empty:
        raise ValueError("La API no devolvió plantillas del Mundial 2026: revisa el token y el plan.")
    df = df.drop_duplicates("id")
    df["fecha"] = pd.to_datetime(df.fecha, format="%Y-%m-%d", errors="coerce")
    avisos = []
    if len(datos["teams"]) != 48:
        avisos.append(f"La API devuelve {len(datos['teams'])} selecciones y se esperaban 48.")
    vacias = [eq["name"] for eq in datos["teams"] if not eq.get("squad")]
    if vacias:
        avisos.append("Selecciones sin plantilla en la API: " + ", ".join(vacias))
    return df, avisos


def plantillas_ligas(token):
    """Plantillas de los clubes de las cinco ligas -> {id de jugador: liga}.

    Se intenta primero la temporada 2025/26 (la inmediatamente anterior al Mundial).
    Si el plan no da acceso al histórico, se usa la temporada vigente y se anota.
    Las plantillas de la API son las vigentes en el momento de la consulta.
    """
    liga_por_id, fuentes = {}, []
    for codigo, (liga, esperados) in LIGAS.items():
        equipos, temporada, aviso = [], None, ""
        for filtro in ("?season=2025", ""):
            try:
                datos = api(f"/competitions/{codigo}/teams{filtro}", token)
                equipos = datos["teams"]
                temporada = str(datos["season"]["startDate"])[:4]
                aviso = "Consulta completada" + ("" if filtro else " (sin filtrar temporada)")
                break
            except (OSError, ValueError, KeyError) as error:  # URLError, timeout, JSON inválido…
                aviso = str(error)
        con_plantilla = 0
        for equipo in equipos:
            plantilla = equipo.get("squad") or []
            con_plantilla += bool(plantilla)
            for persona in plantilla:
                if persona.get("id"):
                    liga_por_id.setdefault(persona["id"], liga)
        fuentes.append((liga, temporada, esperados, len(equipos), con_plantilla, aviso))
    return liga_por_id, pd.DataFrame(fuentes, columns=[
        "liga", "temporada_API", "clubes_esperados", "equipos_API", "plantillas_API", "estado_API"])


def analizar(token):
    """Asigna a cada convocado la liga cuyo club tiene su ID en la plantilla.

    Si las plantillas de las cinco ligas están completas, quien no aparece juega en
    'Otras ligas'. Si falta alguna, puede estar en una plantilla ausente y queda
    como 'Sin determinar' (así el rango mínimo-máximo del análisis es honesto).
    """
    mundial, avisos = convocatoria(token)
    liga_por_id, fuentes = plantillas_ligas(token)
    completas = bool((fuentes.plantillas_API == fuentes.clubes_esperados).all())
    resto = "Otras ligas" if completas else "Sin determinar"
    mundial["liga"] = mundial.id.map(liga_por_id).fillna(resto)
    if not completas:
        avisos.append("Plantillas de ligas incompletas: los no localizados quedan como 'Sin determinar'.")
    return mundial, liga_por_id, fuentes, avisos


# ───────────────────────────── Estadísticas y texto ─────────────────────────────
def texto_nacimientos(meses, total):
    """Compara el primer y el último trimestre con una distribución uniforme."""
    n = int(meses.sum())
    if n == 0:
        return f"De {total} convocados, ninguno tiene fecha de nacimiento."
    dias = np.array(DIAS)
    esperado = n * dias / dias.sum()
    q1, q4 = int(meses.iloc[:3].sum()), int(meses.iloc[-3:].sum())
    texto = (f"De {total} convocados, {n} tienen fecha de nacimiento. Enero–marzo reúne {q1} ({100*q1/n:.1f}%) y "
             f"octubre–diciembre {q4} ({100*q4/n:.1f}%); con nacimientos repartidos de forma uniforme se esperaría "
             f"un {100*dias[:3].sum()/dias.sum():.1f}% y un {100*dias[-3:].sum()/dias.sum():.1f}%. ")
    try:
        from scipy.stats import chisquare
        p = chisquare(meses.values, esperado).pvalue
    except ImportError:
        return texto + "(Instala scipy para contrastar estadísticamente la distribución.)"
    if p < 0.05:
        texto += (f"El contraste χ² frente a la distribución uniforme es significativo (p={p:.3f}). "
                  + ("Hay más nacimientos al inicio del año que al final, compatible con el efecto de edad relativa. "
                     if q1 > q4 else "Pero no en el sentido del efecto de edad relativa. "))
    else:
        texto += f"El contraste χ² no es significativo (p={p:.3f}): no hay evidencia de que se aparte de la uniforme. "
    return texto + "Medir una ventaja deportiva exigiría comparar con la población de referencia y con el rendimiento."


def estadisticas(df):
    grandes = [info[0] for info in LIGAS.values()]
    clasificacion = df.liga.value_counts().reindex(grandes, fill_value=0).sort_values(ascending=False)
    total, cinco = len(df), int(clasificacion.sum())
    pendientes = int(df.liga.eq("Sin determinar").sum())
    por_pais = pd.crosstab(df.seleccion, df.liga).reindex(
        columns=grandes + ["Otras ligas", "Sin determinar"], fill_value=0)
    meses = df.fecha.dt.month.value_counts().reindex(range(1, 13), fill_value=0)
    meses.index = MESES
    # 2018 y 2022: datos del enunciado. 2026: recuento propio (mínimo y máximo si hay pendientes).
    historia = pd.DataFrame({"Mundial": ["2018", "2022", "2026"], "Convocados": [736, 831, total],
                             "Cinco ligas": [385, 417, cinco], "Pendientes": [0, 0, pendientes]})
    historia["Mínimo (%)"] = 100 * historia["Cinco ligas"] / historia.Convocados
    historia["Máximo (%)"] = 100 * (historia["Cinco ligas"] + historia.Pendientes) / historia.Convocados
    lider = ", ".join(clasificacion.index[clasificacion.eq(clasificacion.max())])
    inf, sup = historia.iloc[-1][["Mínimo (%)", "Máximo (%)"]]
    p18, p22 = historia.iloc[0]["Mínimo (%)"], historia.iloc[1]["Mínimo (%)"]
    direccion = "menor" if sup < p22 else "mayor" if inf > p22 else "no concluyente"
    comparacion = (f"es {direccion} respecto a 2022. El cambio coincide con la ampliación del Mundial. "
                   if direccion != "no concluyente"
                   else "el rango incluye el valor de 2022, así que no es concluyente. ")
    texto = [
        texto_nacimientos(meses, total),
        f"{lider} encabeza el recuento con {clasificacion.max()} convocados. Las cinco ligas suman {cinco}; "
        f"{pendientes} quedan sin clasificar. La convocatoria incluye a quienes viajaron sin jugar minutos.",
        f"La proporción pasó del {p18:.2f}% en 2018 al {p22:.2f}% en 2022 ({p22-p18:+.1f} puntos, sin ampliación). "
        f"En 2026 queda entre {inf:.2f}% y {sup:.2f}%: {comparacion}"
        "Tres ediciones no permiten atribuirle un efecto causal."]
    return meses, clasificacion, por_pais, historia, texto


# ───────────────────────────── Estadios (OpenStreetMap) ─────────────────────────────
# La API v0.6 no busca por nombre: se consultan por identificador. Para cada recinto
# se guarda el ID de OSM y la posición aproximada, que sirve para validar el ID.
_SEDES = [
    ("Estadio Azteca", "way/4758704", 19.303, -99.150),
    ("Estadio Akron", "way/133439454", 20.681, -103.463),
    ("BMO Field", "way/663457707", 43.633, -79.419),
    ("SoFi Stadium", "way/860635712", 33.953, -118.339),
    ("Gillette Stadium", "relation/18511570", 42.091, -71.264),
    ("MetLife Stadium", "way/24221553", 40.814, -74.074),
    ("Lincoln Financial Field", "way/32891768", 39.901, -75.168),
    ("Lumen Field", "relation/5838734", 47.595, -122.332),
    ("Mercedes-Benz Stadium", "way/536744534", 33.755, -84.401),
    ("Levi's Stadium", "way/296503400", 37.403, -121.970),
    ("NRG Stadium", "way/119422708", 29.685, -95.411),
    ("Arrowhead Stadium", "way/65960012", 39.049, -94.484),
    ("Hard Rock Stadium", "way/171419981", 25.958, -80.239),
    ("AT&T Stadium", "way/47086748", 32.748, -97.093),
    ("Estadio BBVA", "way/346397099", 25.669, -100.244),
    ("BC Place", "way/24705904", 49.277, -123.112)]
SEDES = {n: i for n, i, _, _ in _SEDES}
ESPERADA = {n: (la, lo) for n, _, la, lo in _SEDES}
# Nombre de FIFA para cada sede, en el mismo orden que _SEDES.
FIFA_SEDES = dict(zip(["Mexico City", "Guadalajara", "Toronto", "Los Angeles", "Boston", "New York New Jersey",
                       "Philadelphia", "Seattle", "Atlanta", "San Francisco Bay Area", "Houston", "Kansas City",
                       "Miami", "Dallas", "Monterrey", "Vancouver"], SEDES))
# Otros nombres con los que aparecen los recintos (patrocinios y denominaciones locales).
ALIAS_SEDES = {"Estadio Banorte": "Estadio Azteca", "Estadio Ciudad de Mexico": "Estadio Azteca",
               "Estadio Guadalajara": "Estadio Akron", "Estadio Monterrey": "Estadio BBVA",
               "BC Place Vancouver": "BC Place", "GEHA Field at Arrowhead Stadium": "Arrowhead Stadium"}
TOLERANCIA = 0.15  # grados (~15 km) entre la posición obtenida y la esperada


def sede_canonica(nombre):
    claves = {normalizar(k): k for k in SEDES}
    claves.update({normalizar(k + " Stadium"): v for k, v in FIFA_SEDES.items()})
    claves.update({normalizar(a): c for a, c in ALIAS_SEDES.items()})
    # El nombre puede venir como 'Seattle Stadium (Lumen Field)': se prueba cada parte.
    for parte in re.split(r"[()]", nombre):
        if normalizar(parte) in claves:
            return claves[normalizar(parte)]
    raise ValueError("Nombre de estadio sin equivalencia OSM")


def coordenadas(nombre):
    """Centro de la geometría del estadio devuelta por la API v0.6 de OSM."""
    canonico = sede_canonica(nombre)
    objeto = SEDES[canonico]
    datos = json.loads(descargar(f"https://api.openstreetmap.org/api/0.6/{objeto}/full.json"))["elements"]
    tipo, ident = objeto.split("/")
    principal = next(e for e in datos if e["type"] == tipo and e["id"] == int(ident))
    if tipo == "way":
        ids = set(principal["nodes"])
    else:  # relación: se usan solo los contornos exteriores
        exteriores = {m["ref"] for m in principal["members"] if m["type"] == "way" and m["role"] in ("outer", "")}
        ids = {i for e in datos if e["type"] == "way" and e["id"] in exteriores for i in e["nodes"]}
    nodos = [e for e in datos if e["type"] == "node" and e["id"] in ids]
    if not nodos:
        raise ValueError("Geometría vacía")
    lat = (min(n["lat"] for n in nodos) + max(n["lat"] for n in nodos)) / 2
    lon = (min(n["lon"] for n in nodos) + max(n["lon"] for n in nodos)) / 2
    elat, elon = ESPERADA[canonico]
    if abs(lat - elat) > TOLERANCIA or abs(lon - elon) > TOLERANCIA:
        raise ValueError(f"Coordenadas fuera de la zona esperada para {canonico}: revisa el ID de OSM")
    return lat, lon, "https://www.openstreetmap.org/" + objeto


def extraer_sedes(partidos):
    filas = []
    for nombre in partidos.estadio.unique():
        try:
            lat, lon, url = coordenadas(nombre)
            estado = "Localizado"
        except (OSError, ValueError, KeyError, StopIteration) as exc:
            lat, lon, url, estado = None, None, None, str(exc) or type(exc).__name__
        filas.append((nombre, lat, lon, url, estado))
    return pd.DataFrame(filas, columns=["estadio", "latitud", "longitud", "url_osm", "estado"])


def cargar_partidos(ruta):
    """Lee partidosWC26.xlsx (Bloque 1) y valida estadio, ronda y marcadores."""
    tabla = pd.read_excel(ruta)
    for c in ("estadio", "ronda"):
        tabla[c] = tabla[c].astype("string").str.strip()
        if tabla[c].fillna("").eq("").any():
            raise ValueError(f"Faltan valores en {c}")
    if tabla.index_partido.isna().any() or tabla.index_partido.duplicated().any():
        raise ValueError("Revisa los identificadores de partido.")
    marcadores = tabla[["marcador_local", "marcador_visitante"]].apply(pd.to_numeric)
    if marcadores.isna().any().any() or ((marcadores < 0) | (marcadores % 1 != 0)).any().any():
        raise ValueError("Marcadores incompletos o inválidos")
    tabla["goles"] = marcadores.sum(axis=1).astype(int)
    return tabla


def resumen_sedes(tabla, sedes, ronda):
    vista = tabla if ronda == "Todas" else tabla[tabla.ronda.eq(ronda)]
    resumen = vista.groupby("estadio", as_index=False).agg(partidos=("index_partido", "size"), goles=("goles", "sum"))
    return resumen.merge(sedes, on="estadio", how="left", validate="one_to_one")


# ───────────────────────────── Gráficos ─────────────────────────────
def graficos(df):
    meses, clasif, paises, historia, texto = estadisticas(df)
    ancho = paises.div(paises.sum(axis=1), axis=0) * 100
    hist = px.bar(historia, x="Mundial", y="Mínimo (%)", text_auto=".1f", hover_data=["Convocados", "Cinco ligas", "Máximo (%)"],
                  title="Cuota de las cinco ligas entre los convocados")
    hist.update_xaxes(type="category")
    return [
        px.bar(x=meses.index, y=meses.values, labels={"x": "Mes de nacimiento", "y": "Convocados"}, title="Nacimientos por mes"),
        px.bar(x=clasif.index, y=clasif.values, text_auto=True, labels={"x": "Liga", "y": "Convocados"},
               title="Representación de las cinco grandes ligas"),
        px.bar(ancho, orientation="h", labels={"value": "Convocados (%)", "seleccion": "Selección", "liga": "Liga"},
               height=1050, title="Composición de cada selección en la convocatoria"), hist], texto


def mapa(tabla):
    visibles = tabla.dropna(subset=["latitud", "longitud"])
    return px.scatter_map(visibles, lat="latitud", lon="longitud", size="partidos", color="goles",
                          hover_name="estadio", hover_data=["partidos", "goles"], size_max=34,
                          color_continuous_scale="Viridis", center={"lat": 36, "lon": -100}, zoom=2.2,
                          map_style="carto-positron", height=580, title="Estadios del Mundial 2026")


# ───────────────────────────── ¿Quién llegó a jugar? ─────────────────────────────
def minutos_grupo(df):
    """Cruza por nombre el Excel del curso con los convocados de la API para saber su liga.

    Solo se acepta una coincidencia única (nombre idéntico o uno contenido en el otro con
    al menos dos palabras en común); el resto queda como 'Sin determinar'.
    """
    ruta = next((BASE / n for n in ("jugadoresWC2026.xlsx", "jugadoresWC26.xlsx") if (BASE / n).is_file()), None)
    if ruta is None:
        return None
    jugadores = pd.read_excel(ruta)
    if "nombre_jugador" not in jugadores.columns:
        jugadores = jugadores.reset_index()
    api_nombres = [(frozenset(normalizar(f.jugador).split()), f.liga) for f in df.itertuples()]
    exactos = {}
    for palabras, liga in api_nombres:
        exactos.setdefault(palabras, []).append(liga)

    def liga_de(nombre):
        palabras = frozenset(normalizar(nombre).split())
        candidatos = exactos.get(palabras) or [l for p, l in api_nombres
                                               if len(palabras & p) >= 2 and (palabras <= p or p <= palabras)]
        return candidatos[0] if len(candidatos) == 1 else "Sin determinar"

    jugadores["liga"] = jugadores.nombre_jugador.map(liga_de)
    minutos = pd.to_numeric(jugadores.minutos_jugados, errors="coerce")
    jugadores["con_minutos"] = (minutos > 0).astype("Int64").mask(minutos.isna())
    return jugadores


def apariciones(codigo, temporada, token):
    """Una consulta por competición. Solo cuentan titulares y cambios en partidos finalizados."""
    registros, completos = set(), 0
    url = f"/competitions/{codigo}/matches?season={temporada}"
    try:
        partidos = api(url, token)["matches"]
        for partido in partidos:
            if partido.get("status") != "FINISHED":
                continue
            for lado in ("homeTeam", "awayTeam"):
                equipo = partido[lado]
                for persona in equipo.get("lineup") or []:
                    if persona.get("id"):
                        registros.add((persona["id"], persona["name"], equipo["name"]))
            for cambio in partido.get("substitutions") or []:
                for campo in ("playerIn", "playerOut"):
                    p = cambio.get(campo) or {}
                    if p.get("id"):
                        registros.add((p["id"], p["name"], cambio["team"]["name"]))
            if all(len(partido[lado].get("lineup") or []) == 11 for lado in ("homeTeam", "awayTeam")):
                completos += 1
        return registros, completos, f"{len(partidos)} partidos devueltos"
    except (OSError, KeyError, ValueError) as exc:
        return registros, completos, str(exc)


def cruce_apariciones(token, mundial, liga_por_id):
    """Por liga: jugadores de sus clubes, cuántos fueron convocados y cuántos jugaron (por ID)."""
    reg_wc, completos_wc, estado = apariciones("WC", 2026, token)
    ids_wc, ids_convocados = {p[0] for p in reg_wc}, set(mundial.id)
    resumen, detalle = [], []
    for codigo, (liga, _) in LIGAS.items():
        reg, completos, info = apariciones(codigo, 2025, token)
        ids = {i for i, l in liga_por_id.items() if l == liga} | {p[0] for p in reg}
        for pid, nombre, club in sorted(reg):
            detalle.append((liga, pid, nombre, club, pid in ids_wc))
        resumen.append((liga, len(ids), len(ids & ids_convocados), len(ids & ids_wc) if ids_wc else None,
                        completos, completos_wc, info, estado))
    pd.DataFrame(detalle, columns=["liga", "id", "nombre", "club", "aparicion_mundial_confirmada"]).to_csv(
        OUT / "apariciones_ligas_api.csv", index=False)
    return pd.DataFrame(resumen, columns=[
        "liga", "jugadores_distintos_API", "convocados_mundial", "mundialistas_confirmados",
        "partidos_liga_con_ambos_onces", "partidos_mundial_con_ambos_onces", "consulta_liga", "consulta_mundial"])


# ───────────────────────────── Preparación y panel ─────────────────────────────
def preparar(token, partidos_xlsx=None):
    OUT.mkdir(exist_ok=True)
    df, liga_por_id, fuentes, avisos = analizar(token)
    cruce_apariciones(token, df, liga_por_id).to_csv(OUT / "cruce_api.csv", index=False)
    grupo = minutos_grupo(df)
    if grupo is not None:
        grupo.to_csv(OUT / "jugadores_grupo.csv", index=False)
    df.to_csv(OUT / "convocados.csv", index=False)
    fuentes.to_csv(OUT / "cobertura_api.csv", index=False)
    figuras, texto = graficos(df)
    for i, figura in enumerate(figuras, 1):
        figura.write_html(OUT / f"grafico_{i}.html")
    (OUT / "conclusiones.txt").write_text("\n\n".join(texto), encoding="utf-8")
    print(*avisos, *texto, sep="\n")
    print(fuentes.to_string(index=False))
    ruta = Path(partidos_xlsx) if partidos_xlsx else BASE / "partidosWC26.xlsx"
    if ruta.is_file():
        sedes = extraer_sedes(cargar_partidos(ruta))
        sedes.to_excel(OUT / "estadios.xlsx", index=False)
        print(f"Sedes localizadas: {sedes.latitud.notna().sum()}/{len(sedes)}")
        for fila in sedes[sedes.latitud.isna()].itertuples():
            print(f"  · {fila.estadio}: {fila.estado}")
    else:
        print(f"Para el mapa, coloca {ruta.name} junto al script (o usa --partidos) y vuelve a ejecutar.")


def panel():
    import streamlit as st
    st.set_page_config(page_title="Mundial 2026", layout="wide")
    st.title("Mundial 2026 · Convocados, ligas y estadios")
    if not (OUT / "convocados.csv").exists():
        st.info("Primero ejecuta python Bloque_4.py desde la carpeta del proyecto.")
        return
    df = pd.read_csv(OUT / "convocados.csv", parse_dates=["fecha"])
    figuras, texto = graficos(df)
    jug, lig, sed = st.tabs(["Nacimientos", "Cinco grandes ligas", "Estadios"])
    with jug:
        st.plotly_chart(figuras[0])
        st.write(texto[0])
    with lig:
        st.plotly_chart(figuras[1])
        st.write(texto[1])
        distrib = estadisticas(df)[2]
        seleccion = st.selectbox("Ver recuento de una selección", distrib.index)
        st.dataframe(distrib.loc[[seleccion]])
        mayores = distrib.loc[seleccion]
        st.write(f"{seleccion}: {', '.join(mayores.index[mayores.eq(mayores.max())])} encabeza la distribución con {mayores.max()} convocados.")
        st.plotly_chart(figuras[2])
        st.plotly_chart(figuras[3])
        st.write(texto[2])
        st.caption("Liga según el ID del jugador en las plantillas de club de football-data.org. Esas plantillas son las "
                   "vigentes al consultar: un fichaje posterior al Mundial puede alterar la clasificación. "
                   "Las plantillas disponibles pueden ser parciales.")
        if (OUT / "jugadores_grupo.csv").is_file():
            grupo = pd.read_csv(OUT / "jugadores_grupo.csv")
            st.subheader("¿Cuántos llegaron a jugar según el Excel del grupo?")
            conteo = grupo.groupby("liga").con_minutos.agg(convocados="size", con_minutos="sum")
            st.dataframe(conteo)
            st.caption(f"Filas sin minutos informados: {grupo.con_minutos.isna().sum()}. "
                       f"Sin liga determinada: {int(grupo.liga.eq('Sin determinar').sum())}.")
        st.subheader("Participación confirmada por football-data.org")
        st.dataframe(pd.read_csv(OUT / "cruce_api.csv"), hide_index=True)
        st.caption("Cruce por ID entre futbolistas de las ligas, convocados y titulares o sustituciones del Mundial. "
                   "Con cobertura parcial, el recuento es un mínimo. Un hueco indica datos insuficientes. "
                   "Un jugador con dos ligas puede aparecer en ambas en esta tabla.")
        with st.expander("Cobertura de las consultas a la API por liga"):
            st.dataframe(pd.read_csv(OUT / "cobertura_api.csv"))
    with sed:
        ruta = BASE / "partidosWC26.xlsx"
        if not ruta.exists() or not (OUT / "estadios.xlsx").exists():
            st.info("Coloca partidosWC26.xlsx junto al script y ejecuta python Bloque_4.py para preparar el mapa.")
            return
        partidos = cargar_partidos(ruta)
        sedes = pd.read_excel(OUT / "estadios.xlsx")
        ronda = st.selectbox("Ronda", ["Todas", *partidos.ronda.unique()])
        vista = resumen_sedes(partidos, sedes, ronda)
        st.write(f"{vista.partidos.sum()} partidos · {vista.goles.sum()} goles, excluidas las tandas.")
        if vista.latitud.isna().any():
            st.warning("Sedes pendientes: " + ", ".join(vista.loc[vista.latitud.isna(), "estadio"]))
        if vista.latitud.notna().any():
            st.plotly_chart(mapa(vista))
        st.caption("Área: partidos. Color: goles. Coordenadas © OpenStreetMap contributors (ODbL). Fondo © CARTO y OpenStreetMap.")
        st.dataframe(vista)


if __name__ == "__main__":
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    if get_script_run_ctx(suppress_warning=True):
        panel()
    else:
        parser = argparse.ArgumentParser(description="Prepara los datos del Mundial 2026")
        parser.add_argument("--token", help="Token de football-data.org (o variable FOOTBALL_DATA_TOKEN)")
        parser.add_argument("--partidos", help="Excel con los partidos y sus estadios (por defecto partidosWC26.xlsx)")
        parser.add_argument("--refrescar", action="store_true", help="Ignora la caché y vuelve a consultar las APIs")
        args = parser.parse_args()
        if args.refrescar:
            shutil.rmtree(OUT / "cache", ignore_errors=True)
        token = (args.token or os.getenv("FOOTBALL_DATA_TOKEN") or getpass("Token de football-data.org: ")).strip()
        if not token:
            sys.exit("Se necesita un token de football-data.org (--token o variable FOOTBALL_DATA_TOKEN).")
        preparar(token, args.partidos)
