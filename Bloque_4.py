"""Grupo 1. Bloque 4. Jugadores y estadios del Mundial 2026.

Todas las gráficas, incluido el mapa de estadios, se muestran en el panel de Streamlit.

Preparación de datos
    python Grupo1_Bloque4.py
Panel interactivo
    python -m streamlit run Grupo1_Bloque4.py
Extracción de coordenadas
    python Grupo1_Bloque4.py --solo-sedes --partidos sedes.xlsx

Dependencias: pandas, openpyxl, plotly>=5.24 y streamlit>=1.40.
El programa lee los Excel del bloque 1 y guarda los resultados en la carpeta resultados_b4.
Fuentes: https://docs.football-data.org/general/v4/ y https://wiki.openstreetmap.org/wiki/API_v0.6
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time
import unicodedata
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

TOKEN_FOOTBALL_DATA = "e2d4e05508e34805a279adaea080d2fc"
BASE = Path(__file__).resolve().parent
OUT = BASE / "resultados_b4"
API = "https://api.football-data.org/v4"
LIGAS = {"PL": "Premier League", "PD": "La Liga", "BL1": "Bundesliga",
         "SA": "Serie A", "FL1": "Ligue 1"}
OTRAS = "Otras ligas"
PENDIENTE = "Sin determinar"
GRANDES = list(LIGAS.values())
CATEGORIAS = GRANDES + [OTRAS, PENDIENTE]
JUGO = "Disputó el Mundial"
CERO = "Cero minutos"
SIN_DATO = "Participación sin confirmar"
ESTADOS = [JUGO, CERO, SIN_DATO]
MESES = "Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic".split()
CAMPOS_EXCEL = ["nombre_jugador", "seleccion_nacional", "club_jugador", "minutos_jugados"]


def descargar(url, token=None):
    """Cada respuesta se guarda en caché para poder usarla de nuevo con el mismo token."""
    carpeta = OUT / "cache"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / hashlib.sha256(((token or "") + "|" + url).encode()).hexdigest()
    if ruta.is_file():
        return json.loads(ruta.read_bytes())
    headers = {"User-Agent": "ICAI-Proyecto-Mundial-2026/1.0"}
    if token:
        headers["X-Auth-Token"] = token
        if "/matches" in url:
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
    datos = json.loads(contenido)
    temporal = ruta.with_suffix(f".{os.getpid()}.tmp")
    temporal.write_bytes(contenido)
    temporal.replace(ruta)
    return datos


def normalizar(valor):
    if pd.isna(valor):
        return ""
    letras = unicodedata.normalize("NFKD", str(valor).casefold())
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in letras if not unicodedata.combining(c))))


def clave_nombre(nombre):
    return " ".join(sorted(normalizar(nombre).split()))


PAISES = {
    "espana": "spain", "alemania": "germany", "inglaterra": "england", "francia": "france",
    "paises bajos": "netherlands", "belgica": "belgium", "suiza": "switzerland", "noruega": "norway",
    "suecia": "sweden", "escocia": "scotland", "croacia": "croatia", "chequia": "czechia",
    "republica checa": "czechia", "czech republic": "czechia", "turquia": "turkiye", "turkey": "turkiye",
    "bosnia y herzegovina": "bosnia and herzegovina", "corea del sur": "south korea",
    "korea republic": "south korea", "japon": "japan", "arabia saudi": "saudi arabia",
    "arabia saudita": "saudi arabia", "catar": "qatar", "ir iran": "iran", "irak": "iraq",
    "jordania": "jordan", "argelia": "algeria", "egipto": "egypt", "marruecos": "morocco",
    "sudafrica": "south africa", "tunez": "tunisia", "costa de marfil": "ivory coast",
    "cote d ivoire": "ivory coast", "cabo verde": "cape verde", "cape verde islands": "cape verde",
    "rd congo": "congo dr", "republica democratica del congo": "congo dr", "dr congo": "congo dr",
    "brasil": "brazil", "estados unidos": "usa", "united states": "usa",
    "united states of america": "usa", "nueva zelanda": "new zealand",
}


def pais(nombre):
    clave = normalizar(nombre)
    return PAISES.get(clave, clave)


def fecha_nacimiento(valor):
    fecha = pd.to_datetime(valor, format="%Y-%m-%d", errors="coerce")
    if pd.notna(fecha) and fecha < pd.Timestamp("2026-06-11"):
        return fecha.date().isoformat()
    return None


def leer_grupo(ruta):
    """La hoja Incidencias indica qué filas del Excel quedaron fuera del recuento y por qué."""
    tabla = pd.read_excel(ruta)
    faltan = set(CAMPOS_EXCEL).difference(tabla.columns)
    if faltan:
        raise ValueError("Columnas de jugadores ausentes: " + ", ".join(sorted(faltan)))
    originales = tabla[CAMPOS_EXCEL].copy()
    originales.index += 2
    tabla = originales.copy()
    for c in CAMPOS_EXCEL[:3]:
        tabla[c] = tabla[c].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    nombre = tabla.nombre_jugador.map(clave_nombre)
    seleccion = tabla.seleccion_nacional.map(clave_nombre)
    vacias = nombre.eq("") | seleccion.eq("")
    motivos = pd.Series("", index=tabla.index, dtype="string")
    motivos.loc[vacias] = "Excluida: falta nombre o selección identificable"
    conservar = []
    for _, grupo in tabla.loc[~vacias].groupby([nombre, seleccion], sort=False):
        if len(grupo) > 1:
            datos = grupo[["club_jugador", "minutos_jugados"]].copy()
            datos["club_jugador"] = datos.club_jugador.str.casefold()
            if len(datos.drop_duplicates()) > 1:
                motivos.loc[grupo.index] = "Excluida: nombre y selección repetidos con club o minutos distintos"
                continue
            motivos.loc[grupo.index[1:]] = f"Copia omitida: se conserva la fila {grupo.index[0]}"
        conservar.append(grupo.index[0])
    incidencias = originales.loc[motivos.ne("")].copy()
    incidencias.insert(0, "fila_excel", incidencias.index)
    incidencias["motivo"] = motivos.loc[incidencias.index]
    return tabla.loc[sorted(conservar)].reset_index(drop=True), incidencias


def consultar(codigo, recurso, temporada, token, cobertura):
    ruta = f"/competitions/{codigo}/{recurso}"
    if temporada is not None:
        ruta += f"?season={temporada}"
    fila = {"competicion": codigo, "recurso": recurso, "temporada": temporada,
            "http": None, "otra_edicion": False}
    try:
        datos = descargar(API + ruta, token)
        recibida = (datos.get("season") or {}).get("startDate")
        if recibida and temporada is not None and str(recibida)[:4] != str(temporada):
            fila["otra_edicion"] = True
            raise ValueError("La temporada recibida difiere de la solicitada.")
        items = datos[recurso]
        if not isinstance(items, list):
            raise ValueError("Respuesta sin lista de " + recurso)
        fila["estado"] = "OK" if items else "Respuesta vacía"
    except (OSError, ValueError, KeyError) as error:
        items = []
        fila.update(http=getattr(error, "code", None), estado=str(error))
    fila["registros"] = len(items)
    if recurso == "teams":
        fila["equipos_con_plantilla"] = sum(bool(t.get("squad")) for t in items)
        fila["fichas_con_id"] = sum(bool(p.get("id")) for t in items for p in (t.get("squad") or []))
    else:
        terminados = [p for p in items if p.get("status") == "FINISHED"]
        fila["finalizados"] = len(terminados)
        fila["con_ambos_onces"] = sum(all(len((p.get(lado) or {}).get("lineup") or []) == 11
                                           for lado in ("homeTeam", "awayTeam")) for p in terminados)
        fila["con_lista_de_cambios"] = sum(isinstance(p.get("substitutions"), list) for p in terminados)
    cobertura.append(fila)
    return items


def apariciones(partidos):
    for p in partidos:
        if p.get("status") != "FINISHED":
            continue
        fecha = p.get("utcDate") or ""
        for lado in ("homeTeam", "awayTeam"):
            equipo = p.get(lado) or {}
            for persona in equipo.get("lineup") or []:
                if persona.get("id") and equipo.get("name"):
                    yield persona["id"], persona.get("name"), equipo["name"], fecha
        for cambio in p.get("substitutions") or []:
            equipo = cambio.get("team") or {}
            for campo in ("playerIn", "playerOut"):
                persona = cambio.get(campo) or {}
                if persona.get("id") and equipo.get("name"):
                    yield persona["id"], persona.get("name"), equipo["name"], fecha


def identificar(grupo, nombres, selecciones):
    representadas = set(selecciones.values())
    propuestas = []
    for fila in grupo.itertuples():
        seleccion = pais(fila.seleccion_nacional)
        candidatos = nombres.get(clave_nombre(fila.nombre_jugador), set())
        if seleccion in representadas:
            propios = {i for i in candidatos if selecciones.get(i) == seleccion}
            candidatos = propios or candidatos.difference(selecciones)
        propuestas.append(next(iter(candidatos)) if len(candidatos) == 1 else None)
    # La IA ayudó a resolver los casos en que dos filas del Excel coinciden con la misma ficha.
    # Si ambas apuntan al mismo jugador, el cruce queda pendiente.
    frecuencias = Counter(propuestas)
    return [i if frecuencias[i] == 1 else None for i in propuestas]


def completar_fichas(token, pendientes, nombres, fechas, cobertura):
    """Las fichas individuales permiten completar los nombres y las fechas que faltan."""
    for pid in sorted(pendientes):
        fila = {"recurso": "persons", "id_jugador": pid, "registros": 0}
        cobertura.append(fila)
        try:
            ficha = descargar(API + f"/persons/{pid}", token)
            if not isinstance(ficha, dict) or ficha.get("id") != pid:
                fila["estado"] = "El identificador de la ficha difiere del solicitado"
                continue
            completo = " ".join(v for v in (ficha.get("firstName"), ficha.get("lastName")) if v)
            for nombre in (ficha.get("name"), completo):
                if nombre:
                    nombres[clave_nombre(nombre)].add(pid)
            if not fechas.get(pid):
                fechas[pid] = fecha_nacimiento(ficha.get("dateOfBirth"))
            fila.update(estado="OK", registros=1)
        except HTTPError as error:
            fila["estado"] = f"HTTP {error.code}"
            if error.code != 404:
                break
        except (OSError, ValueError) as error:
            fila["estado"] = str(error)
            break


def datos_jugadores(token, ruta_grupo, fichas=True):
    cobertura, avisos = [], []
    equipos_wc = consultar("WC", "teams", 2026, token, cobertura)
    partidos_wc = consultar("WC", "matches", 2026, token, cobertura)
    jugadores, fechas = {}, {}
    nombres, clubes = defaultdict(set), defaultdict(set)
    mundialistas, detalle = set(), set()
    for eq in equipos_wc:
        for p in eq.get("squad") or []:
            if p.get("id") and p.get("name"):
                jugadores[p["id"]] = (p["name"], eq["name"])
                fechas[p["id"]] = fecha_nacimiento(p.get("dateOfBirth"))
    for pid, nombre, seleccion, _ in apariciones(partidos_wc):
        jugadores.setdefault(pid, (nombre, seleccion))
        mundialistas.add(pid)
    inicio = min((p["utcDate"][:10] for p in partidos_wc if p.get("utcDate")), default="2026-06-11")
    ultimos = {}
    for codigo in [*LIGAS, "DED", "PPL", "ELC"]:
        liga = LIGAS.get(codigo, OTRAS)
        equipos = consultar(codigo, "teams", 2025, token, cobertura)
        for eq in equipos:
            for campo in ("name", "shortName"):
                if eq.get(campo):
                    clubes[normalizar(eq[campo])].add(liga)
        fila = cobertura[-1]
        perfiles = equipos
        if (fila["http"] in (403, 404) or fila["otra_edicion"]
                or (equipos and fila["equipos_con_plantilla"] < len(equipos))):
            # Una plantilla actual sirve para identificar al jugador. Su club pudo cambiar después del Mundial.
            perfiles = equipos + consultar(codigo, "teams", None, token, cobertura)
        for eq in perfiles:
            for p in eq.get("squad") or []:
                if p.get("id") and p.get("name"):
                    nombres[clave_nombre(p["name"])].add(p["id"])
                    if not fechas.get(p["id"]):
                        fechas[p["id"]] = fecha_nacimiento(p.get("dateOfBirth"))
        partidos = consultar(codigo, "matches", 2025, token, cobertura)
        for pid, nombre, club, fecha in apariciones(partidos):
            dia = fecha[:10]
            if not dia or dia >= inicio:
                continue
            detalle.add((codigo, liga, pid, nombre or "", club))
            clubes[normalizar(club)].add(liga)
            if nombre:
                nombres[clave_nombre(nombre)].add(pid)
            if pid not in ultimos or dia > ultimos[pid][0]:
                ultimos[pid] = (dia, {liga})
            elif dia == ultimos[pid][0]:
                ultimos[pid][1].add(liga)
    for pid, (nombre, _) in jugadores.items():
        if nombre:
            nombres[clave_nombre(nombre)].add(pid)
    selecciones = {i: pais(v[1]) for i, v in jugadores.items()}
    grupo = pd.DataFrame()
    incidencias = pd.DataFrame(columns=["fila_excel", *CAMPOS_EXCEL, "motivo"])
    if ruta_grupo:
        grupo, incidencias = leer_grupo(ruta_grupo)
        if len(incidencias):
            avisos.append(f"{len(incidencias)} filas excluidas. El detalle figura en la hoja Incidencias.")
    ids = identificar(grupo, nombres, selecciones) if not grupo.empty else []
    if fichas:
        vinculados = set(ids) - {None} if not grupo.empty else set(jugadores)
        pendientes = {i for i in vinculados if not fechas.get(i)}
        sin_id = {pais(r.seleccion_nacional) for r, i in zip(grupo.itertuples(), ids) if i is None}
        pendientes.update(i for i, s in selecciones.items() if i not in vinculados and s in sin_id)
        completar_fichas(token, pendientes, nombres, fechas, cobertura)
        if pendientes and not grupo.empty:
            ids = identificar(grupo, nombres, selecciones)
    if grupo.empty:
        filas = [(i, n, s, None, None) for i, (n, s) in jugadores.items()]
        avisos.append("Población: plantillas y apariciones mundialistas observadas en la API.")
    else:
        filas = [(i, r.nombre_jugador, r.seleccion_nacional, r.club_jugador, r.minutos_jugados)
                 for r, i in zip(grupo.itertuples(), ids)]
        vinculados = set(ids) - {None}
        avisos.append(f"Población: {len(grupo)} filas del Excel, {len(vinculados)} vinculadas por ID. "
                      f"Participantes de la API sin enlace en el Excel: {len(mundialistas - vinculados)}.")
    salida = []
    conflictos = 0
    for pid, nombre, seleccion, club, minutos in filas:
        clave_club = normalizar(club)
        opciones = clubes.get(clave_club, set())
        liga, fuente = PENDIENTE, "Sin evidencia suficiente"
        if len(opciones) == 1:
            liga, fuente = next(iter(opciones)), "Club del Excel identificado en la temporada 2025/26"
        # Un club con nombre que no aparece en las ocho ligas cuenta en «Otras ligas».
        elif clave_club and not opciones:
            liga, fuente = OTRAS, "Club del Excel sin coincidencia en los catálogos consultados de las ocho ligas"
        elif not clave_club and pid in ultimos and len(ultimos[pid][1]) == 1:
            liga, fuente = next(iter(ultimos[pid][1])), "Última aparición observada antes del Mundial (" + ultimos[pid][0] + ")"
        minutos = pd.to_numeric(minutos, errors="coerce")
        if pid in mundialistas:
            estado, evidencia = JUGO, "Alineación o sustitución del Mundial"
            conflictos += int(pd.notna(minutos) and minutos == 0)
        elif pd.isna(minutos) or minutos < 0 or minutos == float("inf"):
            estado, evidencia = SIN_DATO, "Sin minutos ni aparición verificables"
        elif minutos > 0:
            estado, evidencia = JUGO, "Minutos positivos en el Excel"
        else:
            estado, evidencia = CERO, "Cero minutos en el Excel"
        salida.append((pid, nombre, seleccion, fechas.get(pid), club, liga, fuente, estado, evidencia))
    df = pd.DataFrame(salida, columns=["id", "jugador", "seleccion", "fecha", "club", "liga", "fuente_liga",
                                       "participacion", "fuente_participacion"])
    df["id"] = df.id.astype("Int64")
    df["fecha"] = pd.to_datetime(df.fecha, errors="coerce")
    avisos.append(f"Selecciones observadas: {df.seleccion.nunique()} de 48. La cobertura puede ser parcial.")
    if conflictos:
        avisos.append(f"{conflictos} apariciones en la API con cero minutos en el Excel.")
    partidos_liga = pd.DataFrame(sorted(detalle), columns=["competicion", "liga", "id", "jugador", "club"])
    estados = df.loc[df.id.notna()].set_index("id").participacion
    partidos_liga["participacion_mundial"] = partidos_liga.id.map(estados).astype("string").fillna(SIN_DATO)
    partidos_liga.loc[partidos_liga.id.isin(mundialistas), "participacion_mundial"] = JUGO
    return df, pd.DataFrame(cobertura), partidos_liga, avisos, incidencias


# Las coordenadas aproximadas sirven de referencia para ubicar cada estadio.
SEDES = {
    "Estadio Azteca": ("way/4758704", 19.303, -99.150, "Mexico City"),
    "Estadio Akron": ("way/133439454", 20.681, -103.463, "Guadalajara"),
    "BMO Field": ("way/663457707", 43.633, -79.419, "Toronto"),
    "SoFi Stadium": ("way/860635712", 33.953, -118.339, "Los Angeles"),
    "Gillette Stadium": ("relation/18511570", 42.091, -71.264, "Boston"),
    "MetLife Stadium": ("way/24221553", 40.814, -74.074, "New York New Jersey"),
    "Lincoln Financial Field": ("way/32891768", 39.901, -75.168, "Philadelphia"),
    "Lumen Field": ("relation/5838734", 47.595, -122.332, "Seattle"),
    "Mercedes-Benz Stadium": ("way/536744534", 33.755, -84.401, "Atlanta"),
    "Levi's Stadium": ("way/296503400", 37.403, -121.970, "San Francisco Bay Area"),
    "NRG Stadium": ("way/119422708", 29.685, -95.411, "Houston"),
    "Arrowhead Stadium": ("way/65960012", 39.049, -94.484, "Kansas City"),
    "Hard Rock Stadium": ("way/171419981", 25.958, -80.239, "Miami"),
    "AT&T Stadium": ("way/47086748", 32.748, -97.093, "Dallas"),
    "Estadio BBVA": ("way/346397099", 25.669, -100.244, "Monterrey"),
    "BC Place": ("way/24705904", 49.277, -123.112, "Vancouver"),
}
ALIAS = {"Estadio Banorte": "Estadio Azteca", "Estadio Ciudad de Mexico": "Estadio Azteca",
         "Estadio Guadalajara": "Estadio Akron", "Estadio Monterrey": "Estadio BBVA",
         "BC Place Vancouver": "BC Place", "GEHA Field at Arrowhead Stadium": "Arrowhead Stadium"}


def sede_canonica(nombre):
    claves = {normalizar(a): n for a, n in ALIAS.items()}
    for n, (_, _, _, ciudad) in SEDES.items():
        for alias in (n, ciudad, ciudad + " Stadium"):
            claves[normalizar(alias)] = n
    for parte in re.split(r"[()]", nombre):
        clave = normalizar(parte)
        if clave in claves:
            return claves[clave]
    return nombre


def coordenadas(nombre):
    if nombre not in SEDES:
        raise ValueError("Nombre sin equivalencia en el catálogo de estadios")
    objeto, lat_ref, lon_ref, _ = SEDES[nombre]
    datos = descargar(f"https://api.openstreetmap.org/api/0.6/{objeto}/full.json")["elements"]
    tipo, ident = objeto.split("/")
    principal = next(e for e in datos if e["type"] == tipo and e["id"] == int(ident))
    if tipo == "way":
        ids = set(principal["nodes"])
    else:
        exteriores = {m["ref"] for m in principal["members"] if m["type"] == "way" and m["role"] in ("outer", "")}
        ids = {i for e in datos if e["type"] == "way" and e["id"] in exteriores for i in e["nodes"]}
    nodos = [e for e in datos if e["type"] == "node" and e["id"] in ids]
    if not nodos:
        raise ValueError("Geometría vacía")
    lat, lon = [(min(n[k] for n in nodos) + max(n[k] for n in nodos)) / 2 for k in ("lat", "lon")]
    if abs(lat - lat_ref) > .15 or abs(lon - lon_ref) > .15:
        raise ValueError("Geometría fuera de la zona esperada")
    return lat, lon, "https://www.openstreetmap.org/" + objeto


def guardar_libro(nombre, hojas):
    OUT.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=OUT, suffix=".xlsx", delete=False) as f:
        temporal = Path(f.name)
    try:
        with pd.ExcelWriter(temporal, engine="openpyxl") as writer:
            for hoja, datos in hojas.items():
                datos.to_excel(writer, sheet_name=hoja, index=False)
        temporal.replace(OUT / nombre)
    finally:
        temporal.unlink(missing_ok=True)


def preparar_sedes(ruta):
    tabla = pd.read_excel(ruta)
    if "estadio" not in tabla or tabla.empty:
        raise ValueError("El archivo carece de una lista de estadios.")
    nombres = tabla.estadio.astype("string").str.strip()
    if nombres.fillna("").eq("").any():
        raise ValueError("Existen estadios sin nombre.")
    tabla["estadio"] = nombres.map({n: sede_canonica(n) for n in nombres.unique()})
    filas = []
    for nombre in tabla.estadio.unique():
        try:
            lat, lon, url = coordenadas(nombre)
            estado = "Localizado"
        except (OSError, ValueError, KeyError, StopIteration) as error:
            lat, lon, url, estado = None, None, None, str(error) or type(error).__name__
        filas.append((nombre, lat, lon, url, estado))
    hojas = {"Sedes": pd.DataFrame(filas, columns=["estadio", "latitud", "longitud", "url_osm", "estado"])}
    if {"ronda", "index_partido", "marcador_local", "marcador_visitante"} <= set(tabla.columns):
        tabla["ronda"] = tabla.ronda.astype("string").str.strip()
        if tabla.ronda.fillna("").eq("").any() or tabla.index_partido.isna().any() or tabla.index_partido.duplicated().any():
            raise ValueError("Hay rondas vacías o identificadores de partido vacíos o duplicados.")
        goles = tabla[["marcador_local", "marcador_visitante"]].apply(pd.to_numeric, errors="coerce")
        if goles.isna().any().any() or ((goles < 0) | (goles % 1 != 0)).any().any():
            raise ValueError("Marcadores incompletos o inválidos.")
        tabla["goles"] = goles.sum(axis=1).astype(int)
        hojas["Partidos"] = tabla[["index_partido", "estadio", "ronda", "goles"]]
    guardar_libro("estadios.xlsx", hojas)


def resumen_ligas(df):
    tabla = pd.crosstab(df.liga, df.participacion).reindex(index=CATEGORIAS, columns=ESTADOS, fill_value=0)
    tabla["Convocados observados"] = tabla.sum(axis=1)
    return tabla


def distribucion(df, participantes):
    vista = df[df.participacion.eq(JUGO)] if participantes else df
    return pd.crosstab(vista.seleccion, vista.liga).reindex(
        index=sorted(df.seleccion.unique()), columns=CATEGORIAS, fill_value=0)


def historico(df):
    filas = [("2018", 736, 385, 0), ("2022", 831, 417, 0),
             ("2026", len(df), int(df.liga.isin(GRANDES).sum()), int(df.liga.eq(PENDIENTE).sum()))]
    tabla = pd.DataFrame(filas, columns=["Mundial", "Convocados", "Cinco ligas", "Liga desconocida"])
    total = tabla.Convocados.where(tabla.Convocados > 0)
    tabla["Mínimo (%)"] = 100 * tabla["Cinco ligas"] / total
    tabla["Máximo (%)"] = 100 * (tabla["Cinco ligas"] + tabla["Liga desconocida"]) / total
    return tabla


def nacimientos(df):
    meses = df.fecha.dt.month.value_counts().reindex(range(1, 13), fill_value=0)
    meses.index = MESES
    n = int(meses.sum())
    if not n:
        return meses, f"Ninguno de los {len(df)} jugadores tiene fecha de nacimiento disponible."
    q1, q4 = int(meses.iloc[:3].sum()), int(meses.iloc[-3:].sum())
    return meses, (f"Fecha disponible para {n} de {len(df)} jugadores. Enero–marzo: {q1} ({q1/n:.1%}). "
                   f"Octubre–diciembre: {q4} ({q4/n:.1%}). Evaluar una ventaja deportiva requiere "
                   "datos de población y rendimiento.")


def conclusiones(df):
    jug = df[df.participacion.eq(JUGO)]
    grandes = jug[jug.liga.isin(GRANDES)].liga.value_counts()
    lider = "Ningún jugador con participación confirmada tiene identificada una de las cinco grandes ligas."
    if not grandes.empty:
        ligas = ", ".join(grandes.index[grandes.eq(grandes.max())])
        lider = f"Entre quienes disputaron el Mundial, el mayor recuento en las cinco ligas corresponde a {ligas} ({grandes.max()})."
    texto = [nacimientos(df)[1], lider,
             f"Disputaron el Mundial {len(jug)} jugadores observados. Entre ellos, {jug.liga.eq(PENDIENTE).sum()} "
             f"tienen liga sin determinar. Otros {df.participacion.eq(SIN_DATO).sum()} tienen participación sin confirmar."]
    h = historico(df)
    a, b = h.iloc[2][["Mínimo (%)", "Máximo (%)"]]
    if pd.notna(a):
        ref = h.iloc[1]["Mínimo (%)"]
        cambio = "por debajo de 2022" if b < ref else "por encima de 2022" if a > ref else "en un intervalo que incluye el valor de 2022"
        texto.append(f"Las cinco ligas reunían al {385/736:.2%} de los convocados en 2018 y al {417/831:.2%} en 2022. "
                     f"Entre los convocados observados de 2026 la cuota se sitúa entre {a:.2f}% y {b:.2f}%, {cambio}. "
                     "El intervalo recoge las ligas desconocidas de las filas disponibles. Tres ediciones no permiten "
                     "atribuir causalidad a la ampliación.")
    return texto


def graficos(df, participantes=True):
    import plotly.express as px

    meses, _ = nacimientos(df)
    nac = px.bar(x=meses.index, y=meses.values, labels={"x": "Mes", "y": "Jugadores"},
                 title="Mes de nacimiento de los convocados con fecha disponible")
    ranking = resumen_ligas(df).loc[GRANDES].reset_index().melt(
        id_vars="liga", value_vars=[JUGO, "Convocados observados"], var_name="Población", value_name="Jugadores")
    ligas = px.bar(ranking, x="liga", y="Jugadores", color="Población", barmode="group",
                   text_auto=True, title="Cinco grandes ligas · convocatoria y participación")
    paises = distribucion(df, participantes)
    porcentajes = 100 * paises.div(paises.sum(axis=1).replace(0, float("nan")), axis=0)
    etiqueta = "participación confirmada" if participantes else "convocados observados"
    paises_fig = px.bar(porcentajes, orientation="h", labels={"value": "Jugadores (%)", "variable": "Liga"},
                        height=max(420, len(paises)*22 + 150), title="Composición de cada selección · " + etiqueta)
    h = historico(df)
    h["Amplitud"] = h["Máximo (%)"] - h["Mínimo (%)"]
    h["Cero"] = 0
    historia = px.bar(h, x="Mundial", y="Mínimo (%)", error_y="Amplitud", error_y_minus="Cero", text_auto=".1f",
                      hover_data=["Convocados", "Cinco ligas", "Máximo (%)"], title="Cuota de las cinco ligas entre los convocados")
    historia.update_xaxes(type="category")
    historia.update_yaxes(range=[0, 105], title="Convocados de las cinco ligas (%)")
    return nac, ligas, paises_fig, historia


def preparar_jugadores(token, ruta_grupo, fichas):
    df, cobertura, detalle, avisos, incidencias = datos_jugadores(token, ruta_grupo, fichas)
    por_liga = detalle[detalle.liga.isin(GRANDES)].drop_duplicates(["liga", "id"])
    cruce = pd.crosstab(por_liga.liga, por_liga.participacion_mundial).reindex(
        index=GRANDES, columns=ESTADOS, fill_value=0)
    cruce["Jugadores distintos observados en la liga"] = cruce.sum(axis=1)
    guardar_libro("jugadores_b4.xlsx", {"Convocados": df, "Cobertura": cobertura, "Cruce ligas": cruce.reset_index(),
                                        "Incidencias": incidencias, "Fuentes": pd.DataFrame({"observacion": avisos})})
    df.to_csv(OUT / "convocados.csv", index=False)
    cobertura.to_csv(OUT / "cobertura_api.csv", index=False)
    detalle.to_csv(OUT / "apariciones_ligas_api.csv", index=False)
    cruce.to_csv(OUT / "cruce_api.csv")
    (OUT / "conclusiones.txt").write_text("\n\n".join(avisos + conclusiones(df)), encoding="utf-8")
    if df.empty:
        for i in range(1, 5):
            (OUT / f"grafico_{i}.html").unlink(missing_ok=True)
        return False
    for i, fig in enumerate(graficos(df), 1):
        fig.write_html(OUT / f"grafico_{i}.html")
    return True


def panel_sedes(st):
    import plotly.express as px

    ruta = OUT / "estadios.xlsx"
    if not ruta.is_file():
        return
    with pd.ExcelFile(ruta) as libro:
        sedes = pd.read_excel(libro, sheet_name="Sedes")
        if "Partidos" not in libro.sheet_names:
            st.dataframe(sedes, hide_index=True)
            return
        partidos = pd.read_excel(libro, sheet_name="Partidos")
    ronda = st.selectbox("Ronda", ["Todas", *partidos.ronda.unique()])
    vista = partidos if ronda == "Todas" else partidos[partidos.ronda.eq(ronda)]
    tabla = vista.groupby("estadio", as_index=False).agg(partidos=("index_partido", "size"), goles=("goles", "sum"))
    tabla = tabla.merge(sedes, on="estadio", how="left", validate="one_to_one")
    st.write(f"{tabla.partidos.sum()} partidos · {tabla.goles.sum()} goles, excluidas las tandas.")
    visibles = tabla.dropna(subset=["latitud", "longitud"])
    if not visibles.empty:
        # La IA ayudó a representar los partidos de cada sede con el tamaño de la burbuja y los goles con el color.
        st.plotly_chart(px.scatter_map(visibles, lat="latitud", lon="longitud", size="partidos", color="goles",
                        hover_name="estadio", hover_data=["partidos", "goles"], color_continuous_scale="Viridis",
                        size_max=34, center={"lat": 36, "lon": -100}, zoom=2.2, map_style="carto-positron", height=580))
    st.caption("Área: partidos. Color: goles. Coordenadas © OpenStreetMap contributors. Fondo © CARTO y OpenStreetMap.")
    st.dataframe(tabla, hide_index=True)


def panel():
    import streamlit as st

    st.set_page_config(page_title="Mundial 2026", layout="wide")
    st.title("Mundial 2026 · Jugadores, ligas y estadios")
    jug, lig, sed = st.tabs(["Nacimientos", "Cinco grandes ligas", "Estadios"])
    with sed:
        panel_sedes(st)
    ruta = OUT / "jugadores_b4.xlsx"
    if not ruta.is_file():
        return
    with pd.ExcelFile(ruta) as libro:
        df = pd.read_excel(libro, sheet_name="Convocados")
        cobertura = pd.read_excel(libro, sheet_name="Cobertura")
        cruce = pd.read_excel(libro, sheet_name="Cruce ligas")
    if df.empty:
        with lig:
            st.dataframe(cobertura, hide_index=True)
        return
    df["fecha"] = pd.to_datetime(df.fecha, errors="coerce")
    with lig:
        modo = st.radio("Distribución por selección", [JUGO, "Convocados observados"], horizontal=True)
    participantes = modo == JUGO
    nac, ligas, paises_fig, historia = graficos(df, participantes)
    texto = conclusiones(df)
    with jug:
        st.plotly_chart(nac)
        st.write(texto[0])
    with lig:
        st.plotly_chart(ligas)
        st.write(texto[1])
        st.write(texto[2])
        st.dataframe(resumen_ligas(df))
        with st.expander("Participación mundialista de los futbolistas observados en cada liga"):
            st.dataframe(cruce, hide_index=True)
            st.caption("Cada jugador cuenta una vez por liga en la que apareció. Con cobertura parcial las cifras son mínimos.")
        tabla = distribucion(df, participantes)
        seleccion = st.selectbox("Selección nacional", tabla.index)
        valores = tabla.loc[seleccion]
        st.dataframe(valores.to_frame("Jugadores"))
        if valores.sum():
            maximo = valores.max()
            st.write(f"{seleccion} · {modo}: {int(valores.sum())} jugadores. Categoría más numerosa: "
                     f"{', '.join(valores.index[valores.eq(maximo)])} ({maximo}).")
        st.plotly_chart(paises_fig)
        st.plotly_chart(historia)
        st.write(texto[3])
        with st.expander("Fuentes, criterios y cobertura"):
            st.write("La liga se identifica por el club del Excel en los torneos consultados de 2025/26. "
                     "Un club con nombre sin coincidencia en las ocho ligas cuenta en «Otras ligas». "
                     "Si falta el club se usa la última aparición de liga observada antes del Mundial. "
                     "Los traspasos pueden afectar a esta aproximación.")
            st.dataframe(cobertura, hide_index=True)
            st.dataframe(df[["jugador", "seleccion", "club", "liga", "fuente_liga", "participacion", "fuente_participacion"]], hide_index=True)


class Argumentos(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def main():
    parser = Argumentos(description="Bloque 4 · Jugadores y estadios del Mundial 2026")
    parser.add_argument("--token", help="Token de football-data.org.")
    parser.add_argument("--partidos", type=Path, help="Excel de sedes o partidos.")
    parser.add_argument("--jugadores", type=Path, help="Excel de jugadores.")
    parser.add_argument("--solo-sedes", action="store_true", help="Extracción de coordenadas.")
    parser.add_argument("--solo-plantillas", action="store_true", help="Análisis sin fichas individuales.")
    parser.add_argument("--refrescar", action="store_true", help="Actualización de la caché.")
    args = parser.parse_args()
    partidos = args.partidos or BASE / "partidosWC26.xlsx"
    grupo = args.jugadores or next((p for p in (BASE / "jugadoresWC2026.xlsx", BASE / "jugadoresWC26.xlsx") if p.is_file()), None)
    if (args.partidos or args.solo_sedes) and not partidos.is_file():
        raise FileNotFoundError(partidos)
    if not args.solo_sedes and grupo is not None and not grupo.is_file():
        raise FileNotFoundError(grupo)
    if args.refrescar:
        shutil.rmtree(OUT / "cache", ignore_errors=True)
    if partidos.is_file():
        preparar_sedes(partidos)
    if args.solo_sedes:
        return
    token = (args.token or os.getenv("FOOTBALL_DATA_TOKEN") or TOKEN_FOOTBALL_DATA).strip()
    if not token:
        raise ValueError("La consulta de jugadores requiere un token de football-data.org.")
    if not preparar_jugadores(token, grupo, not args.solo_plantillas):
        raise ValueError("Sin jugadores disponibles. El estado de las consultas figura en cobertura_api.csv.")


if __name__ == "__main__":
    runtime = sys.modules.get("streamlit.runtime.scriptrunner")
    en_panel = runtime is not None and runtime.get_script_run_ctx(suppress_warning=True) is not None
    try:
        import pandas as pd
        if en_panel:
            panel()
        else:
            main()
    except Exception as error:
        try:
            OUT.mkdir(parents=True, exist_ok=True)
            with (OUT / "incidencias_ejecucion.log").open("a", encoding="utf-8") as log:
                log.write(f"{datetime.now().astimezone().isoformat()} | {type(error).__name__} | {error}\n")
        except OSError:
            pass
        if not en_panel:
            sys.exit(1)
else:
    import pandas as pd

