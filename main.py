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


#print(euro_fem, match_lineups, match_register, national_teams, player_stats, squads_and_players, index_referees, matche_mundial_202, matches_mundial_2026, tournament_stages, worldcup_venues)

df_partidos = matches_mundial_2026.copy()
df_jugadores = squads_and_players.copy()
df_eventos = match_register.copy()

print(df_partidos.head(10))
print(df_jugadores.head(10))
print(df_eventos.head(10))