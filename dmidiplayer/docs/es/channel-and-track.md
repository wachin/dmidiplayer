# Canales y pistas MIDI: cuál es la diferencia

Esta guía aclara dos términos que se confunden con facilidad al hablar de
archivos MIDI. No son sinónimos: una **pista** y un **canal** pertenecen a
capas distintas del archivo y del reproductor.

## Resumen rápido

| Concepto | Qué es | Dónde se ve en dmidiplayer |
|---|---|---|
| **Pista** (*track*) | Un contenedor de eventos dentro del archivo MIDI. Puede incluir notas, nombre de pista, letras, marcas, cambios de tempo, etc. | El nombre de la pista aparece como referencia en la etiqueta del canal y en algunos ajustes de canción. |
| **Canal MIDI** | Uno de los 16 destinos numerados del 1 al 16. El sintetizador decide el instrumento, volumen, mute/solo y efectos según el canal. El canal 10 es el de percusión en General MIDI. | La ventana `View -> Channels` muestra una fila por cada canal usado. |

## Qué es una pista

El archivo MIDI está formado por una o varias pistas. Una pista es una lista de
eventos ordenados por tiempo. Por ejemplo, una pista puede contener:

- un nombre como `Melody`, `Vocal`, `Piano` o `Saxo`;
- notas de la melodía;
- eventos de letra (`lyric`) o texto (`text`);
- cambios de programa, volumen u otros controles.

Una pista **puede usar varios canales** y varias pistas **pueden usar el mismo
canal**. La pista es una organización del archivo; el canal es el destino de
salida MIDI.

## Qué es un canal

Un archivo MIDI tiene 16 canales MIDI, normalmente numerados del 1 al 16 (en
datos MIDI internos se numeran del 0 al 15). Cada canal tiene su propio estado:

- programa e instrumento;
- volumen (CC7) y otros controladores;
- mute, solo, bloqueo de programa y etiqueta en esta aplicación;
- notas que suenan en ese canal.

El canal 10 se usa tradicionalmente para percusión en General MIDI, pero los
demás canales no tienen un instrumento fijo. La melodía puede estar en el canal
1, 2, 4, 5 o cualquier otro. Los archivos MIDI GS y XG también pueden declarar
canales de percusión adicionales mediante SysEx; dmidiplayer lee esas
declaraciones y muestra todos esos canales como batería. La preferencia
`Percussion channel` aporta el valor General MIDI por omisión cuando el archivo
no declara ninguno.

## La relación en la práctica

Hay tres casos que conviene distinguir:

1. **Una pista en un canal**: es lo más sencillo. Bajar el volumen de ese canal
   afecta solo a esa pista.
2. **Varias pistas en el mismo canal**: comparten instrumento y volumen. Bajar
   el volumen del canal afecta a todas ellas. Para separar una pista de otra
   habría que editar o remapear el MIDI.
3. **Una pista con notas en varios canales**: la pista puede contener partes de
   varios instrumentos; el volumen se controla por canal, no por pista.

Las **letras y textos** son eventos de pista, no de canal. Por eso el selector
de pista de la ventana `View -> Lyrics` permite ver las letras de una pista o
de todas.

## Ejemplos de archivos reales

En la colección del proyecto se ven casos distintos:

- `Abre mis ojos.mid` tiene una pista `melody` en el canal 1 y otra
  `melody-2` en el canal 11. La percusión usa el canal 10.
- `Vivo Por Ella.mid` tiene `Melody 1` en el canal 4 y `Melody 2` en el
  canal 5.
- `Al estar ante ti.mid` tiene nombres de pista poco descriptivos; la melodía
  está en el canal 2.
- `Las Avispas.mid` usa una pista llamada `Flute` en el canal 2.
- `Our God-Chris_Tomlin.mid` tiene una pista `Vocal` que aparece en el canal 8
  de la ventana de canales.

Por eso no se debe asumir que “la voz” siempre sea el canal 1, ni que el nombre
de la pista determine automáticamente el canal.

## Cómo bajar el volumen de la voz o melodía

1. Abre el MIDI.
2. Entra en `View -> Channels`.
3. Localiza la fila del canal que corresponde a la voz o melodía. La columna
   `Label` muestra el nombre de la pista cuando el archivo lo proporciona; si no,
   muestra `Channel N`.
4. Mueve el deslizador **Volume** de esa fila. `100 %` es el nivel original;
   `0 %` silencia el canal. La columna **Activity** es solo un medidor de las
   notas que están sonando; no cambia el volumen.
5. La configuración se guarda para ese archivo y se vuelve a cargar cuando lo
   abres de nuevo, siempre que “Automatically load and save song settings” esté
   activado (lo está por defecto).

Si dos pistas comparten el mismo canal, no es posible bajar solo una de ellas
desde la ventana de canales sin modificar el archivo MIDI o cambiar su
asignación de canal.

## Cómo pedir un cambio sin ambigüedad

Es útil decir explícitamente si hablas de pista o de canal:

- “Baja el volumen del **canal 8**” → se aplica a todas las pistas que usen el
  canal 8.
- “Silencia la **pista Vocal**” → puede afectar a un canal completo o requerir
  separar esa pista del resto.
- “La melodía está en el **canal 4** de este archivo” → el programa puede usar
  ese canal como referencia, sin asumir que todos los archivos son iguales.

La ventana de canales etiqueta los canales con los nombres de pista disponibles
para orientarte, pero la etiqueta es solo un nombre editable: lo que suena y lo
que se controla es el **canal MIDI**.
