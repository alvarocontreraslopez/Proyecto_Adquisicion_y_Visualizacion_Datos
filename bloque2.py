import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

# Proyecto hecho por Eduardo del Cerro y Álvaro Contreras - Bloque 2.

# Configuramos la página de Streamlit para que se vea ancha y limpia.
st.set_page_config(page_title="Análisis Mundial 2026", layout="wide")
st.title("Análisis Resumen del Mundial 2026 - Bloque 2")

# Primero importamos los archivos Excel que generamos al final del Bloque 1.
# Ponemos index_col=0 en partidos y eventos para mantener el índice que fijamos, 
# pero en jugadores lo reseteamos luego o lo mantenemos como columna para poder graficar los nombres fácilmente.

df_partidos = pd.read_excel("partidosWC26.xlsx", index_col="index_partido")
df_jugadores = pd.read_excel("jugadoresWC2026.xlsx")
df_eventos = pd.read_excel("eventosWC26.xlsx", index_col="index_evento")

# Nos aseguramos de que si nombre_jugador se quedó como índice al importar, lo tengamos accesible como columna también.
if "nombre_jugador" not in df_jugadores.columns:
    df_jugadores = df_jugadores.reset_index()

# Limpiamos posibles espacios en blanco en los tipos de evento por si acaso.
df_eventos["tipo_evento"] = df_eventos["tipo_evento"].astype(str).str.strip()


# ANÁLISIS 1: VENTANAS DE PARTIDOS

st.header("ANÁLISIS 1. Ventanas de Partidos")

# 1) Gráfico de barras de eventos para un partido a escoger.
st.subheader("1) Eventos sucedidos en un partido")

# Creamos una columna descriptiva en df_partidos para que en el selector se vea qué partido es cada índice.
df_partidos["etiqueta_partido"] = (
    df_partidos.index.astype(str) + " - " + 
    df_partidos["seleccion_local"] + " vs " + 
    df_partidos["seleccion_visitante"] + " (" + df_partidos["ronda"] + ")"
)

partido_seleccionado = st.selectbox(
    "Escoge un partido para ver su línea temporal de eventos:",
    options=df_partidos.index,
    format_func=lambda x: df_partidos.loc[x, "etiqueta_partido"]
)

# Filtramos los eventos que pertenecen únicamente al partido que hemos seleccionado.
eventos_partido = df_eventos[df_eventos["index_partido"] == partido_seleccionado].copy()
eventos_partido = eventos_partido.sort_values(by="minuto_evento")

# Para que se representen barras verticales en el eje temporal mostrando el tipo de evento,
# le asignamos una altura base de 1 a cada evento ocurrido y usamos el color para la leyenda.
eventos_partido["ocurrencia"] = 1

fig1 = px.bar(
    eventos_partido,
    x="minuto_evento",
    y="ocurrencia",
    color="tipo_evento",
    hover_name="nombre_jugador",
    hover_data={"minuto_evento": True, "tipo_evento": True, "seleccion_evento": True, "ocurrencia": False},
    text="nombre_jugador",
    labels={"minuto_evento": "Tiempo de partido (Minuto)", "tipo_evento": "Tipo de Evento", "ocurrencia": "Evento"},
    title=f"Cronología de eventos: {df_partidos.loc[partido_seleccionado, 'etiqueta_partido']}"
)
fig1.update_traces(textposition="outside")
fig1.update_xaxes(range=[0, 125], dtick=15)
fig1.update_yaxes(showticklabels=False)
st.plotly_chart(fig1, use_container_width=True)


# 2) Mapa de calor de densidad de eventos a lo largo del tiempo.

st.subheader("2) Mapa de calor de densidad de eventos en el tiempo")

# Juntamos los eventos con los partidos usando merge para saber en qué ronda ocurrió cada evento.
df_eventos_ronda = pd.merge(
    df_eventos, 
    df_partidos[["ronda", "prorroga"]], 
    left_on="index_partido", 
    right_index=True, 
    how="left"
)

col_f1, col_f2 = st.columns(2)
with col_f1:
    tipos_disponibles = ["Todos"] + sorted(df_eventos_ronda["tipo_evento"].dropna().unique().tolist())
    filtro_tipo = st.multiselect("Filtrar por Tipo de Evento:", options=tipos_disponibles, default=["Todos"])
with col_f2:
    rondas_disponibles = ["Todas"] + sorted(df_eventos_ronda["ronda"].dropna().unique().tolist())
    filtro_ronda = st.multiselect("Filtrar por Ronda:", options=rondas_disponibles, default=["Todas"])

df_heatmap = df_eventos_ronda.copy()
if "Todos" not in filtro_tipo and len(filtro_tipo) > 0:
    df_heatmap = df_heatmap[df_heatmap["tipo_evento"].isin(filtro_tipo)]
if "Todas" not in filtro_ronda and len(filtro_ronda) > 0:
    df_heatmap = df_heatmap[df_heatmap["ronda"].isin(filtro_ronda)]

# Creamos intervalos de 15 minutos para analizar bien qué pasa en cada tramo y comparar 1ª parte, 2ª parte y prórroga.
bins = [0, 15, 30, 45, 60, 75, 90, 105, 120]
labels_bins = ["0-15'", "16-30'", "31-45'", "46-60'", "61-75'", "76-90'", "91-105' (Prórroga)", "106-120' (Prórroga)"]
df_heatmap["tramo_minuto"] = pd.cut(df_heatmap["minuto_evento"], bins=bins, labels=labels_bins, include_lowest=True)

# Agrupamos en una matriz mediante crosstab para pintar el mapa de calor entre Tipo de Evento y Tramo de Minuto.
matriz_calor = pd.crosstab(df_heatmap["tipo_evento"], df_heatmap["tramo_minuto"])

fig2 = px.imshow(
    matriz_calor,
    text_auto=True,
    aspect="auto",
    color_continuous_scale="YlOrRd",
    labels=dict(x="Tramo de Partido (Minutos)", y="Tipo de Evento", color="Nº de Eventos"),
    title="Densidad de eventos por tramo de partido y tipo"
)
st.plotly_chart(fig2, use_container_width=True)


# 3) Gráfico circular de eventos a favor y en contra por Selección.

st.subheader("3) Distribución de eventos a favor y en contra por Selección")

# Obtenemos todas las selecciones únicas del torneo y creamos el selector.
selecciones_unicas = sorted(df_partidos["seleccion_local"].dropna().unique().tolist())
seleccion_elegida = st.selectbox("Escoge una Selección para analizar sus eventos:", options=selecciones_unicas)

# Buscamos todos los partidos en los que ha participado la selección elegida (ya sea como local o como visitante).
partidos_sel = df_partidos[
    (df_partidos["seleccion_local"] == seleccion_elegida) | 
    (df_partidos["seleccion_visitante"] == seleccion_elegida)
].index

# Filtramos todos los eventos que ocurrieron en esos partidos.
eventos_sel = df_eventos[df_eventos["index_partido"].isin(partidos_sel)].copy()

# Ahora diferenciamos si el evento fue de la propia selección o del equipo rival.
# De esta forma vemos claramente los goles a favor vs en contra, amarillas propias vs amarillas al rival, etc.
def clasificar_evento_seleccion(fila):
    tipo = fila["tipo_evento"]
    if fila["seleccion_evento"] == seleccion_elegida:
        return f"{tipo} (A favor / Propio)"
    else:
        return f"{tipo} (En contra / Rival)"

eventos_sel["categoria_evento"] = eventos_sel.apply(clasificar_evento_seleccion, axis=1)
conteo_circular = eventos_sel["categoria_evento"].value_counts().reset_index()
conteo_circular.columns = ["Categoria", "Cantidad"]

fig3 = px.pie(
    conteo_circular,
    names="Categoria",
    values="Cantidad",
    hole=0.4,
    title=f"Distribución de eventos en los partidos de {seleccion_elegida} (A favor vs En contra)"
)
fig3.update_traces(textinfo="value+label")
st.plotly_chart(fig3, use_container_width=True)


# ANÁLISIS 2: RENDIMIENTO DE JUGADORES CLAVE

st.header("ANÁLISIS 2. Rendimiento de Jugadores Clave")

# Ejercicio 4: Dispersión Valor de Mercado vs Calificación Media (>= 180 min).

st.subheader("4) Valor de Mercado vs Calificación Media (Mínimo 180 minutos jugados)")

# Primero nos quedamos únicamente con los jugadores que han disputado al menos 180 minutos como pide el enunciado.
df_jug_180 = df_jugadores[df_jugadores["minutos_jugados"] >= 180].copy()

col_j1, col_j2, col_j3 = st.columns(3)
with col_j1:
    sel_jug = st.selectbox("Filtrar por Selección:", ["Todas"] + sorted(df_jug_180["seleccion_nacional"].dropna().unique().tolist()))
with col_j2:
    pos_jug = st.selectbox("Filtrar por Posición:", ["Todas"] + sorted(df_jug_180["posicion"].dropna().unique().tolist()))
with col_j3:
    part_jug = st.selectbox("Filtrar por Partidos Jugados:", ["Todos"] + sorted(df_jug_180["partidos_jugados"].dropna().unique().tolist()))

df_disp = df_jug_180.copy()
if sel_jug != "Todas":
    df_disp = df_disp[df_disp["seleccion_nacional"] == sel_jug]
if pos_jug != "Todas":
    df_disp = df_disp[df_disp["posicion"] == pos_jug]
if part_jug != "Todos":
    df_disp = df_disp[df_disp["partidos_jugados"] == part_jug]

# Calculamos el coeficiente de correlación de Pearson entre ambas variables para responder a la pregunta.
correlacion = df_disp["valor_mercado"].corr(df_disp["calificacion_media"])
st.markdown(f"**Coeficiente de correlación (Valor de Mercado vs Calificación Media):** `{correlacion:.3f}`")

fig4 = px.scatter(
    df_disp,
    x="valor_mercado",
    y="calificacion_media",
    color="posicion",
    hover_name="nombre_jugador",
    hover_data=["seleccion_nacional", "club_jugador", "partidos_jugados", "minutos_jugados", "goles", "asistencias"],
    labels={"valor_mercado": "Valor de Mercado (€)", "calificacion_media": "Calificación Media (0-10)", "posicion": "Posición"},
    title="Relación entre Valor de Mercado y Calificación Media (>= 180 min)"
)
st.plotly_chart(fig4, use_container_width=True)


# Ejercicio 5: Métricas por minuto, métrica agregada y Top 15 vs Ranking Valor.

st.subheader("5) Top 15 Jugadores según métricas por minuto y su Ranking en Valor de Mercado")

# Para calcular las métricas por minuto sin que nos salgan divisiones por cero o valores irreales de alguien
# que jugó 2 minutos y metió un gol, tomamos los jugadores que han tenido minutos (> 0, o >= 90 para mayor estabilidad).
df_metricas = df_jugadores[df_jugadores["minutos_jugados"] > 0].copy()

# Calculamos el ranking de valor de mercado en todo el Mundial (1º el más caro, etc.).
df_metricas["ranking_valor_num"] = df_metricas["valor_mercado"].rank(ascending=False, method="min").astype(int)
df_metricas["ranking_valor_str"] = df_metricas["ranking_valor_num"].astype(str) + "º"

# Definimos las 6 métricas que nos pide el enunciado.
df_metricas["goles/minuto"] = df_metricas["goles"] / df_metricas["minutos_jugados"]
df_metricas["goles+asistencias/minuto"] = (df_metricas["goles"] + df_metricas["asistencias"]) / df_metricas["minutos_jugados"]
df_metricas["asistencias/minuto"] = df_metricas["asistencias"] / df_metricas["minutos_jugados"]
df_metricas["goles_concedidos/minuto"] = df_metricas["goles_concedidos"] / df_metricas["minutos_jugados"]
df_metricas["tarjetas_amarillas/minuto"] = df_metricas["tarjetas_amarillas"] / df_metricas["minutos_jugados"]
df_metricas["tarjetas_rojas/minuto"] = df_metricas["tarjetas_rojas"] / df_metricas["minutos_jugados"]

# Creamos la métrica agregada ponderando positivamente lo que aporta al equipo y restando lo que penaliza.
df_metricas["metrica_agregada"] = (
    0.45 * df_metricas["goles/minuto"] +
    0.35 * df_metricas["asistencias/minuto"] -
    0.05 * df_metricas["goles_concedidos/minuto"] -
    0.05 * df_metricas["tarjetas_amarillas/minuto"] -
    0.10 * df_metricas["tarjetas_rojas/minuto"]
)

lista_metricas = [
    "metrica_agregada",
    "goles/minuto",
    "goles+asistencias/minuto",
    "asistencias/minuto",
    "goles_concedidos/minuto",
    "tarjetas_amarillas/minuto",
    "tarjetas_rojas/minuto"
]

metrica_elegida = st.selectbox("Escoge la métrica para visualizar el Top 15 de jugadores:", options=lista_metricas)

# Filtramos al menos 90 minutos jugados para evitar casos atípicos de 1 minuto jugado, y sacamos el Top 15.
top15_jugadores = df_metricas[df_metricas["minutos_jugados"] >= 90].sort_values(by=metrica_elegida, ascending=False).head(15)

# Creamos una etiqueta que junte el nombre con su ranking de valor de mercado, además de mostrarlo sobre la barra.
top15_jugadores["etiqueta_ranking"] = "Rank Valor: " + top15_jugadores["ranking_valor_str"]

fig5 = px.bar(
    top15_jugadores,
    x="nombre_jugador",
    y=metrica_elegida,
    color="seleccion_nacional",
    text="etiqueta_ranking",
    hover_data=["valor_mercado", "ranking_valor_str", "minutos_jugados", "goles", "asistencias", "calificacion_media"],
    labels={"nombre_jugador": "Jugador", metrica_elegida: f"Valor de {metrica_elegida}", "seleccion_nacional": "Selección"},
    title=f"Top 15 Jugadores en '{metrica_elegida}' (junto a su Ranking de Valor de Mercado)"
)
fig5.update_traces(textposition="outside")
st.plotly_chart(fig5, use_container_width=True)


# Ejercicio 6: Gráfico de burbujas (Minutos, Calificación, Valor y si ha marcado).

st.subheader("6) Gráfico de Burbujas: Minutos Jugados, Calificación Media y Valor de Mercado")

col_b1, col_b2 = st.columns(2)
with col_b1:
    sel_burbuja = st.selectbox("Seleccionar Selección (Burbujas):", ["Todas"] + sorted(df_jugadores["seleccion_nacional"].dropna().unique().tolist()))
with col_b2:
    pos_burbuja = st.selectbox("Seleccionar Posición (Burbujas):", ["Todas"] + sorted(df_jugadores["posicion"].dropna().unique().tolist()))

df_burbujas = df_jugadores[df_jugadores["minutos_jugados"] > 0].copy()
if sel_burbuja != "Todas":
    df_burbujas = df_burbujas[df_burbujas["seleccion_nacional"] == sel_burbuja]
if pos_burbuja != "Todas":
    df_burbujas = df_burbujas[df_burbujas["posicion"] == pos_burbuja]

# Creamos una columna categórica para pintar de un color específico a los jugadores que han marcado gol.
df_burbujas["ha_marcado"] = df_burbujas["goles"].apply(lambda g: "Ha marcado (>= 1 gol)" if g > 0 else "Sin goles (0 goles)")

fig6 = px.scatter(
    df_burbujas,
    x="minutos_jugados",
    y="calificacion_media",
    size="valor_mercado",
    color="ha_marcado",
    color_discrete_map={"Ha marcado (>= 1 gol)": "#E63946", "Sin goles (0 goles)": "#457B9D"},
    hover_name="nombre_jugador",
    hover_data=["seleccion_nacional", "posicion", "valor_mercado", "goles", "asistencias"],
    size_max=45,
    labels={
        "minutos_jugados": "Minutos Jugados",
        "calificacion_media": "Calificación Media",
        "valor_mercado": "Valor de Mercado (€)",
        "ha_marcado": "¿Goleador?"
    },
    title="Relación entre Minutos Jugados, Calificación Media y Valor de Mercado (Tamaño = Valor)"
)
st.plotly_chart(fig6, use_container_width=True)


# ANÁLISIS 3: IMPACTO ARBITRAL

st.header("ANÁLISIS 3. Impacto Arbitral")

# Ejercicio 7: Diagrama de caja (Box Plot) de tarjetas por partido según ronda.

st.subheader("7) Distribución del número de tarjetas por partido agrupado por Ronda")

# Identificamos en df_eventos cuáles son tarjetas (amarillas o rojas).
# Usamos str.contains en minúsculas para capturar tanto "Yellow Card"/"Red Card" como "Tarjeta Amarilla"/"Roja".
condicion_tarjeta = df_eventos["tipo_evento"].str.lower().str.contains("card|tarjeta|amarilla|roja", na=False)
df_tarjetas = df_eventos[condicion_tarjeta]

# Contamos cuántas tarjetas hubo en cada partido.
tarjetas_por_partido = df_tarjetas.groupby("index_partido").size().rename("total_tarjetas")

# Unimos este conteo con df_partidos. Si un partido no tuvo ninguna tarjeta, le ponemos un 0 con fillna.
df_partidos_arb = df_partidos.copy()
df_partidos_arb = df_partidos_arb.join(tarjetas_por_partido, how="left")
df_partidos_arb["total_tarjetas"] = df_partidos_arb["total_tarjetas"].fillna(0)

fig7 = px.box(
    df_partidos_arb,
    x="ronda",
    y="total_tarjetas",
    points="all",
    color="ronda",
    hover_name="etiqueta_partido",
    hover_data=["arbitro_partido", "fecha_partido", "total_tarjetas"],
    labels={"ronda": "Ronda del Mundial", "total_tarjetas": "Número de Tarjetas (Amarillas + Rojas)"},
    title="Distribución de tarjetas por partido en cada Ronda del Mundial"
)
st.plotly_chart(fig7, use_container_width=True)


# Ejercicio 8: Índice de Intervención Arbitral por partido y media por árbitro.

st.subheader("8) Índice de Intervención Arbitral")

# Definimos la función que asigna los puntos de intervención arbitral a cada evento según el enunciado:
# Tarjeta amarilla = 1 pto, Tarjeta roja = 3 ptos, VAR Review = 1 pto, Gol = 0.2 ptos.
def puntos_intervencion(evento):
    ev = str(evento).strip().lower()
    if "yellow" in ev or "amarilla" in ev:
        return 1.0
    elif "red" in ev or "roja" in ev:
        return 3.0
    elif "var" in ev:
        return 1.0
    elif ev in ["goal", "gol", "penalty goal", "own goal"]:
        return 0.2
    else:
        return 0.0

df_eventos["puntos_arb"] = df_eventos["tipo_evento"].apply(puntos_intervencion)

# Sumamos los puntos de intervención por cada partido y los metemos en nuestro DataFrame de partidos.
indice_por_partido = df_eventos.groupby("index_partido")["puntos_arb"].sum().rename("indice_intervencion")
df_partidos_arb = df_partidos_arb.join(indice_por_partido, how="left")
df_partidos_arb["indice_intervencion"] = df_partidos_arb["indice_intervencion"].fillna(0.0)

col_a1, col_a2 = st.columns(2)
with col_a1:
    ronda_arb = st.selectbox("Filtrar por Ronda (Árbitros):", ["Todas"] + sorted(df_partidos_arb["ronda"].dropna().unique().tolist()))
with col_a2:
    sel_arb = st.selectbox("Filtrar por Selección (Árbitros):", ["Todas"] + selecciones_unicas)

df_arb_filtrado = df_partidos_arb.copy()
if ronda_arb != "Todas":
    df_arb_filtrado = df_arb_filtrado[df_arb_filtrado["ronda"] == ronda_arb]
if sel_arb != "Todas":
    df_arb_filtrado = df_arb_filtrado[
        (df_arb_filtrado["seleccion_local"] == sel_arb) | 
        (df_arb_filtrado["seleccion_visitante"] == sel_arb)
    ]

# Calculamos la media del Índice de Intervención para cada árbitro en los partidos filtrados.
medias_arbitros = df_arb_filtrado.groupby("arbitro_partido")["indice_intervencion"].mean().reset_index()
medias_arbitros = medias_arbitros.sort_values(by="indice_intervencion", ascending=True)

# Representamos para cada árbitro (eje Y) el valor en sus partidos arbitrados (eje X) y añadimos la media del índice.
fig8 = go.Figure()

# Añadimos primero los puntos de cada partido individual arbitrado.
fig8.add_trace(go.Scatter(
    x=df_arb_filtrado["indice_intervencion"],
    y=df_arb_filtrado["arbitro_partido"],
    mode="markers",
    name="Partido individual",
    marker=dict(color="#1D3557", size=9, opacity=0.7),
    text=df_arb_filtrado["etiqueta_partido"],
    hovertemplate="<b>%{y}</b><br>Partido: %{text}<br>Índice Partido: %{x:.2f}<extra></extra>"
))

# Añadimos los rombos rojos que marcan la media de cada árbitro.
fig8.add_trace(go.Scatter(
    x=medias_arbitros["indice_intervencion"],
    y=medias_arbitros["arbitro_partido"],
    mode="markers",
    name="Media del Árbitro",
    marker=dict(color="#E63946", size=12, symbol="diamond"),
    hovertemplate="<b>%{y}</b><br>Media Índice: %{x:.2f}<extra></extra>"
))

fig8.update_layout(
    title="Índice de Intervención Arbitral por Árbitro (Partidos individuales y Media)",
    xaxis_title="Índice de Intervención Arbitral (Puntos)",
    yaxis_title="Árbitro",
    yaxis=dict(categoryorder="array", categoryarray=medias_arbitros["arbitro_partido"].tolist()),
    height=650
)
st.plotly_chart(fig8, use_container_width=True)

# Mostramos un resumen automático cuando se selecciona una Selección para contestar qué árbitro fue más y menos severo.
if sel_arb != "Todas" and len(df_arb_filtrado) > 0:
    partido_mas_severo = df_arb_filtrado.loc[df_arb_filtrado["indice_intervencion"].idxmax()]
    partido_menos_severo = df_arb_filtrado.loc[df_arb_filtrado["indice_intervencion"].idxmin()]
    st.info(
        f"**Resumen para {sel_arb}:**\n"
        f"- **Árbitro más severo:** {partido_mas_severo['arbitro_partido']} "
        f"(Índice: {partido_mas_severo['indice_intervencion']:.2f} en *{partido_mas_severo['etiqueta_partido']}*)\n"
        f"- **Árbitro menos severo:** {partido_menos_severo['arbitro_partido']} "
        f"(Índice: {partido_menos_severo['indice_intervencion']:.2f} en *{partido_menos_severo['etiqueta_partido']}*)"
    )
 