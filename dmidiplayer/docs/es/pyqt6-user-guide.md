# Guía de usuario de dmidiplayer PyQt6

Esta guía explica la interfaz actual de PyQt6 en lenguaje claro. Sirve para
entender para qué funciona cada control visible en la versión Python tal como
existe hoy.

## Ventana principal

La ventana principal está dividida en dos paneles:

- Reproductor a la izquierda: título de la canción, deslizador de posición,
  tiempo transcurrido/total, `Loop`, `Volume` y las opciones de reproducción
  (`Pitch`, `Drums`, `Tempo`, `Jump bar` y rango de bucle), todas visibles por
  omisión.
- `Playlist` a la derecha: los archivos MIDI en cola.

La barra de herramientas superior es el transporte principal: `Open`,
`Previous`, `Play`, `Pause`, `Stop` y `Next`. La superficie del reproductor
evita duplicar el transporte y el destino MIDI; el panel de ritmo, la salida
MIDI, la navegación por compases y la personalización de la barra siguen en
sus menús.

Si todavía no hay un archivo cargado, la ventana inicia vacía y espera a que
abras un archivo MIDI o una lista `.lst`.

## Menú File

- `Open`: abre uno o más archivos MIDI o una lista de reproducción `.lst`.
- `Open Playlist`: abre directamente un archivo de lista de reproducción.
- `Open Example Playlist`: carga la lista de ejemplo incluida en el repositorio.
- `Play List...`: abre la ventana dedicada para administrar la lista.
- `Open Recent`: vuelve a abrir un archivo MIDI usado recientemente.
- `Save Playlist`: guarda la lista actual en el archivo `.lst` actual.
- `Save Playlist As`: guarda la lista actual en un nuevo archivo `.lst`.
- `Move Up`: mueve la fila seleccionada una posición hacia arriba.
- `Move Down`: mueve la fila seleccionada una posición hacia abajo.
- `Sort Playlist`: ordena la lista alfabéticamente por nombre de archivo.
- `Remove Selected`: elimina la fila seleccionada.
- `Clear Playlist`: elimina todas las filas y descarga la canción actual.
- `Exit`: cierra la aplicación.

## Menú Playback

- `Previous`: carga la entrada anterior de la lista.
- `Play`: inicia la reproducción desde la posición actual.
- `Pause`: pausa la reproducción y conserva la posición.
- `Stop`: detiene la reproducción y vuelve al inicio.
- `Next`: carga la siguiente entrada de la lista.
- `Bar -`: salta al comienzo del compás anterior.
- `Bar +`: salta al comienzo del compás siguiente.
- `Go`: salta al compás indicado en el control `Jump bar`.
- `Repeat Playlist`: al llegar a la última canción, continúa desde la primera.
- `Shuffle Playlist`: elige la siguiente canción al azar en vez de seguir el
  orden normal.
- `Auto-Play On Load`: inicia la reproducción automáticamente al cargar un
  archivo. Está activado por defecto y puede desactivarse desde Preferencias.
- `Playlist Auto-Advance`: continúa automáticamente con la siguiente entrada
  cuando termina una canción.

## Menú View

- `Channels`: abre la ventana de canales, actividad y volumen.
- `Piano Player`: abre los teclados de Piano Player.
- `Lyrics`: abre la ventana de texto y letras de la canción actual.
- `Rhythm`: muestra u oculta el panel opcional de ritmo (oculto por omisión).
- `Toolbar`: muestra u oculta la barra de herramientas.
- `Reset Window Size`: restaura el tamaño compacto de la ventana (`Ctrl+0`).
- `Status bar`: muestra u oculta la barra de estado.

El menú `Window` ya no existe: las ventanas auxiliares están en `View`, y la
lista de reproducción en `File -> Play List...`.

## Menú Tools

- `Preferences`: abre el cuadro de preferencias actual.
- `Refresh MIDI Destinations`: vuelve a buscar las salidas MIDI disponibles.
- `Connect MIDI Destination`: conecta el destino MIDI seleccionado.
- `Connections...`: elige el driver y el destino de salida MIDI.
- `Use QSynth (ALSA)`: cambia al driver ALSA y conecta a la entrada de
  QSynth/FluidSynth en ejecución.
- `Disconnect MIDI Destinations`: desconecta todos los destinos MIDI activos.

## Menú Help

- `Help Contents`: abre el índice general de ayuda local.
- `User Guide`: abre esta guía.
- `About`: muestra créditos del proyecto, enlaces clicables para los autores,
  información de licencia y las tecnologías principales usadas en el port a
  Python/PyQt6.

## Barra de herramientas

La barra de herramientas expone las acciones principales de uso diario:

- `Open`
- `Previous`
- `Play`
- `Pause`
- `Stop`
- `Next`

Es la forma más rápida de navegar y controlar la reproducción una vez que ya
hay archivos cargados.

## Área de lista

La `Playlist` de la derecha es la lista de reproducción actual. El divisor
entre el reproductor y la lista recuerda el ancho de ambos paneles.

- Un clic selecciona una fila.
- Doble clic carga esa canción.
- Arrastra una fila a otra posición para reordenar la lista. La fila
  seleccionada sigue al archivo arrastrado y la canción cargada no se
  interrumpe.
- Abrir varios archivos MIDI crea una lista temporal automáticamente.
- Abrir una lista `.lst` carga esa lista guardada.
- Por omisión no se duplican filas. Si abres un archivo que ya estaba en la
  lista, se reutiliza la fila existente.

`File -> Play List...` abre una ventana separada que refleja las mismas
canciones y la misma selección de la ventana principal. Desde allí puedes
añadir archivos, arrastrar entradas para reordenarlas, moverlas hacia arriba o
abajo, aleatorizar el orden, eliminar entradas, vaciar la lista y abrir o
guardar archivos `.lst`. Los cambios de orden hechos en una lista se reflejan
en la otra.

Si el título de la ventana muestra un `*` antes del nombre de la lista, eso
indica que hay cambios sin guardar.

## Información de la canción

El título grande de la parte superior del reproductor muestra la canción
cargada. Los detalles técnicos y los metadatos MIDI completos siguen
disponibles en el tooltip; la ventana normal ya no repite formato, número de
pistas, ticks y duración en una segunda línea.

## Deslizador de posición y línea de tiempo

El deslizador horizontal muestra la posición actual. Arrástralo para buscar.

La línea de tiempo muestra:

- tiempo actual, por ejemplo `00:12`
- duración total, por ejemplo `04:29`

La información detallada de BPM y compases está en el panel opcional de ritmo.

## Controles principales de reproducción

La barra de herramientas contiene `Previous`, `Next`, `Play`, `Pause` y
`Stop`. Debajo, el reproductor muestra `Loop`, el deslizador de `Volume`
general y las opciones de reproducción:

- `Previous` / `Next`: cambian de entrada en la lista.
- `Play` / `Pause` / `Stop`: controlan la reproducción.
- `Loop`: repite el rango de bucle actual. Por omisión, toda la canción.
- `Volume`: volumen maestro de `0%` a `200%`.

## Opciones de reproducción

Las siguientes opciones están visibles debajo de los controles rápidos:

- `Pitch`: transpone entre `-12` y `+12` semitonos, con botón de reinicio.
- `Drums`: elige el canal MIDI tratado como percusión y no transpuesto.
- `Tempo`: escala la velocidad entre `50%` y `200%`, con reinicio.
- `Jump bar` y `Go`: saltan a un compás concreto.
- `Loop start` / `Loop end`: primer y último compás del rango de bucle.

`Bar -` y `Bar +` siguen disponibles en el menú `Playback`.

## Panel de ritmo

El panel de ritmo está oculto por omisión para mantener compacta la ventana.
Actívalo desde `View -> Rhythm` si quieres ver información musical en vivo:

- compás activo, por ejemplo `4/4`
- número de compás actual
- número de pulso actual
- BPM actual
- una tira de pulsos donde el pulso activo queda resaltado

## Ventana de canales

La ventana `Channels` se abre desde el menú `View`. Muestra una fila por cada
canal MIDI usado por la canción cargada.

Cada fila incluye actualmente:

- `Channel`: el número de canal MIDI
- `Label`: una etiqueta de texto editable en línea para ese canal
- `Mute`: silencia ese canal durante la reproducción
- `Solo`: mantiene ese canal a nivel completo mientras reduce los otros según
  la preferencia actual de reducción de solo
- `Level`: una zona compacta que combina actividad en vivo y deslizador de volumen
- `Program`: envía un cambio de programa para ese canal y reemplaza los cambios
  de programa posteriores que vengan desde el archivo. El selector ahora muestra
  nombres de instrumentos General MIDI en lugar de solo números
- `Lock`: ignora los cambios de programa posteriores que vengan desde el archivo
  mientras la reproducción está en marcha

Este sigue siendo un tramo temprano del port de la vista de canales, así que
todavía faltan comportamientos de canal más avanzados.

## Ventana Piano Player

La ventana `Piano Player` se abre desde el menú `View`.

Esta ventana muestra un teclado de piano por cada canal MIDI (0-15) que
realmente se usa en el archivo cargado. Esto coincide con el comportamiento
del dmidiplayer C++ original: varias pistas que comparten el mismo canal se
fusionan en una sola fila, por lo que el número total de filas nunca supera
16.

Los canales se reparten en pestañas con un máximo de 8 canales por pestaña:

- la primera pestaña se abre por defecto
- los canales 1-8 aparecen en la primera pestaña
- los canales 9-16 aparecen en la segunda pestaña cuando hace falta

Cada fila visible muestra una etiqueta de canal y un teclado. Durante la
reproducción, la actividad de notas se refleja en los teclados de sus
correspondientes canales MIDI. Las notas muy cortas, como los golpes de batería
de un solo tick, permanecen resaltadas brevemente para que se alcancen a ver.

Los archivos GS y XG pueden declarar más de un canal de ritmo. dmidiplayer lee
esas declaraciones en el MIDI y etiqueta todos los canales de percusión
declarados como batería; los archivos General MIDI normales siguen usando el
canal 10 por omisión.

Cada fila también tiene una casilla `Show` para ocultar o mostrar el teclado
de ese canal sin perder el encabezado. La ventana incluye botones `Show All`
y `Hide All` para cambiar rápidamente la visibilidad de todos los canales
mostrados.

La ventana también incluye un botón `Fullscreen`. Puedes usar `Esc` para salir
rápidamente del modo de pantalla completa.

El rango del teclado utiliza un comportamiento global de la canción: el rango
de notas cubre las notas más bajas y más altas de todo el archivo, aplicado
idénticamente a cada teclado mostrado.

Usa el selector `Range` para cambiar entre `Used octaves` (que expande la
visualización a octavas completas para una lectura más cómoda) y `Fixed
88 keys` (distribución de piano estándar).
pista y `Used octaves`, que amplia la vista a octavas completas para una
lectura mas comoda.

Usa el selector `Labels` para elegir como aparecen los nombres de las notas en
las teclas: `Never`, `Minimal`, `When active` o `Always`.

Usa el selector `Octaves` para elegir la convencion de numeracion de octavas
para esas etiquetas. Las opciones actuales son `Scientific` y `Yamaha`.

Usa el selector `Colors` para mantener la paleta azul actual o cambiar a
`By channel`, que da a cada teclado de pista una familia de color basada en su
canal.

El widget de teclado ahora incluye teclas negras dentro de ese rango reducido,
de modo que la vista de pista se parece mas a un teclado de piano real.

Las notas activas tambien se tiñen segun la velocidad, para que durante la
reproduccion sea un poco mas facil distinguir golpes suaves y fuertes.

Tambien puedes tocar notas directamente desde los teclados:
- haz clic sobre las teclas con el raton
- usa la fila inferior del teclado QWERTY (`Z`, `S`, `X`, `D`, etc.) cuando el teclado tenga el foco

## Ventana de letras

La ventana `Lyrics and Texts` se abre desde el menú `View`. Muestra eventos de texto MIDI
relacionados con la canción cargada.

El filtro superior permite cambiar entre:

- `All tracks`
- `Track 1`, `Track 2` y así sucesivamente para las pistas que contienen texto
- `All`
- `Lyrics`
- `Text`
- `Marker`
- `Cue Point`
- `Other`

Cuando un archivo tiene texto en varias pistas, la ventana empieza
automaticamente en la pista que contiene eventos de letra cuando existe una. Si
el archivo tiene texto pero no una pista de letras dedicada, entonces usa como
respaldo la pista con mas eventos de texto. Si vuelves a `All tracks`, veras el
numero de pista delante de cada linea para distinguir el origen.

La fila superior también incluye:

- `Encoding`: controla como se decodifica en la ventana el texto MIDI
  incrustado. `Auto` usa la deteccion integrada, mientras que `UTF-8`,
  `Latin-1` y `CP1252` te permiten forzar manualmente la visualizacion.
- boton de menu: abre acciones para `Copy to Clipboard`, `Save to File...`,
  `Print...`, `Fullscreen` y `Font...`

`Save` guarda en un archivo el texto filtrado actual. Cuando esta seleccionado
`Auto`, el archivo se guarda como `UTF-8`; en los demas casos se usa la
codificacion elegida.

`Print` envia el texto filtrado actual a una impresora mediante el cuadro de
impresion estandar de Qt.

`Copy` lleva al portapapeles el texto filtrado actual. `Font` elige una fuente
mas comoda para el panel de letras. `Fullscreen` amplia la ventana de letras
durante el ensayo o el canto, y `Esc` vuelve a la ventana normal.

Durante la reproduccion, las lineas visibles se resaltan por estado: las lineas
anteriores se atenúan, la linea actual se enfatiza y las siguientes quedan
faciles de distinguir.

## Destino MIDI

La salida MIDI se configura desde el menú `Tools`, no desde una fila permanente
del reproductor:

- `Connections...`: elige el driver y el destino de salida.
- `Use QSynth (ALSA)`: cambia a ALSA y conecta con QSynth/FluidSynth.
- `Refresh MIDI Destinations`: vuelve a buscar puertos.
- `Connect MIDI Destination` / `Disconnect MIDI Destinations`: gestionan la
  conexión seleccionada.

Recuerda que un reproductor MIDI envía eventos MIDI, no audio. Todavía hace
falta un sintetizador software o hardware conectado para escuchar sonido.

## Vista de teclado

La ventana principal no muestra un teclado virtual. La actividad de notas está
disponible en `View -> Channels` (barras de nivel) y `View -> Piano Player`
(teclados por canal).

## Barra de estado

La barra de estado informa lo que hace la aplicación, por ejemplo:

- `Loading ...`
- `Ready: ...`
- `Playing`
- `Paused`
- `Stopped`
- `End of sequence`
- errores MIDI o de carga de archivos

## Diálogo de preferencias

La pestaña `General` actual incluye:

- `Percussion channel`: el canal tratado como batería.
- `Solo volume reduction`: ajuste reservado para el próximo comportamiento de
  solo por canal.
- `Auto-play after loading a file`
- `Auto-advance to the next playlist item`
- `Automatically load and save song settings`
- `Force dark mode`
- `Use internal icon theme`
- `Qt Widgets style`
- `Send GM reset before playback`

Desde el menú `File`, el port actual también incluye `Song Settings -> Load`
y `Song Settings -> Save`. Esto guarda un archivo `.cfg` en
`$HOME/.dmidiplayer` usando el nombre del archivo MIDI cargado más `.cfg`.

La pestaña `Lyrics` actual incluye:

- `Font`
- `Font size`
- `Future text color`
- `Past text color`

La pestaña `Player Piano` actual incluye:

- `Highlight colors`: `Single color` o `By channel`
- `Single highlight color`
- `Use note velocity for highlight strength`
- `Note names`: `Never`, `Minimal`, `When active` o `Always`
- `Note-name font`
- `Note-name size`
- `Octave designation`: `Scientific` o `Yamaha`

- `Restore Defaults`: devuelve las opciones visibles a sus valores por defecto.

## Atajos útiles

- `Ctrl+O`: abrir
- `Space`: reproducir
- `P`: pausar
- `Esc`: detener
- `Ctrl+Left`: canción anterior
- `Ctrl+Right`: canción siguiente
- `Alt+Left`: compás anterior
- `Alt+Right`: compás siguiente
- `Alt+Up`: mover la fila seleccionada hacia arriba
- `Alt+Down`: mover la fila seleccionada hacia abajo
- `Ctrl+J`: saltar al compás elegido

## Barra de herramientas

El port actual permite:

- mostrar u ocultar la barra desde `View`
- mover la barra usando el comportamiento estándar de Qt
- abrir `Customize Toolbar` desde `View` para decidir qué acciones aparecen
- elegir estilos de botones desde `View -> Toolbar Buttons`:
  - `Icon Only`
  - `Text Only`
  - `Text Beside Icon`
  - `Text Under Icon`
  - `Follow Qt Style`

El diálogo `Customize Toolbar` actual ofrece:

- `Available Actions`
- `Selected Actions`
- `Add`
- `Remove`
- `Move Up`
- `Move Down`

## Canales y pistas

Una pista es un contenedor de eventos del archivo; un canal es uno de los 16
destinos MIDI. Varias pistas pueden compartir un canal y una pista puede usar
varios canales. Para una explicación completa, ejemplos y cómo pedir cambios sin
confusión, consulta:

- [Canales y pistas MIDI](channel-and-track.md)

## Ajustes por canción y ajustes por defecto

La aplicación guarda automáticamente, por archivo MIDI, el volumen de cada
canal, mute, solo, programa bloqueado, etiquetas, transposición, tempo, volumen
general y codificación de letras. Los ajustes se cargan al volver a abrir el
mismo archivo.

La persistencia usa una base SQLite llamada `song-settings.sqlite3` dentro de
`~/.dmidiplayer`; conserva además los `.cfg` del port para compatibilidad. Los
`.cfg` del reproductor C++ (`[Global]` / `[MIDI Channel …]`) se importan a la
base la primera vez y se dejan intactos en disco.
El historial de archivos abiertos también se guarda en esa base.
La opción `Automatically load and save song settings` está activada por defecto.
Si deseas abrir un archivo sin recuperar sus ajustes, puedes desactivarla
temporalmente en Preferencias.
