# Bloque 4 · Mundial de 2026 · Enunciado V5

## Entrega e integración

Fecha de Moodle: 10 de diciembre de 2026 a las 23:59 (hora peninsular). El archivo Moodle_Bloque_4_V5.zip incluye un script y el enlace al repositorio del grupo.

En GitHub, selecciona la rama b4-estadios. En Add file → Upload files arrastra juntos Bloque_4.py, requirements_bloque4.txt y GUIA_BLOQUE_4.md desde la carpeta Para_GitHub. Deben quedar junto a partidosWC26.xlsx y jugadoresWC26.xlsx. Commit sugerido: «Adapta el bloque 4 a la V5 e integra el análisis de ligas». Usa Compare & pull request, con base main. Si la rama ya fue integrada, crea una rama b4-final desde main. Un compañero puede probar el script, comentar qué comprobó e integrar los cambios. Si el repositorio sigue siendo privado, el docente necesita acceso.

## Ejecutarlo en Windows

Abre PowerShell dentro de la copia local del repositorio. Instala Python 3.11 o 3.12 y ejecuta:

```powershell
python -m pip install -r requirements_bloque4.txt
$env:FOOTBALL_DATA_TOKEN = Read-Host "Token de football-data.org"
python Bloque_4.py
python -m streamlit run Bloque_4.py
```

El token es el de football-data.org (registro gratuito). Consérvalo en la sesión local. Se consultan equipos/plantillas y alineaciones por competición. Cada URL satisfactoria queda en resultados_b4/cache. La tabla de cobertura indica competiciones accesibles, plantillas obtenidas y partidos con ambos onces. Si tu plan restringe la temporada o las alineaciones, el panel muestra los huecos y los recuentos confirmados. Para recalcular tras un cambio de plan, elimina únicamente la caché local de resultados_b4 y repite la extracción. Los dos comandos finales se ejecutan desde la carpeta del proyecto.

## Población y fuentes

- La lista FIFA de inscripción aporta nombres, selecciones, clubes y fechas de nacimiento para 1.248 convocados. Cada jugador cuenta una vez en las comparaciones entre Mundiales. Una convocatoria puede incluir suplentes que nunca salieron al campo. [Convocatorias FIFA](https://fdp.fifa.org/assetspublic/ce281/pdf/SquadLists-English.pdf)
- Para las ligas se utiliza la temporada europea 2025/26. Football-data.org permite solicitar equipos de cada liga por temporada. El script solicita además los encuentros de las ligas y del Mundial con las alineaciones y sustituciones desplegadas. Los IDs compartidos permiten contar jugadores de las ligas que aparecen en el Mundial. El detalle de clubes de un jugador traspasado puede contener dos filas; en el cruce por liga los IDs son únicos. Un recuento bajo con pocas alineaciones solo confirma un mínimo. [Documentación de competiciones](https://docs.football-data.org/general/v4/competition.html) · [Cabeceras de consulta](https://docs.football-data.org/general/v4/lookup_tables.html)
- Para calcular la representación independientemente del acceso al plan, el club de inscripción se contrasta con los clubes de los calendarios 2025/26 de OpenFootball. Se mantienen separados «Otras ligas» y «Sin determinar». El panel también lee los minutos del Excel de clase cuando está presente. [Calendarios](https://github.com/openfootball/football.json)
- El Excel de partidos aporta estadio, ronda y marcadores. Se localiza cada recinto mediante su identificador estable de OpenStreetMap y se calcula el centro de la caja que contiene su contorno. La tabla conserva la URL del objeto. El mapa utiliza el área de la burbuja para los partidos y el color para los goles del marcador, incluidas las prórrogas. Las tandas se excluyen. [API OSM v0.6](https://wiki.openstreetmap.org/wiki/API_v0.6)

## Resultados y comprobaciones

- Los 1.248 convocados tienen fecha. Nacieron 356 en enero–marzo y 252 en octubre–diciembre. El patrón es descriptivo: la convocatoria no permite estimar por sí sola la probabilidad de éxito de los nacidos en cada mes.
- Por club de inscripción hay 163 convocados de la Premier League, 101 de la Bundesliga, 80 de La Liga, 77 de la Ligue 1 y 66 de la Serie A. Son 487 en total. Otros 760 jugaban en otras ligas; un jugador carece de club en la ficha extraída. La distribución por selección está disponible en la tabla y el gráfico interactivos.
- De 2018 a 2022 y 2026 aumenta el número absoluto (385, 417 y al menos 487), mientras baja la cuota (52,31 %, 50,18 % y 39,02–39,10 %). La conclusión sobre la dirección se mantiene con cualquier asignación del club desconocido. La ampliación coincide con este cambio; las tres ediciones no aíslan su causa.
- Prueba el selector de ronda con los Excel del grupo. Todas las rondas deben sumar 104 partidos y 308 goles; la final, un partido y un gol en MetLife. Abre también las pestañas de nacimientos y ligas. Revisa el estado de la consulta autenticada antes de entregar.
