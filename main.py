import pandas as pd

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

# Limpiamos los posibles duplicados que haya.

"""df_partidos = df_partidos.drop_duplicates()
df_jugadores = df_jugadores.drop_duplicates()
df_eventos = df_eventos.drop_duplicates()"""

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

# Ahora vamos a cambiar las columnas de los penaltys, ya que nos piden que sea 0 si no aplica y tiene NaN, lo mismo con la prórroga, que tiene que ser SI o NO.

df_partidos["home_penalty_score"] = df_partidos["home_penalty_score"].fillna(0)
df_partidos["away_penalty_score"] = df_partidos["away_penalty_score"].fillna(0)

def calcular_prorroga(resultado):
    if resultado == "Regular":
        return "NO"
    else:
        return "YES"
df_partidos["prorroga"] = df_partidos["result_type"].apply(calcular_prorroga)

# A continuación, vamos a hacer rename de todos los nombres de columnas, tal y como se nos pide, y luego pondremos el índice 
# que nos piden y el orden. Por último borramos duplicados.

df_partidos = df_partidos.rename(columns={"match_id": "index_partido", "date": "fecha_partido", "stage_name": "ronda",
"stadium_name": "estadio", "city": "ciudad_partido", "country": "pais_partido", "home_score": "marcador_local",
"away_score": "marcador_visitante", "home_penalty_score": "penalty_local", "away_penalty_score": "penalty_visitante", 
"name": "arbitro_partido"})

df_partidos = df_partidos.set_index("index_partido")

df_partidos = df_partidos[["fecha_partido", "ronda", "estadio", "ciudad_partido", "pais_partido", "seleccion_local", "seleccion_visitante",
"marcador_local", "marcador_visitante", "prorroga", "penalty_local", "penalty_visitante", "arbitro_partido"]]

df_partidos = df_partidos.drop_duplicates()

# Ahora pasamos al DataFrame de los jugadores, lo primero, meteremos todas las columnas que necesitemos con merge.

df_jugadores = pd.merge(df_jugadores, player_stats[["player_id", "player_name", "team_id", "position",
"matches_played", "minutes_played", "goals", "assists", "shots", "yellow_cards", "red_cards",
"saves", "goals_conceded", "average_rating"]], on=["player_id", "team_id", "player_name", "position"], how="left")
df_jugadores = pd.merge(df_jugadores, national_teams[["team_id", "team_name"]], on="team_id", how="left")

# Una vez hecho esto, vamos a renombrar todas las columnas tal y como nos piden y luego estableceremos el indice y el orden.
# Por último borramos duplicados.

df_jugadores = df_jugadores.rename(columns={"player_name": "nombre_jugador", "team_name": "seleccion_nacional", 
"club_team": "club_jugador", "caps": "partidos_seleccion", "position": "posicion", "market_value_eur": "valor_mercado",
"matches_played": "partidos_jugados", "minutes_played": "minutos_jugados", "goals": "goles", "assists": "asistencias",
"shots": "tiros", "yellow_cards": "tarjetas_amarillas", "red_cards": "tarjetas_rojas", "saves": "paradas", 
"goals_conceded": "goles_concedidos", "average_rating": "calificacion_media"})

df_jugadores = df_jugadores.set_index("nombre_jugador")

df_jugadores = df_jugadores[["seleccion_nacional", "club_jugador", "partidos_seleccion", "posicion", "valor_mercado",
"partidos_jugados", "minutos_jugados", "goles", "asistencias", "tiros", "tarjetas_amarillas", "tarjetas_rojas", 
"paradas", "goles_concedidos", "calificacion_media"]]

df_jugadores = df_jugadores.drop_duplicates()

# Ya hemos acabado los dos primeros DataFrames, ahora repetiremos el proceso con el tercero, empezamos metiendo todas las 
# columnas necesarias con merge. Luego asignaremos el índice y renombraremos las columnas, también eliminaremos los
# datos que no tienen sentido o nulos, como los del minuto 999. También aprovechamos para cambiar las filas de evento
# "Review VAR" y las llamamos "VAR Review", ya que había dos tipos de nombre para el mismo evento. Por último borramos duplicados.

df_eventos = pd.merge(df_eventos, squads_and_players[["player_name", "team_id", "player_id"]], on=["team_id", "player_id"], how="left")
df_eventos = pd.merge(df_eventos, national_teams[["team_name", "team_id"]], on="team_id", how="left")

df_eventos = df_eventos.rename(columns={"event_id": "index_evento", "match_id": "index_partido", "minute": "minuto_evento", 
"player_name": "nombre_jugador", "event_type": "tipo_evento", "team_name": "seleccion_evento"})

df_eventos = df_eventos.set_index("index_evento")

df_eventos = df_eventos[["minuto_evento", "index_partido", "nombre_jugador", "tipo_evento", "seleccion_evento"]]

df_eventos = df_eventos[(df_eventos["minuto_evento"] <= 120) | (df_eventos["minuto_evento"].isna())]

df_eventos = df_eventos.drop_duplicates()

df_eventos = df_eventos.replace("Review VAR", "VAR Review")


print(df_partidos)
print(df_jugadores)
print(df_eventos)


