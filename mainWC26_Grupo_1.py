import pandas as pd
import re
from sklearn.linear_model import LinearRegression

# Proyeto hecho por Eduardo del Cerro y Álvaro Contreras.

euro_fem = pd.read_csv("datasetsWC26/2001eurocopa_fem_stats.csv", sep = ",")
match_lineups = pd.read_csv("datasetsWC26/2026match_lineups.csv", sep = ";")
match_register = pd.read_csv("datasetsWC26/2026match_register.csv", sep = ";")
national_teams = pd.read_csv("datasetsWC26/2026nationalteams.csv", sep = ",")
player_stats = pd.read_csv("datasetsWC26/2026player_stats.csv", sep = ";")
squads_and_players = pd.read_csv("datasetsWC26/2026squads_and_players.csv", sep = ";")
index_referees = pd.read_csv("datasetsWC26/index_referees.csv", sep = ";")
matches_mundial_202 = pd.read_csv("datasetsWC26/matches_mundial202.csv", sep = ",")
matches_mundial_2026 = pd.read_csv("datasetsWC26/matches_mundial2026.csv", sep = ";")
tournament_stages = pd.read_csv("datasetsWC26/tournament_stages.csv", sep = ",")
worldcup_venues = pd.read_csv("datasetsWC26/worldcup_venues.csv", sep = ";")


# Creamos los DataFrames partiendo de los csv que seguramente más cosas en común tienen.

df_partidos = matches_mundial_2026.copy()
df_jugadores = squads_and_players.copy()
df_eventos = match_register.copy()


# A continuación vamos a renombrar o juntar de otros csv todas las columnas necesarias para cada DataFrame.
# Vamos a meter columnas de otros csv con el merge, pero antes limpiamos los posibles duplicados que pueda haber en los otros csv.

tournament_stages = tournament_stages.drop_duplicates()

df_partidos = pd.merge(df_partidos, tournament_stages[["stage_id", "stage_name"]], on="stage_id", how="left")

worldcup_venues = worldcup_venues.drop_duplicates()

df_partidos = pd.merge(df_partidos, worldcup_venues[["venue_id", "stadium_name", "city", "country"]], on="venue_id", how="left")

index_referees = index_referees.drop_duplicates()

df_partidos = pd.merge(df_partidos, index_referees[["referee_id", "name"]], on="referee_id", how="left")

# En este caso, hacemos un rename, porque sino al meter dos columnas con el mismo nombre, se les pone un _x y un _y automáticamente.
# Ya de paso eliminamos las columnas que no necesitamos.

national_teams = national_teams.drop_duplicates()

df_partidos = pd.merge(df_partidos, national_teams[["team_id", "team_name"]], left_on="home_team_id", right_on="team_id", how="left")
df_partidos = df_partidos.rename(columns={"team_name": "seleccion_local"})
df_partidos = df_partidos.drop(columns=["team_id"])

df_partidos = pd.merge(df_partidos, national_teams[["team_id", "team_name"]], left_on="away_team_id", right_on="team_id", how="left")
df_partidos = df_partidos.rename(columns={"team_name": "seleccion_visitante"})
df_partidos = df_partidos.drop(columns=["team_id"])

# Ahora vamos a cambiar las columnas de los penaltys, ya que nos piden que sea 0 si no aplica y tiene NaN, 
# lo mismo con la prórroga, que tiene que ser SI o NO.

df_partidos["home_penalty_score"] = df_partidos["home_penalty_score"].fillna(0)
df_partidos["away_penalty_score"] = df_partidos["away_penalty_score"].fillna(0)

def calcular_prorroga(resultado):
    if resultado == "Regular":
        return "NO"
    else:
        return "YES"
df_partidos["prorroga"] = df_partidos["result_type"].apply(calcular_prorroga)

# A continuación, vamos a hacer rename de todos los nombres de columnas, tal y como se nos pide, luego pondremos el índice 
# que nos piden y el orden. 

df_partidos = df_partidos.rename(columns={"match_id": "index_partido", "date": "fecha_partido", "stage_name": "ronda",
"stadium_name": "estadio", "city": "ciudad_partido", "country": "pais_partido", "home_score": "marcador_local",
"away_score": "marcador_visitante", "home_penalty_score": "penalty_local", "away_penalty_score": "penalty_visitante", 
"name": "arbitro_partido"})

df_partidos = df_partidos.set_index("index_partido")

df_partidos = df_partidos[["fecha_partido", "ronda", "estadio", "ciudad_partido", "pais_partido", "seleccion_local",
"seleccion_visitante", "marcador_local", "marcador_visitante", "prorroga", "penalty_local", "penalty_visitante", "arbitro_partido"]]

# Unificamos el formato de escribir Estados Unidos, ya que se diferenciaba como "usa" y "USA".

df_partidos["pais_partido"] = (df_partidos["pais_partido"].str.strip().str.upper())

# También nos hemos dado cuenta de que el nombre de este árbitro está mál escrito una vez, así que lo ponemos bien. Al igual
# que en las rondas, había algún espacio extra en "Quarter-finals" por ejemplo.

df_partidos["arbitro_partido"] = df_partidos["arbitro_partido"].replace("Rafael Claus", "Raphael Claus")

df_partidos["ronda"] = df_partidos["ronda"].str.strip()

# Nos damos cuenta de que hay valores de panltis anotados que no tienen sentido 20, 30, 40 y lo dividimos entre 10, ya que 
# 2, 3 y 4 si tiene sentido.

def borrar(num:int):
    if num> 10:
        return num/10
    else :
        return num
df_partidos["penalty_local"]=df_partidos["penalty_local"].map(borrar)

df_partidos["penalty_visitante"]=df_partidos["penalty_visitante"].map(borrar)

# Ahora creamos una columna de fecha_partido con un mismo formato de fecha utilizando expresiones regulares.

def unificar_fecha(fecha):
    fecha = str(fecha).strip().lower()

    # Tenemos que diferenciar entre todos los posibles casos.

    # Diccionario para pasar los meses a número.

    meses = {"june": "06", "junio": "06", "jun": "06", "july": "07", "julio": "07", "jul": "07"}

    # DD/MM/YYYY o DD.MM.YYYY
    match = re.search(r"^(\d{2})[/\.](\d{2})[/\.](\d{4})$", fecha)  
    if match:
        dia, mes, anio = match.group(1), match.group(2), match.group(3)
        if mes not in ["06", "07"]:
            return f"{mes}/{dia}/{anio}"
        else:
            return f"{dia}/{mes}/{anio}"

    # MM/DD/YYYY
    match = re.search(r"^(\d{2})-(\d{2})-(\d{4})$", fecha)
    if match:
        mes, dia, anio = match.group(1), match.group(2), match.group(3)
        if mes not in ["06", "07"]:
            return f"{mes}/{dia}/{anio}"
        else:
            return f"{dia}/{mes}/{anio}"

    # YYYYMMDD
    match = re.search(r"^(\d{4})(\d{2})(\d{2})$", fecha)
    if match:
        anio, mes, dia = match.group(1), match.group(2), match.group(3)
        return f"{dia}/{mes}/{anio}"

    # YYYY-MM-DDTHH:MM:SSZ
    match =  re.search(r"^(\d{4})-(\d{2})-(\d{2})t", fecha)
    if match:
        anio, mes, dia = match.group(1), match.group(2), match.group(3)
        return f"{dia}/{mes}/{anio}"

    # DD-mes-YY
    match = re.search(r"^(\d{1,2})-([a-z]+)-(\d{2})$", fecha)
    if match:
        dia, mes_texto, anio_corto = match.group(1), match.group(2), match.group(3)
        mes = meses[mes_texto]
        anio = f"20{anio_corto}"
        return f"{dia.zfill(2)}/{mes}/{anio}"

    # DD de mes de YYYY
    match = re.search(r"^(\d{1,2})\s+(de\s+)?([a-z]+)\s+(de\s+)?(\d{4})$", fecha)
    if match:
        dia, mes_texto, anio = match.group(1), match.group(3), match.group(5)
        mes = meses[mes_texto]
        return f"{dia.zfill(2)}/{mes}/{anio}"

    # Mes DD, YYYY
    match = re.search(r"^([a-z]+)\s+(\d{1,2})(?:,)?\s+(\d{4})$", fecha)
    if match:
        mes_texto, dia, anio = match.group(1), match.group(2), match.group(3)
        mes = meses[mes_texto]
        return f"{dia.zfill(2)}/{mes}/{anio}"

    return fecha

df_partidos["fecha_partido"] = df_partidos["fecha_partido"].apply(unificar_fecha)

# Por último borramos duplicados.

df_partidos = df_partidos.drop_duplicates()


# Ahora pasamos al DataFrame de los jugadores, lo primero, meteremos todas las columnas que necesitemos con merge.

df_jugadores = pd.merge(df_jugadores, player_stats[["player_id", "player_name", "team_id", "position",
"matches_played", "minutes_played", "goals", "assists", "shots", "yellow_cards", "red_cards",
"saves", "goals_conceded", "average_rating"]], on=["player_id", "team_id", "player_name", "position"], how="left")
df_jugadores = pd.merge(df_jugadores, national_teams[["team_id", "team_name"]], on="team_id", how="left")

# Una vez hecho esto, vamos a renombrar todas las columnas tal y como nos piden y luego estableceremos el indice y el orden.

df_jugadores = df_jugadores.rename(columns={"player_name": "nombre_jugador", "team_name": "seleccion_nacional", 
"club_team": "club_jugador", "caps": "partidos_seleccion", "position": "posicion", "market_value_eur": "valor_mercado",
"matches_played": "partidos_jugados", "minutes_played": "minutos_jugados", "goals": "goles", "assists": "asistencias",
"shots": "tiros", "yellow_cards": "tarjetas_amarillas", "red_cards": "tarjetas_rojas", "saves": "paradas", 
"goals_conceded": "goles_concedidos", "average_rating": "calificacion_media"})

df_jugadores = df_jugadores.set_index("nombre_jugador")

df_jugadores = df_jugadores[["seleccion_nacional", "club_jugador", "partidos_seleccion", "posicion", "valor_mercado",
"partidos_jugados", "minutos_jugados", "goles", "asistencias", "tiros", "tarjetas_amarillas", "tarjetas_rojas", 
"paradas", "goles_concedidos", "calificacion_media"]]

# Observamos un caso atípico de un portero con 9 disparos, es imposible así que lo eliminamos.

def sustituir_porterto_tiros(fila,columna):
    if fila["posicion"] == "GK":
        if fila[columna] == 9:
            return 0
    return fila[columna]

df_jugadores["tiros"]=df_jugadores.apply(sustituir_porterto_tiros,axis=1,columna="tiros")
 
# Vamos a completar datos faltantes mediante una imputación por la media, guiándonos de la media de valor de su equipo.

medias_por_pais = df_jugadores.groupby("seleccion_nacional")["valor_mercado"].mean()
df_jugadores["valor_mercado"] = df_jugadores["valor_mercado"].fillna(df_jugadores["seleccion_nacional"].map(medias_por_pais))

# Ahora completaremos datos faltantes mediante imputación por regresión basándonos en estadísticas.

columnas_portero = ["paradas", "goles_concedidos", "tarjetas_amarillas", "tarjetas_rojas"]
columnas_campo = ["goles", "asistencias", "tarjetas_amarillas", "tarjetas_rojas"]

df_jugadores[columnas_portero] = df_jugadores[columnas_portero].fillna(0)
df_jugadores[columnas_campo] = df_jugadores[columnas_campo].fillna(0)

def imputar_regresion(df, condicion, columnas_x):
    con_nota = df[condicion & df["calificacion_media"].notna()]
    sin_nota = df[condicion & df["calificacion_media"].isna()]
    
    if len(sin_nota) > 0:
        modelo = LinearRegression()
        modelo.fit(con_nota[columnas_x], con_nota["calificacion_media"])
        
        predicciones = modelo.predict(sin_nota[columnas_x])
        
        df.loc[condicion & df["calificacion_media"].isna(), "calificacion_media"] = predicciones

nombre_posicion_portero = "GK" 

es_portero = df_jugadores["posicion"] == nombre_posicion_portero
es_jugador_campo = df_jugadores["posicion"] != nombre_posicion_portero

imputar_regresion(df_jugadores, es_portero, columnas_portero)
imputar_regresion(df_jugadores, es_jugador_campo, columnas_campo)

# Por último borramos duplicados.

df_jugadores = df_jugadores.drop_duplicates()


# Ya hemos acabado los dos primeros DataFrames, ahora repetiremos el proceso con el tercero, empezamos metiendo todas las 
# columnas necesarias con merge. Luego asignaremos el índice y renombraremos las columnas, también eliminaremos los
# datos que no tienen sentido, como los del minuto 999, los nulos todavía no. También aprovechamos para cambiar las columnas de evento.

df_eventos = pd.merge(df_eventos, squads_and_players[["player_name", "team_id", "player_id"]], on=["team_id", "player_id"], how="left")
df_eventos = pd.merge(df_eventos, national_teams[["team_name", "team_id"]], on="team_id", how="left")

df_eventos = df_eventos.rename(columns={"event_id": "index_evento", "match_id": "index_partido", "minute": "minuto_evento", 
"player_name": "nombre_jugador", "event_type": "tipo_evento", "team_name": "seleccion_evento"})

df_eventos = df_eventos.set_index("index_evento")

df_eventos = df_eventos[["minuto_evento", "index_partido", "nombre_jugador", "tipo_evento", "seleccion_evento"]]

df_eventos = df_eventos[((df_eventos["minuto_evento"] >= 0) & (df_eventos["minuto_evento"] <= 120)) | (df_eventos["minuto_evento"].isna())]

# "Review VAR" y las llamamos "VAR Review", ya que había dos tipos de nombre para el mismo evento. 

df_eventos = df_eventos.replace("Review VAR", "VAR Review")

# Nos hemos dado cuenta que en los eventos había algunos que ocurrían por selecciones que eran clubes realmente como el
# Real Madrid y así, por lo que los quitamos todos, ya que coincide que tienen índice de partido nulos.

df_eventos = df_eventos.dropna(subset=["index_partido"])

# Ahora completamos los datos faltantes mediante imputación por interpolación y por último borramos duplicados.

df_eventos["minuto_evento"] = df_eventos["minuto_evento"].interpolate(method="linear").round()

df_eventos = df_eventos.drop_duplicates()


# Para concluir el bloque 1, importaremos los DataFrames a archivos Excel.

df_partidos.to_excel("partidosWC26.xlsx")
df_jugadores.to_excel("jugadoresWC2026.xlsx")
df_eventos.to_excel("eventosWC26.xlsx")
