
TOKEN_FOOTBALL_DATA = "e2d4e05508e34805a279adaea080d2fc"

import argparse
from getpass import getpass
import hashlib
import json
import os
import re
import time
import unicodedata
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

import pandas as pd
import plotly.express as px
import pymupdf

BASE = Path(__file__).resolve().parent
OUT = BASE / "resultados_b4"
FIFA = "https://fdp.fifa.org/assetspublic/ce281/pdf/SquadLists-English.pdf"
LIGAS = {"PL": ("Premier League", "en.1", 20), "PD": ("La Liga", "es.1", 20),
         "BL1": ("Bundesliga", "de.1", 18), "SA": ("Serie A", "it.1", 20),
         "FL1": ("Ligue 1", "fr.1", 18)}
MESES = "Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic".split()


def descargar(url, token=None):
    """Una caché por URL permite abrir el panel sin repetir las llamadas."""
    carpeta = OUT / "cache"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / hashlib.sha256(url.encode()).hexdigest()
    if ruta.exists():
        return ruta.read_bytes()
    headers = {"User-Agent": "ICAI-Proyecto-Mundial-2026/1.0"}
    if token:
        headers.update({"X-Auth-Token":token,"X-Unfold-Lineups":"true","X-Unfold-Subs":"true"})
        time.sleep(6.2)
    with urlopen(Request(url, headers=headers), timeout=35) as respuesta:
        contenido = respuesta.read()
    temporal = ruta.with_suffix(f".{os.getpid()}.tmp")
    temporal.write_bytes(contenido)
    temporal.replace(ruta)
    return contenido


def normalizar(texto):
    ascii_ = unicodedata.normalize("NFKD", str(texto).casefold())
    return " ".join(re.findall("[a-z0-9]+", "".join(c for c in ascii_ if not unicodedata.combining(c))))


def convocatoria():
    """El dorsal distingue incluso nombres duplicados dentro de una selección."""
    filas = []
    with pymupdf.open(stream=descargar(FIFA), filetype="pdf") as documento:
        for pagina in documento:
            lineas = pagina.get_text(sort=True).splitlines()
            pais = next(re.fullmatch(r"(.+?)\s+\(([A-Z]{3})\)", l.strip())
                        for l in lineas if re.fullmatch(r".+?\s+\([A-Z]{3}\)", l.strip()))
            for linea in lineas:
                inicio = re.match(r"\s*(\d+)\s+(GK|DF|MF|FW)\s+(.+)", linea)
                if not inicio:
                    continue
                nombre = re.split(r"\s{2,}", inicio[3].strip())[0]
                fecha = re.search(r"\d{2}/\d{2}/\d{4}", linea)
                club = re.search(r"(.+?)\s*\(([A-Z]{3})\)", linea[fecha.end():].strip()) if fecha else None
                filas.append((pais[1], int(inicio[1]), nombre, fecha[0] if fecha else None,
                              club[1].strip() if club else "", club[2] if club else ""))
    df = pd.DataFrame(filas, columns=["seleccion","dorsal","jugador","fecha","club","federacion"])
    if len(df) != 1248 or df.seleccion.nunique() != 48 or df.duplicated(["seleccion","dorsal"]).any():
        raise ValueError("La estructura de la lista FIFA ha cambiado. Revisa la extracción.")
    df["fecha"] = pd.to_datetime(df.fecha, format="%d/%m/%Y", errors="coerce")
    return df


def club_key(nombre):
    palabras = normalizar(nombre).split()
    return " ".join(w for w in palabras if w not in {"fc","cf","afc","ac","sc","ud","rc","us","sv","de","del"} and not w.isdigit())


# Grafías distintas en las convocatorias FIFA y en las listas de clubes.
ALIAS = {club_key(a): club_key(b) for a,b in [
    ("Atalanta Bergamo","Atalanta BC"),("Atlético De Madrid","Club Atlético de Madrid"),
    ("Cagliari","Cagliari Calcio"),("Parma","Parma Calcio 1913"),("RC Lens","Racing Club de Lens"),
    ("RC Strasbourg","RC Strasbourg Alsace"),("RCD Espanyol","RCD Espanyol de Barcelona"),
    ("Rayo Vallecano","Rayo Vallecano de Madrid"),("Real Betis","Real Betis Balompié"),
    ("Real Madrid C. F.","Real Madrid CF"),("Real Sociedad","Real Sociedad de Fútbol"),
    ("US Sassuolo","US Sassuolo Calcio"),("Udinese","Udinese Calcio")]}
# Clubes de las federaciones de las cinco ligas que no figuran en sus primeras
# divisiones 2025/26. Un club nuevo sin equivalencia queda pendiente de revisión.
OTROS = {club_key(c) for c in (
    "AS Nancy|AS Saint-Etienne|Barnsley|Birmingham City FC|Braintree Town FC|CD Castellón|"
    "Charlton Athletic FC|Coventry City FC|Cultural Leonesa|Derby County FC|FC Cosmos Koblenz|"
    "FC Schalke 04|FC Sochaux-Montbéliard|Fortuna Düsseldorf|Frosinone|Granada CF|Hannover 96|"
    "Holstein Kiel|Hull City FC|Ipswich Town FC|Karlsruher SC|Leicester City FC|Luton Town FC|"
    "Middlesbrough FC|Millwall FC|Montpellier HSC|Norwich City FC|Port Vale FC|Portsmouth FC|"
    "Racing Santander|Rotherham United FC|SC Bastia|She\xadeld United FC|Sheffield United FC|"
    "Southampton FC|Stade Reims|Stoke City FC|Swansea City AFC|UC Sampdoria|Venezia FC|"
    "Watford FC|Wrexham AFC").split("|")}


def ligas_y_plantillas(token):
    """2025/26 es la temporada europea inmediatamente anterior al Mundial."""
    clubes, plantillas, fuentes = {}, [], []
    for codigo,(liga, fichero, esperados) in LIGAS.items():
        url = f"https://api.football-data.org/v4/competitions/{codigo}/teams?season=2025"
        equipos = []
        aviso = "Falta FOOTBALL_DATA_TOKEN"
        if token:
            try:
                datos = json.loads(descargar(url, token))
                if str(datos["season"]["startDate"])[:4] != "2025":
                    raise ValueError("Temporada distinta de 2025/26")
                equipos = datos["teams"]
                aviso = "Consulta completada"
            except (URLError, ValueError, KeyError) as error:
                aviso = str(error)
        nombres = set()
        for equipo in equipos:
            for campo in ("name","shortName"):
                if equipo.get(campo):
                    nombres.add(equipo[campo])
            for persona in equipo.get("squad") or []:
                if persona.get("id") and persona.get("name"):
                    plantillas.append((liga,equipo["name"],persona["id"],persona["name"],persona.get("dateOfBirth")))
        # El calendario público permite auditar los clubes de la temporada incluso
        # si la cuenta carece de acceso al histórico o la API omite una plantilla.
        url_cal = f"https://raw.githubusercontent.com/openfootball/football.json/master/2025-26/{fichero}.json"
        partidos = json.loads(descargar(url_cal))["matches"]
        calendario = {m[k] for m in partidos for k in ("team1","team2")}
        if len(calendario) != esperados:
            raise ValueError(f"Calendario incompleto para {liga}")
        for nombre in nombres | calendario:
            clubes[club_key(nombre)] = liga
        fuentes.append((liga, len(equipos),sum(bool(e.get("squad")) for e in equipos),
                        len(calendario),aviso))
    df = pd.DataFrame(plantillas,columns=["liga","equipo_api","id_api","nombre_api","fecha_api"])
    return clubes, df.drop_duplicates(), pd.DataFrame(fuentes,columns=[
        "liga","equipos_API","plantillas_API","clubes_calendario","estado_API"])


def analizar(token):
    mundial = convocatoria()
    clubes, plantilla, fuentes = ligas_y_plantillas(token)
    def asignar(f):
        k = club_key(f.club)
        if not k:
            return "Sin determinar"
        conocida = clubes.get(k) or clubes.get(ALIAS.get(k))
        if conocida:
            return conocida
        if k in OTROS or f.federacion not in {"ESP","GER","ENG","FRA","ITA","WAL","MON"}:
            return "Otras ligas"
        return "Sin determinar"
    mundial["liga"] = [asignar(f) for f in mundial.itertuples()]
    # Cruce directo de los futbolistas de las plantillas API con la convocatoria.
    # Evita homónimos: misma fecha, liga y al menos dos palabras del nombre.
    indice = {}
    for fila in plantilla.itertuples():
        indice.setdefault((fila.fecha_api,fila.liga),[]).append(fila)
    ids = []
    for f in mundial.itertuples():
        opciones = indice.get((f.fecha.strftime("%Y-%m-%d"),f.liga),[]) if pd.notna(f.fecha) else []
        palabras = set(normalizar(f.jugador).split())
        candidatos = {p.id_api for p in opciones if len(palabras & set(normalizar(p.nombre_api).split())) >= 2}
        ids.append(next(iter(candidatos)) if len(candidatos)==1 else None)
    serie = pd.Series(ids,dtype="Int64")
    mundial["id_coincidente_api"] = serie.mask(serie.duplicated(keep=False))
    plantilla["coincide_convocado"] = plantilla.id_api.isin(mundial.id_coincidente_api.dropna())
    return mundial,plantilla,fuentes


def estadisticas(df):
    grandes = [info[0] for info in LIGAS.values()]
    clasificacion = df.liga.value_counts().reindex(grandes,fill_value=0).sort_values(ascending=False)
    total, cinco = len(df), int(clasificacion.sum())
    pendientes = int(df.liga.eq("Sin determinar").sum())
    por_pais = pd.crosstab(df.seleccion,df.liga).reindex(columns=grandes+["Otras ligas","Sin determinar"],fill_value=0)
    meses = df.fecha.dt.month.value_counts().reindex(range(1,13),fill_value=0)
    meses.index = MESES
    historia = pd.DataFrame({"Mundial":["2018","2022","2026"],"Convocados":[736,831,total],
                             "Cinco ligas":[385,417,cinco],"Pendientes":[0,0,pendientes]})
    historia["Mínimo (%)"] = 100*historia["Cinco ligas"]/historia.Convocados
    historia["Máximo (%)"] = 100*(historia["Cinco ligas"]+historia.Pendientes)/historia.Convocados
    lider = ", ".join(clasificacion.index[clasificacion.eq(clasificacion.max())])
    q1,q4 = int(meses.iloc[:3].sum()),int(meses.iloc[-3:].sum())
    inf,sup = historia.iloc[-1][["Mínimo (%)","Máximo (%)"]]
    prev = historia.iloc[1]["Mínimo (%)"]
    direccion = "menor" if sup < prev else "mayor" if inf > prev else "compatible con la de 2022"
    texto = [
        f"De {total} convocados, {int(meses.sum())} tienen fecha. Enero–marzo reúne {q1} y octubre–diciembre {q4}. "
        "Para medir una ventaja deportiva haría falta comparar con población de referencia y medir el rendimiento.",
        f"{lider} encabeza el recuento con {clasificacion.max()} convocados. Las cinco ligas suman {cinco}; "
        f"{pendientes} quedan sin clasificar. La convocatoria incluye a quienes viajaron sin jugar minutos.",
        f"La proporción pasó del {385/736:.2%} en 2018 al {prev:.2f}% en 2022. En 2026 queda entre "
        f"{inf:.2f}% y {sup:.2f}% según los casos pendientes: es {direccion} respecto a 2022. "
        "El cambio coincide con la ampliación del Mundial. Tres ediciones no permiten atribuirle un efecto causal."]
    return meses,clasificacion,por_pais,historia,texto


# Identificadores estables de los recintos localizados en OpenStreetMap.
# La posición se calcula desde la geometría devuelta por la API v0.6.
SEDES = dict(zip(
    ["Estadio Azteca","Estadio Akron","BMO Field","SoFi Stadium","Gillette Stadium",
     "MetLife Stadium","Lincoln Financial Field","Lumen Field","Mercedes-Benz Stadium",
     "Levi's Stadium","NRG Stadium","Arrowhead Stadium","Hard Rock Stadium","AT&T Stadium",
     "Estadio BBVA","BC Place"],
    ["way/4758704","way/133439454","way/663457707","way/860635712","relation/18511570",
     "way/24221553","way/32891768","relation/5838734","way/536744534","way/296503400",
     "way/119422708","way/65960012","way/171419981","way/47086748","way/346397099","way/24705904"]))
FIFA_SEDES = dict(zip(["Mexico City","Guadalajara","Toronto","Los Angeles","Boston","New York New Jersey",
                       "Philadelphia","Seattle","Atlanta","San Francisco Bay Area","Houston","Kansas City",
                       "Miami","Dallas","Monterrey","Vancouver"], SEDES))


def coordenadas(nombre):
    opciones = {normalizar(k):v for k,v in SEDES.items()}
    opciones.update({normalizar(k+" Stadium"):SEDES[v] for k,v in FIFA_SEDES.items()})
    claves = [normalizar(parte) for parte in re.split(r"[()]",nombre)]
    objeto = next((opciones[k] for k in claves if k in opciones),None)
    if not objeto:
        raise ValueError("Nombre de estadio sin equivalencia OSM")
    datos = json.loads(descargar(f"https://api.openstreetmap.org/api/0.6/{objeto}/full.json"))["elements"]
    tipo,ident = objeto.split("/")
    principal = next(e for e in datos if e["type"]==tipo and e["id"]==int(ident))
    if tipo=="way":
        ids = set(principal["nodes"])
    else:
        exteriores = {m["ref"] for m in principal["members"] if m["type"]=="way" and m["role"] in ("outer","")}
        ids = {i for e in datos if e["type"]=="way" and e["id"] in exteriores for i in e["nodes"]}
    nodos = [e for e in datos if e["type"]=="node" and e["id"] in ids]
    if not nodos:
        raise ValueError("Geometría vacía")
    def centro(campo):
        valores = [n[campo] for n in nodos]
        return (min(valores)+max(valores))/2
    return centro("lat"),centro("lon"),"https://www.openstreetmap.org/"+objeto


def extraer_sedes(partidos):
    filas = []
    for nombre in partidos.estadio.unique():
        try:
            lat,lon,url = coordenadas(nombre)
            estado = "Localizado"
        except (URLError,ValueError,KeyError,StopIteration) as exc:
            lat,lon,url,estado = None,None,None,str(exc)
        filas.append((nombre,lat,lon,url,estado))
    return pd.DataFrame(filas,columns=["estadio","latitud","longitud","url_osm","estado"])


def cargar_partidos(ruta):
    tabla = pd.read_excel(ruta)
    for c in ("estadio","ronda"):
        tabla[c] = tabla[c].astype("string").str.strip()
        if tabla[c].fillna("").eq("").any():
            raise ValueError(f"Faltan valores en {c}")
    if tabla.index_partido.isna().any() or tabla.index_partido.duplicated().any():
        raise ValueError("Revisa los identificadores de partido.")
    marcadores = tabla[["marcador_local","marcador_visitante"]].apply(pd.to_numeric)
    if marcadores.isna().any().any() or ((marcadores<0)|(marcadores%1!=0)).any().any():
        raise ValueError("Marcadores incompletos o inválidos")
    tabla["goles"] = marcadores.sum(axis=1).astype(int)
    return tabla


def resumen_sedes(tabla,sedes,ronda):
    vista = tabla if ronda=="Todas" else tabla[tabla.ronda.eq(ronda)]
    resumen = vista.groupby("estadio",as_index=False).agg(partidos=("index_partido","size"),goles=("goles","sum"))
    return resumen.merge(sedes,on="estadio",how="left",validate="one_to_one")


def graficos(df):
    meses,clasif,paises,historia,texto = estadisticas(df)
    ancho = paises.div(paises.sum(axis=1),axis=0)*100
    hist = px.bar(historia,x="Mundial",y="Mínimo (%)",text_auto=".1f",hover_data=["Convocados","Cinco ligas","Máximo (%)"],
                  title="Cuota de las cinco ligas entre los convocados")
    hist.update_xaxes(type="category")
    return [
        px.bar(x=meses.index,y=meses.values,labels={"x":"Mes de nacimiento","y":"Convocados"},title="Nacimientos por mes"),
        px.bar(x=clasif.index,y=clasif.values,text_auto=True,labels={"x":"Liga","y":"Convocados"},title="Representación de las cinco grandes ligas"),
        px.bar(ancho,orientation="h",labels={"value":"Convocados (%)","seleccion":"Selección","liga":"Liga"},
               height=1050,title="Composición de cada selección en la convocatoria"),hist],texto


def mapa(tabla):
    visibles = tabla.dropna(subset=["latitud","longitud"])
    return px.scatter_map(visibles,lat="latitud",lon="longitud",size="partidos",color="goles",
                          hover_name="estadio",hover_data=["partidos","goles"],size_max=34,
                          color_continuous_scale="Viridis",center={"lat":36,"lon":-100},zoom=2.2,
                          map_style="carto-positron",height=580,title="Estadios del Mundial 2026")


def minutos_grupo(df):
    """Cuenta las apariciones del Excel del curso según el club de inscripción."""
    ruta = next((BASE/n for n in ("jugadoresWC26.xlsx","jugadoresWC2026.xlsx") if (BASE/n).is_file()), None)
    if ruta is None:
        return None
    jugadores = pd.read_excel(ruta)
    clubes = df.groupby("club").liga.unique()
    mapa_clubes = {normalizar(c):ligas[0] for c,ligas in clubes.items() if c and len(ligas)==1}
    jugadores["liga"] = jugadores.club_jugador.map(lambda c:mapa_clubes.get(normalizar(c),"Sin determinar"))
    minutos = pd.to_numeric(jugadores.minutos_jugados,errors="coerce")
    jugadores["con_minutos"] = (minutos>0).astype("Int64").mask(minutos.isna())
    return jugadores


def apariciones(codigo,temporada,token):
    """Una consulta por competición. Solo cuentan titulares y cambios en partidos finalizados."""
    registros = set()
    completos = 0
    if not token:
        return registros,0,"Falta token"
    url = f"https://api.football-data.org/v4/competitions/{codigo}/matches?season={temporada}"
    try:
        partidos = json.loads(descargar(url,token))["matches"]
        for partido in partidos:
            if partido.get("status")!="FINISHED":
                continue
            for lado in ("homeTeam","awayTeam"):
                equipo = partido[lado]
                for persona in equipo.get("lineup") or []:
                    if persona.get("id"):
                        registros.add((persona["id"],persona["name"],equipo["name"]))
            for cambio in partido.get("substitutions") or []:
                for campo in ("playerIn","playerOut"):
                    p = cambio.get(campo) or {}
                    if p.get("id"):
                        registros.add((p["id"],p["name"],cambio["team"]["name"]))
            if all(len(partido[lado].get("lineup") or [])==11 for lado in ("homeTeam","awayTeam")):
                completos += 1
        return registros,completos,f"{len(partidos)} partidos devueltos"
    except (URLError,KeyError,ValueError) as exc:
        return registros,completos,str(exc)


def cruce_apariciones(token,plantillas):
    mundial,partidos,estado = apariciones("WC",2026,token)
    ids_wc = {p[0] for p in mundial}
    resumen = []
    detalle = []
    for codigo,(liga,_,_) in LIGAS.items():
        jugadores,cubiertos,info = apariciones(codigo,2025,token)
        listado = plantillas[plantillas.liga==liga]
        ids = {p[0] for p in jugadores} | set(listado.id_api)
        for pid,nombre,club in sorted(jugadores):
            detalle.append((liga,pid,nombre,club,pid in ids_wc))
        resumen.append((liga,len(ids),len(ids & ids_wc) if ids and ids_wc else None,cubiertos,partidos,info,estado))
    pd.DataFrame(detalle,columns=["liga","id","nombre","club","aparicion_mundial_confirmada"]).to_csv(
        OUT/"apariciones_ligas_api.csv",index=False)
    return pd.DataFrame(resumen,columns=["liga","jugadores_distintos_API","mundialistas_confirmados",
        "partidos_liga_con_ambos_onces","partidos_mundial_con_ambos_onces","consulta_liga","consulta_mundial"])


def preparar(token=None):
    OUT.mkdir(exist_ok=True)
    df,plantillas,fuentes = analizar(token)
    cruce_apariciones(token,plantillas).to_csv(OUT/"cruce_api.csv",index=False)
    grupo = minutos_grupo(df)
    if grupo is not None:
        grupo.to_csv(OUT/"jugadores_grupo.csv",index=False)
    df.to_csv(OUT/"convocados.csv",index=False)
    plantillas.to_csv(OUT/"plantillas_api.csv",index=False)
    fuentes.to_csv(OUT/"cobertura_api.csv",index=False)
    figuras,texto = graficos(df)
    for i,figura in enumerate(figuras,1):
        figura.write_html(OUT/f"grafico_{i}.html")
    (OUT/"conclusiones.txt").write_text("\n\n".join(texto), encoding="utf-8")
    print(*texto,sep="\n")
    print(fuentes.to_string(index=False))
    ruta = BASE/"partidosWC26.xlsx"
    if ruta.is_file():
        partidos = cargar_partidos(ruta)
        sedes = extraer_sedes(partidos)
        sedes.to_excel(OUT/"estadios.xlsx",index=False)
        print(f"Sedes localizadas: {sedes.latitud.notna().sum()}/{len(sedes)}")
    else:
        print("Para el mapa, coloca partidosWC26.xlsx junto al script y vuelve a ejecutar.")


def panel():
    import streamlit as st
    st.set_page_config(page_title="Mundial 2026",layout="wide")
    st.title("Mundial 2026 · Convocados, ligas y estadios")
    if not (OUT/"convocados.csv").exists():
        st.info("Primero ejecuta python Bloque_4.py desde la carpeta del proyecto.")
        return
    df = pd.read_csv(OUT/"convocados.csv",parse_dates=["fecha"])
    figuras,texto = graficos(df)
    jug,lig,sed = st.tabs(["Nacimientos","Cinco grandes ligas","Estadios"])
    with jug:
        st.plotly_chart(figuras[0])
        st.write(texto[0])
    with lig:
        st.plotly_chart(figuras[1])
        st.write(texto[1])
        distrib = estadisticas(df)[2]
        seleccion = st.selectbox("Ver recuento de una selección",distrib.index)
        st.dataframe(distrib.loc[[seleccion]])
        mayores = distrib.loc[seleccion]
        st.write(f"{seleccion}: {', '.join(mayores.index[mayores.eq(mayores.max())])} encabeza la distribución con {mayores.max()} convocados.")
        st.plotly_chart(figuras[2])
        st.plotly_chart(figuras[3])
        st.write(texto[2])
        st.caption("Club declarado al inscribirse en el Mundial. Referencia europea: temporada 2025/26. "
                   "Las plantillas disponibles en la API pueden ser parciales o diferir por fichajes.")
        if (OUT/"jugadores_grupo.csv").is_file():
            grupo = pd.read_csv(OUT/"jugadores_grupo.csv")
            st.subheader("¿Cuántos llegaron a jugar según el Excel del grupo?")
            conteo = grupo.groupby("liga").con_minutos.agg(convocados="size",con_minutos="sum")
            st.dataframe(conteo)
            st.caption(f"Filas sin minutos informados: {grupo.con_minutos.isna().sum()}.")
        st.subheader("Participación confirmada por football-data.org")
        st.dataframe(pd.read_csv(OUT/"cruce_api.csv"),hide_index=True)
        st.caption("Cruce por ID entre futbolistas de las ligas y titulares o sustituciones del Mundial. "
                   "Con cobertura parcial, el recuento es un mínimo. Un hueco indica datos insuficientes. "
                   "Un jugador con dos ligas puede aparecer en ambas en esta tabla.")
        with st.expander("Cobertura del cruce directo de la API y fuentes por liga"):
            st.dataframe(pd.read_csv(OUT/"cobertura_api.csv"))
            jugadores = pd.read_csv(OUT/"plantillas_api.csv")
            if len(jugadores):
                st.dataframe(jugadores.drop_duplicates(["liga","id_api"]).groupby("liga").agg(
                    jugadores_API=("id_api","size"),coincidencias_seguras=("coincide_convocado","sum")))
            else:
                st.write("Sin plantillas API disponibles. El recuento por club usa la convocatoria FIFA y los calendarios históricos.")
    with sed:
        ruta = BASE/"partidosWC26.xlsx"
        if not ruta.exists() or not (OUT/"estadios.xlsx").exists():
            st.info("Coloca partidosWC26.xlsx junto al script y ejecuta python Bloque_4.py para preparar el mapa.")
            return
        partidos = cargar_partidos(ruta)
        sedes = pd.read_excel(OUT/"estadios.xlsx")
        ronda = st.selectbox("Ronda",["Todas",*partidos.ronda.unique()])
        vista = resumen_sedes(partidos,sedes,ronda)
        st.write(f"{vista.partidos.sum()} partidos · {vista.goles.sum()} goles, excluidas las tandas.")
        if vista.latitud.isna().any():
            st.warning("Sedes pendientes: "+", ".join(vista.loc[vista.latitud.isna(),"estadio"]))
        if vista.latitud.notna().any():
            st.plotly_chart(mapa(vista))
        st.caption("Área: partidos. Color: goles. Coordenadas © OpenStreetMap contributors (ODbL). Fondo © CARTO y OpenStreetMap.")
        st.dataframe(vista)


if __name__=="__main__":
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    if get_script_run_ctx(suppress_warning=True):
        panel()
    else:
        parser = argparse.ArgumentParser(description="Prepara los datos del Mundial 2026")
        parser.add_argument("--token", help="Token de football-data.org (opcional)")
        args = parser.parse_args()
        token = args.token or TOKEN_FOOTBALL_DATA or os.getenv("FOOTBALL_DATA_TOKEN")
        if not token:
            token = getpass("Token de football-data.org (Enter para continuar solo con datos públicos): ")
        preparar(token.strip())
