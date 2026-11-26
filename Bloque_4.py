"""Bloque 4 · Mundial 2026. Ejecutar desde la carpeta de este archivo.

Usa «python Bloque_4.py --help» para consultar los comandos disponibles.
Las respuestas válidas se guardan en SQLite para poder continuar otro día.
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
from pathlib import Path

import pandas as pd
import requests


DATOS = Path(__file__).resolve().parent
SALIDA = Path("resultados")
FICHAS = SALIDA / "jugadores_enriquecidos.xlsx"
FUTBOL = "https://v3.football.api-sports.io/"
AGENTE = "Proyecto-ICAI-WC26-Bloque4/1.0 (analisis de estadios del Mundial)"
CAMPOS = ["fecha_nacimiento", "altura_jugador", "peso_jugador"]


def clave(valor):
    """Iguala acentos, mayúsculas, signos y espacios sin modificar el Excel."""
    if pd.isna(valor):
        return ""
    texto = str(valor).casefold().translate(str.maketrans({"ø": "o", "ł": "l", "œ": "oe"}))
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(letra for letra in texto if not unicodedata.combining(letra))
    return " ".join(re.findall(r"[^\W_]+", texto, flags=re.UNICODE))


def leer_excel(ruta, columnas):
    if not ruta.is_file():
        raise ValueError(f"Falta {ruta}. Comprueba su ruta o usa --archivo.")
    tabla = pd.read_excel(ruta)
    faltan = set(columnas) - set(tabla)
    if faltan:
        raise ValueError(f"Faltan columnas en {ruta.name}: {', '.join(sorted(faltan))}")
    if tabla.empty:
        raise ValueError(f"{ruta.name} está vacío.")
    return tabla


def guardar_excel(tabla, ruta):
    # Solo reemplazamos la salida cuando se ha escrito el libro completo.
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp.xlsx")
    tabla.to_excel(temporal, index=False)
    temporal.replace(ruta)


class Pausa(Exception):
    """La consulta es reanudable por cuota, red o credenciales."""


class Plan(Exception):
    """Esta temporada o página no está incluida en el plan."""


class Consultas:
    """Una conexión local y solicitudes en serie. La clave nunca entra en la caché."""

    def __init__(self, limite=95):
        SALIDA.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(SALIDA / "consultas.sqlite")
        self.db.execute("CREATE TABLE IF NOT EXISTS cache (url TEXT PRIMARY KEY, datos TEXT)")
        self.sesion = requests.Session()
        self.sesion.headers.update({"User-Agent": AGENTE})
        self.restantes = limite
        self.ultima = {}
        self.paradas = {}
        self.nuevas = 0
        self.restricciones = {}

    def cerrar(self):
        self.db.close()
        self.sesion.close()

    def get(self, url, parametros=None):
        futbol = url.startswith(FUTBOL)
        servicio = "futbol" if futbol else "osm"
        consulta = requests.Request("GET", url, params=sorted((parametros or {}).items())).prepare().url
        fila = self.db.execute("SELECT datos FROM cache WHERE url=?", (consulta,)).fetchone()
        if fila:
            return json.loads(fila[0])
        if servicio in self.paradas:
            raise Pausa(self.paradas[servicio])
        cabeceras = {}
        try:
            if futbol:
                if self.restantes <= 0:
                    raise Pausa("Límite de consultas alcanzado. Repite el comando al renovar la cuota.")
                token = os.getenv("API_FOOTBALL_KEY")
                if not token:
                    raise Pausa("Define API_FOOTBALL_KEY para descargar las fichas pendientes.")
                cabeceras["x-apisports-key"] = token
                self.restantes -= 1
            # El mapa se genera con datos locales. Las consultas se limitan a la extracción.
            intervalo = 6.2 if futbol else 1.1
            espera = self.ultima.get(servicio, 0) + intervalo - time.monotonic()
            if espera > 0:
                time.sleep(espera)
            self.ultima[servicio] = time.monotonic()
            self.nuevas += 1
            if futbol and self.nuevas % 10 == 0:
                print(f"API-Football: {self.nuevas} consultas nuevas…", flush=True)
            r = self.sesion.get(consulta, headers=cabeceras, timeout=30)
            if r.status_code in (401, 403, 429):
                raise Pausa(f"{servicio}: HTTP {r.status_code}. Revisa acceso, cuota o ritmo de consultas.")
            r.raise_for_status()
            datos = r.json()
            if futbol:
                saldo = r.headers.get("x-ratelimit-requests-remaining", "")
                if saldo.isdigit():
                    self.restantes = min(self.restantes, int(saldo))
                errores = datos.get("errors")
                if errores:
                    mensaje = str(errores)
                    if any(t in mensaje.lower() for t in ("free plan", "free plans", "subscription", "access to this season")):
                        raise Plan(mensaje)
                    raise Pausa(f"API-Football: {mensaje}")
                if not isinstance(datos.get("response"), list):
                    raise Pausa("API-Football devolvió una respuesta inesperada.")
        except (requests.RequestException, ValueError, Pausa) as exc:
            self.paradas[servicio] = str(exc)
            raise Pausa(str(exc)) from exc
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO cache VALUES (?, ?)", (consulta, json.dumps(datos)))
        return datos


# Nombres del Excel que pueden aparecer de otra forma en API-Football.
EQUIVALENCIAS = {
    "ir iran": "Iran", "turkiye": "Turkey", "czechia": "Czech Republic",
    "cote d ivoire": "Ivory Coast", "cabo verde": "Cape Verde Islands",
    "cape verde": "Cape Verde Islands", "congo dr": "Congo DR",
    "dr congo": "Congo DR", "united states": "USA", "korea republic": "South Korea",
    "bosnia herzegovina": "Bosnia and Herzegovina", "curacao": "Curacao",
}


def pais(nombre):
    limpio = clave(nombre)
    return clave(EQUIVALENCIAS.get(limpio, limpio))


def paginas(api, recurso, **filtros):
    """Cada página de /players contiene las fichas de varios futbolistas."""
    pagina = 1
    while True:
        llave = (recurso, filtros.get("season"))
        if pagina >= api.restricciones.get(llave, float("inf")):
            raise Plan("La cuenta ya ha indicado el límite para esta temporada o página.")
        try:
            datos = api.get(FUTBOL + recurso, dict(filtros, page=pagina))
        except Plan as exc:
            # El acceso a una temporada o al nº de página es común a estos lotes.
            aviso = str(exc).lower()
            if recurso == "players" and ("page" in aviso or "season" in aviso):
                api.restricciones[llave] = pagina
            raise
        yield from datos["response"]
        if pagina >= int(datos["paging"]["total"]):
            break
        pagina += 1


def nombres_ficha(ficha):
    primero = clave(ficha.get("firstname")).split()
    ultimo = clave(ficha.get("lastname")).split()
    nombres = {clave(ficha.get("name")), " ".join(primero + ultimo)}
    if primero and ultimo:
        # El Excel suele usar todos los nombres y solo el primer apellido.
        nombres.update({" ".join(primero + ultimo[:1]), primero[0] + " " + ultimo[0],
                        " ".join(primero[:1] + ultimo)})
    corto = clave(ficha.get("name")).split()
    if primero and len(corto) == 1:
        # En el Excel español aparecen formas como «Pedro Pedri».
        nombres.update({" ".join(primero + corto), primero[0] + " " + corto[0]})
    return nombres - {""}


def indices_lote(registros, indice, seleccion=None):
    for registro in registros:
        ficha = registro["player"]
        equipos = [seleccion] if seleccion else [
            e["team"]["name"] for e in registro.get("statistics", []) if e.get("team", {}).get("name")
        ]
        for equipo in equipos:
            for nombre in nombres_ficha(ficha):
                indice.setdefault((pais(equipo), nombre), {}).setdefault(ficha["id"], ficha)


def equipo_id(api, seleccion):
    buscado = EQUIVALENCIAS.get(clave(seleccion), seleccion)
    respuesta = api.get(FUTBOL + "teams", {"search": buscado})
    ids = {r["team"]["id"] for r in respuesta["response"]
           if r["team"].get("national") and pais(r["team"]["name"]) == pais(seleccion)}
    return ids.pop() if len(ids) == 1 else None


def perfil_individual(api, nombre, seleccion):
    """Busca por apellido y verifica el nombre y la selección antes de asignar."""
    palabras = nombre.split()
    if not palabras or len(palabras[-1]) < 4:
        return None, "Revisar nombre corto o aportar ID"
    opciones = {}
    for registro in paginas(api, "players/profiles", search=palabras[-1]):
        ficha = registro["player"]
        if nombre in nombres_ficha(ficha) and pais(ficha.get("nationality")) == pais(seleccion):
            opciones[ficha["id"]] = ficha
    if len(opciones) == 1:
        return next(iter(opciones.values())), "Perfil por apellido y selección"
    return None, "Coincidencia ambigua" if opciones else "Sin coincidencia segura"


def medida(valor, unidad):
    patron = rf"(\d+(?:[.,]\d+)?)\s*(?:{unidad})?"
    coincidencia = re.fullmatch(patron, str(valor or "").strip(), flags=re.I)
    if coincidencia:
        numero = float(coincidencia[1].replace(",", "."))
        if numero > 0:
            return numero
    return None


# Los siete «Mc» se distinguen por selección y club de inscripción.
# Contraste: FIFA, Squad Lists 2026 (Escocia, EE. UU. y Nueva Zelanda).
NOMBRES_MC = {
    ("scotland", "ssc napoli"): "Scott McTominay",
    ("scotland", "aston villa fc"): "John McGinn",
    ("scotland", "norwich city fc"): "Kenny McLean",
    ("scotland", "gnk dinamo zagreb"): "Scott McKenna",
    ("usa", "juventus fc"): "Weston McKennie",
    ("usa", "toulouse fc"): "Mark McKenzie",
    ("new zealand", "silkeborg if"): "Callum McCowatt",
}


def nombre_consulta(fila):
    nombre = clave(fila.nombre_jugador)
    if nombre == "mc":
        llave = (pais(fila.seleccion_nacional), clave(getattr(fila, "club_jugador", "")))
        return clave(NOMBRES_MC.get(llave, nombre))
    palabras = nombre.split()
    if len(palabras) >= 3 and palabras[-1] == palabras[-2]:
        return " ".join(palabras[:-1])
    return nombre


def identificar(tabla, indice, api):
    resultados = []
    for fila in tabla.itertuples(index=False):
        nombre, seleccion = nombre_consulta(fila), fila.seleccion_nacional
        opciones = indice.get((pais(seleccion), nombre), {})
        ficha = None
        manual = getattr(fila, "id_api", None)
        try:
            if pd.notna(manual):
                if not re.fullmatch(r"[1-9]\d*(?:\.0)?", str(manual)):
                    estado = "ID manual inválido"
                else:
                    numero = int(float(manual))
                    registros = api.get(FUTBOL + "players/profiles", {"player": numero})["response"]
                    ficha = next((r["player"] for r in registros if r["player"]["id"] == numero), None)
                    estado = "ID revisado por el equipo" if ficha else "ID manual sin ficha"
            elif len(nombre) < 3:
                estado = "Revisar nombre corto o aportar ID"
            elif len(opciones) == 1:
                ficha = next(iter(opciones.values()))
                estado = "Ficha de la selección"
            elif opciones:
                estado = "Coincidencia ambigua"
            else:
                ficha, estado = perfil_individual(api, nombre, seleccion)
        except Pausa:
            estado = "Pendiente de consulta"
        except Plan:
            estado = "Búsqueda limitada por el plan"
        resultados.append((ficha, estado))
    # Un mismo ID no debe representar dos filas de la plantilla.
    ids = pd.Series([f["id"] if f else None for f, _ in resultados], dtype="Int64")
    repetidos = set(ids[ids.notna() & ids.duplicated(keep=False)].tolist())
    return [(None, "ID repetido entre filas: revisar") if f and f["id"] in repetidos else (f, e)
            for f, e in resultados]


def jugadores(archivo, limite, temporada):
    tabla = leer_excel(archivo, ["nombre_jugador", "seleccion_nacional"])
    if tabla["seleccion_nacional"].isna().any():
        raise ValueError("Completa la selección nacional de cada fila antes de consultar.")
    indice = {}
    api = Consultas(limite)
    try:
        # 1. Mundial completo por páginas. Una ficha ya incluye las tres variables.
        try:
            indices_lote(paginas(api, "players", league=1, season=2026), indice)
        except Plan:
            print("El plan limita el lote del Mundial. Se aprovecharán los lotes por selección.")
        except Pausa:
            pass
        # 2. Una temporada admitida permite recuperar muchas fichas en cada consulta.
        # El Excel de 2026 determina los convocados; la temporada auxiliar solo aporta perfiles.
        for seleccion, grupo in tabla.groupby("seleccion_nacional", sort=False):
            if all((pais(seleccion), nombre_consulta(f)) in indice for f in grupo.itertuples()):
                continue
            try:
                equipo = equipo_id(api, seleccion)
                if equipo:
                    lote = paginas(api, "players", team=equipo, season=temporada)
                    indices_lote(lote, indice, seleccion)
            except Plan:
                continue
            except Pausa:
                continue
        # 3. Solo los pendientes requieren búsquedas específicas; el apellido se reutiliza.
        resultados = identificar(tabla, indice, api)
        if api.paradas:
            print(*api.paradas.values(), sep="\n")
        print(f"Consultas nuevas: {api.nuevas}")
    finally:
        api.cerrar()

    fichas = [f or {} for f, _ in resultados]
    tabla["nombre_consulta"] = [nombre_consulta(f) for f in tabla.itertuples()]
    tabla["id_api_resuelto"] = pd.array([f.get("id") for f in fichas], dtype="Int64")
    tabla["fecha_nacimiento"] = pd.to_datetime(
        [(f.get("birth") or {}).get("date") for f in fichas], format="%Y-%m-%d", errors="coerce"
    )
    tabla["altura_jugador"] = [medida(f.get("height"), "cm") for f in fichas]
    tabla["peso_jugador"] = [medida(f.get("weight"), "kg") for f in fichas]
    tabla["estado_ficha"] = [estado for _, estado in resultados]
    tabla["datos_ausentes"] = tabla[CAMPOS].isna().apply(
        lambda fila: ", ".join(fila.index[fila]), axis=1
    )
    guardar_excel(tabla, FICHAS)
    print(f"{FICHAS} · {len(tabla)} filas · {tabla.fecha_nacimiento.notna().sum()} fechas disponibles")
    print(tabla.estado_ficha.value_counts().to_string())


def excel_jugadores():
    corto = DATOS / "jugadoresWC26.xlsx"
    largo = DATOS / "jugadoresWC2026.xlsx"
    return largo if largo.exists() and not corto.exists() else corto


MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


def distribucion(jugadores_df):
    fechas = pd.to_datetime(jugadores_df["fecha_nacimiento"], errors="coerce")
    recuento = fechas.dt.month.value_counts().reindex(range(1, 13), fill_value=0)
    conocidos, total = int(recuento.sum()), len(fechas)
    resumen = pd.DataFrame({"mes": MESES, "jugadores": recuento.to_numpy()})
    resumen["porcentaje"] = 100 * resumen.jugadores / conocidos if conocidos else 0.0
    if not conocidos:
        return resumen, f"Hay 0 fechas válidas en {total} filas. Aún no se pueden comparar los meses."
    t1 = int(recuento.iloc[:3].sum())
    t4 = int(recuento.iloc[9:].sum())
    comparacion = "más que" if t1 > t4 else "menos que" if t1 < t4 else "igual que"
    lideres = ", ".join(resumen.loc[resumen.jugadores.eq(recuento.max()), "mes"])
    texto = (
        f"Hay fecha para {conocidos} de {total} jugadores ({100*conocidos/total:.1f} %). "
        f"De ellos, {t1} nacieron de enero a marzo ({100*t1/conocidos:.1f} %), "
        f"{comparacion} de octubre a diciembre ({t4}, {100*t4/conocidos:.1f} %). "
        f"Máximo mensual: {lideres} ({int(recuento.max())}). "
        "La distribución describe a los convocados con fecha conocida. Para atribuir una ventaja "
        "deportiva al mes de nacimiento harían falta una población de comparación y una medida de éxito."
    )
    return resumen, texto


def grafico_meses(resumen):
    import plotly.express as px

    figura = px.bar(resumen, x="mes", y="jugadores", text="jugadores",
                    hover_data={"porcentaje": ":.1f"}, category_orders={"mes": MESES},
                    labels={"mes": "Mes de nacimiento", "jugadores": "Jugadores",
                            "porcentaje": "% de fechas conocidas"},
                    title="¿En qué meses nacieron los convocados del Mundial?",
                    color_discrete_sequence=["#12676b"], template="plotly_white")
    figura.update_traces(textposition="outside", cliponaxis=False)
    figura.update_yaxes(rangemode="tozero")
    return figura


def nacimientos(archivo):
    tabla = leer_excel(archivo, ["fecha_nacimiento"])
    resumen, lectura = distribucion(tabla)
    SALIDA.mkdir(parents=True, exist_ok=True)
    grafico_meses(resumen).write_html(SALIDA / "nacimientos.html", include_plotlyjs=True)
    (SALIDA / "conclusion_nacimientos.txt").write_text(lectura + "\n", encoding="utf-8")
    print(lectura)
    print(f"Gráfico: {SALIDA / 'nacimientos.html'}")


SEDES = SALIDA / "estadios.xlsx"
PARTIDOS = DATOS / "partidosWC26.xlsx"
PAISES_SEDE = {"mex": "mx", "mx": "mx", "mexico": "mx", "can": "ca", "ca": "ca",
               "canada": "ca", "usa": "us", "us": "us", "united states": "us",
               "united states of america": "us", "estados unidos": "us"}
ALIAS_SEDE = {
    "estadio azteca": ["Estadio Banorte", "Estadio Azteca"],
    "estadio akron": ["Estadio Akron", "Estadio Omnilife"],
    "arrowhead stadium": ["Arrowhead Stadium", "GEHA Field at Arrowhead Stadium"],
    "estadio bbva": ["Estadio BBVA", "Estadio BBVA Bancomer"],
    "nrg stadium": ["NRG Stadium", "Reliant Stadium"],
    "bc place": ["BC Place", "BC Place Stadium"],
}


def buscar_sede(api, rotulo, ciudad, codigo):
    # En el Excel figura, por ejemplo, «Toronto Stadium (BMO Field)».
    parentesis = re.search(r"\(([^()]+)\)\s*$", rotulo)
    local = parentesis[1].strip() if parentesis else rotulo
    nombres = list(dict.fromkeys([local, *ALIAS_SEDE.get(clave(local), []),
                                 rotulo.split("(")[0].strip()]))
    esperados = {clave(n) for n in nombres}
    base = os.getenv("NOMINATIM_URL", "https://nominatim.openstreetmap.org").rstrip("/")
    for nombre in nombres:
        consultas = [f"{nombre}, {ciudad}", nombre] if ciudad else [nombre]
        for consulta in consultas:
            datos = api.get(base + "/search", {
                "q": consulta, "format": "jsonv2", "addressdetails": 1, "namedetails": 1,
                "countrycodes": codigo, "limit": 6,
            })
            candidatos = {}
            for lugar in datos:
                if lugar.get("type") != "stadium":
                    continue
                if lugar.get("address", {}).get("country_code", "") not in codigo.split(","):
                    continue
                etiquetas = [lugar.get("name", ""), *(lugar.get("namedetails") or {}).values()]
                variantes = {clave(n) for etiqueta in etiquetas for n in str(etiqueta).split(";")}
                if not esperados.intersection(variantes):
                    continue
                tipo, oid = lugar.get("osm_type"), lugar.get("osm_id")
                if tipo not in ("node", "way", "relation") or not oid:
                    continue
                lat, lon = float(lugar["lat"]), float(lugar["lon"])
                if not (14 <= lat <= 74 and -170 <= lon <= -50):
                    continue
                candidatos[(tipo, oid)] = (lat, lon, f"https://www.openstreetmap.org/{tipo}/{oid}")
            if len(candidatos) == 1:
                return (*next(iter(candidatos.values())), "Localizado")
            if len(candidatos) > 1:
                return None, None, None, "Varios recintos posibles"
    return None, None, None, "Sin coincidencia de estadio"


def nombres_osm(api, enlaces):
    """La API OSM v0.6 lee varios objetos de un mismo tipo en una petición."""
    nombres = {}
    for tipo in ("node", "way", "relation"):
        prefijo = f"https://www.openstreetmap.org/{tipo}/"
        ids = [enlace.split("/")[-1] for enlace in enlaces if enlace and enlace.startswith(prefijo)]
        if not ids:
            continue
        plural = tipo + "s"
        datos = api.get(f"https://api.openstreetmap.org/api/0.6/{plural}.json", {plural: ",".join(ids)})
        for objeto in datos.get("elements", []):
            nombres[prefijo + str(objeto["id"])] = objeto.get("tags", {}).get("name")
    return nombres


def estadios(archivo):
    datos = leer_excel(archivo, ["estadio"])
    # Se consulta cada sede una vez, aunque haya acogido varios partidos.
    for campo in ("ciudad_partido", "pais_partido"):
        if campo not in datos:
            datos[campo] = ""
    sedes = datos[["estadio", "ciudad_partido", "pais_partido"]].fillna("").copy()
    for campo in sedes:
        sedes[campo] = sedes[campo].astype(str).str.strip()
    sedes["pais_partido"] = sedes.pais_partido.str.upper()
    sedes = sedes.drop_duplicates().reset_index(drop=True)
    if sedes.estadio.eq("").any() or sedes.estadio.duplicated().any():
        raise ValueError("Revisa los estadios vacíos o asociados a dos ciudades o países.")
    registros = []
    api = Consultas()
    try:
        for fila in sedes.itertuples(index=False):
            codigo = PAISES_SEDE.get(clave(fila.pais_partido), "us,ca,mx" if not fila.pais_partido else "")
            try:
                if codigo:
                    ubicacion = buscar_sede(api, fila.estadio, fila.ciudad_partido, codigo)
                else:
                    ubicacion = (None, None, None, "País sin identificar")
            except Pausa:
                ubicacion = (None, None, None, "Pendiente de consulta")
            registros.append(ubicacion)
            print(f"{fila.estadio}: {ubicacion[-1]}", flush=True)
        try:
            oficiales = nombres_osm(api, [registro[2] for registro in registros])
        except Pausa:
            oficiales = {}
        if api.paradas:
            print(*api.paradas.values(), sep="\n")
    finally:
        api.cerrar()
    sedes[["latitud", "longitud", "url_osm", "estado_sede"]] = pd.DataFrame(registros)
    sedes["nombre_osm"] = sedes.url_osm.map(oficiales)
    sedes["fuente"] = "© OpenStreetMap contributors · ODbL"
    guardar_excel(sedes, SEDES)
    print(f"{SEDES} · {sedes.latitud.notna().sum()} de {len(sedes)} sedes localizadas")

def principal():
    parser = argparse.ArgumentParser(description="Mundial 2026 · Bloque 4")
    comandos = parser.add_subparsers(dest="comando", required=True)
    fichas = comandos.add_parser("jugadores", help="Completar el Excel con API-Football")
    fichas.add_argument("--archivo", type=Path, default=excel_jugadores())
    fichas.add_argument("--limite", type=int, choices=range(101), metavar="0..100", default=95,
                        help="Máximo de peticiones nuevas en esta ejecución (por defecto 95)")
    fichas.add_argument("--temporada-apoyo", type=int, default=2024,
                        help="Temporada por selección disponible en tu plan (por defecto 2024)")

    meses = comandos.add_parser("nacimientos", help="Gráfico mensual y conclusión")
    meses.add_argument("--archivo", type=Path, default=FICHAS)

    sedes = comandos.add_parser("estadios", help="Localizar las sedes con OpenStreetMap")
    sedes.add_argument("--archivo", type=Path, default=PARTIDOS)

    args = parser.parse_args()
    if args.comando == "jugadores":
        jugadores(args.archivo, args.limite, args.temporada_apoyo)
    elif args.comando == "nacimientos":
        nacimientos(args.archivo)
    elif args.comando == "estadios":
        estadios(args.archivo)

if __name__ == "__main__":
    try:
        principal()
    except (ValueError, OSError, sqlite3.Error) as error:
        sys.exit(f"Error: {error}")
