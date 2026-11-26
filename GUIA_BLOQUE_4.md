# Mundial 2026 · Bloque 4

Ejecuta los comandos desde esta carpeta con Python 3.11 o 3.12. Instala las dependencias con `python -m pip install -r requirements_bloque4.txt`. Vuestro Excel de jugadores se llama `jugadoresWC26.xlsx`. También se reconoce `jugadoresWC2026.xlsx`. Puedes usar otro libro con `--archivo RUTA`.

## Fichas de jugadores

1. Define la variable de entorno `API_FOOTBALL_KEY` con la clave de tu cuenta. En PowerShell puedes usar `$env:API_FOOTBALL_KEY = Read-Host "Clave"`. En Bash usa `read -rs API_FOOTBALL_KEY` y después `export API_FOOTBALL_KEY`.
2. Ejecuta `python Bloque_4.py jugadores`. El script conserva las filas y columnas del libro original y exporta `resultados/jugadores_enriquecidos.xlsx`.
3. Comprueba `fecha_nacimiento`, `altura_jugador` (cm), `peso_jugador` (kg), `estado_ficha` y `datos_ausentes`. `nombre_consulta` e `id_api_resuelto` permiten auditar las coincidencias.

Consulta primero `/players` para el Mundial (liga 1, temporada 2026). Utiliza la paginación y los lotes por selección para recuperar varios perfiles por petición. Como apoyo se usa 2024. Escoge otra temporada disponible en tu cuenta con `--temporada-apoyo`. Para los pendientes, `/players/profiles` permite buscar por apellido. La selección y el nombre distinguen candidatos. Una copia del Excel puede incorporar una columna `id_api` con IDs revisados por el equipo para los casos ambiguos. El programa contrasta tanto el nombre como la selección y el club de las siete filas truncadas a «Mc» con una tabla de equivalencias basada en la convocatoria de la FIFA. [API-Football](https://www.api-football.com/documentation-v3) · [Lista FIFA](https://fdp.fifa.org/assetspublic/ce281/pdf/SquadLists-English.pdf)

El límite predeterminado es 95 llamadas nuevas por ejecución. La cuota restante comunicada por el servidor puede acortarla. Conserva `resultados/consultas.sqlite` para continuar otro día y comparte el Excel enriquecido dentro del equipo. Para comprobar los datos almacenados sin gastar cuota, ejecuta `python Bloque_4.py jugadores --limite 0`. Guarda las consultas nuevas desde la misma carpeta de trabajo.

## Distribución de nacimientos

Ejecuta `python Bloque_4.py nacimientos`. Abre `resultados/nacimientos.html` en el navegador y lee `resultados/conclusion_nacimientos.txt`. El gráfico conserva los doce meses, cuenta las fechas válidas y expresa los porcentajes sobre ese conjunto. La conclusión indica la cobertura sobre toda la plantilla y compara el primer y el último trimestre. Vuelve a ejecutar este comando al actualizar las fichas.

## Geolocalización de estadios

Ejecuta `python Bloque_4.py estadios` con `partidosWC26.xlsx`. También admite `--archivo` con un Excel de sedes que contenga la columna `estadio`. Si están disponibles, usa `ciudad_partido` y `pais_partido` para precisar la búsqueda. La salida `resultados/estadios.xlsx` incluye latitud, longitud, estado y un enlace al objeto cartográfico. Con el Excel de partidos del grupo se han verificado las 16 localizaciones.

Nominatim busca los nombres del Excel y devuelve el punto representativo del recinto. Se comprueban el nombre, el tipo de objeto y el país. La API de OpenStreetMap v0.6 recupera los nombres cartográficos por lotes de IDs. Extrae las sedes desde una sola máquina, en serie, y reutiliza el resultado. Para la búsqueda se usa un identificador de aplicación, caché y una pausa mínima de 1,1 s. `NOMINATIM_URL` permite configurar otra instancia. Datos © OpenStreetMap contributors, ODbL. [Política de uso](https://operations.osmfoundation.org/policies/nominatim/) · [API de búsqueda](https://nominatim.org/release-docs/latest/api/Search/) · [API v0.6](https://wiki.openstreetmap.org/wiki/API_v0.6) · [Atribución](https://www.openstreetmap.org/copyright)
