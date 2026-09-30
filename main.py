import pandas as pd

euro_fem = pd.read_csv("datasetsWC26/2001eurocopa_fem_stats.csv", sep = ",")
match_lineups = pd.read_csv("datasetsWC26/2026match_lineups.csv", sep = ";")
match_register = pd.read_csv("datasetsWC26/2026match_register.csv", sep = ";")
national_teams = pd.read_csv("datasetsWC26/2026nationalteams.csv", sep = ",")
player_stats = pd.read_csv("datasetsWC26/2026player_stats.csv", sep = ";")
squads_and_players = pd.read_csv("datasetsWC26/2026squads_and_players.csv", sep = ";")
index_referees = pd.read_csv("datasetsWC26/index_referees.csv", sep = ";")
matche_mundial_202 = pd.read_csv("datasetsWC26/matches_mundial202.csv", sep = ",")
matches_mundial_2026 = pd.read_csv("datasetsWC26/matches_mundial2026.csv", sep = ";")
tournament_stages = pd.read_csv("datasetsWC26/tournament_stages.csv", sep = ",")
worldcup_venues = pd.read_csv("datasetsWC26/worldcup_venues.csv", sep = ";")


# Creamos los DataFrames partiendo de los csv que seguramente más cosas en común tienen.

df_partidos = matches_mundial_2026.copy()
df_jugadores = squads_and_players.copy()
df_eventos = match_register.copy()

# Limpiamos los posibles duplicados que haya.

df_partidos = df_partidos.drop_duplicates()
df_jugadores = df_jugadores.drop_duplicates()
df_eventos = df_eventos.drop_duplicates()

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

# A continuación, vamos a hacer rename de todos los nombres de columnas, tal y como se nos pide, y luego nos quedaremos solo con las columnas que queremos.

df_partidos = df_partidos.rename(columns={"date": "fecha_partido", "stage_name": "ronda", "stadium_name": "estadio", "city": "ciudad_partido",
 "country": "pais_partido", "home_score": "marcador_local", "away_score": "marcador_visitante", "home_penalty_score": "penalty_local",
 "away_penalty_score": "penalty_visitante", "name": "arbitro_partido"})

df_partidos = df_partidos[["fecha_partido", "ronda", "estadio", "ciudad_partido", "pais_partido", "seleccion_local", "seleccion_visitante",
 "marcador_local", "marcador_visitante", "prorroga", "penalty_local", "penalty_visitante", "arbitro_partido"]]





# Por último, cambiamos el nombre del índice y hacemos que empiece en 1 como nos piden.

df_partidos.index = range(1, len(df_partidos) + 1)
df_partidos.index.name = "index_partido" 

print(df_partidos)
#print(df_eventos)
#print(df_jugadores)