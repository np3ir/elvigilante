# En la PC, solo Docker (etapa 3) · On the computer, Docker only (stage 3)

Estado: **aprobado por el dueño el 2026-12-26**.

*English summary: elvigilante will no longer have a native Windows or Linux install, nor a Mac one. On computers it runs only in
Docker; the desktop program's features move into its web page. The Android app is unchanged.*

## Intención

Un solo repositorio y una sola programación que mantener. No habrá instalación nativa en Windows, Linux ni Mac:
todo lo de escritorio pasa a Docker. La app de Android sigue igual.

## Objetivos

- Docker (Windows, Linux, Mac) es la única forma de usar elvigilante en una computadora.
- La página web hace lo que se usaba del programa de escritorio.
- Se puede guardar la música y los videos en carpetas distintas, incluidas carpetas compartidas en la red.
- Windows, Linux y Mac usan lo mismo: Docker, con `Iniciar.bat` o `iniciar.sh`.

## Fuera

- Instaladores, ventana propia, temas y tamaño de letra.
- La edición estéreo y "ver versiones sin descargar": más adelante, si se echan de menos.
- Las etapas 4 (monitoreo) y 5 (charts); irán también dentro de Docker.

## Opciones consideradas

| Opción | A favor | En contra |
|---|---|---|
| A. La página web funcionando sin Docker | una pantalla; no exige Docker | dos formas de instalar en la PC |
| B. Traer la ventana actual (Flet) | aspecto conocido | dos pantallas; unas 3,600 líneas hechas para tiddl |
| **C. Solo Docker (elegida por el dueño)** | una pantalla, una instalación | exige Docker Desktop; las carpetas hay que declararlas |

## Partes, en orden. Cada una termina con un release.

1. **Carpetas.** Segunda carpeta para videos (`VIDEO_DIR` → `/videos`; sin ella, los videos van a la de música).
   Carpetas compartidas de red como volumen CIFS; el usuario y la contraseña del recurso los escribe su dueño en
   un archivo local que no se sube. `Iniciar.bat` e `iniciar.sh` preguntan y escriben la configuración.
2. **La PC del dueño pasa a Docker.** Música en `\\Servidor\server\Music` (hoy `Z:`), videos en `K:\`. Se conservan
   su formato de nombres y su índice de la biblioteca. La instalación de Windows (`C:\OrpheusDl`) no se borra hasta
   que él diga que Docker le sirve.
3. **Funciones del programa de escritorio en la página:** qué hacer con una playlist (bajarla, sus álbumes o sus
   artistas), saltar recopilaciones y discos en vivo, formatos de carpetas por tipo y letras.
4. **Retirar la instalación nativa:** quitar de README, tutorial y guías los pasos de Windows, Linux y Mac, y
   `install.ps1` e `install_orpheus.sh`. Archivar `tiddl-elvigilante-gui` (no se borra).

## Riesgos

- Las unidades de red (`Z:`) no se pueden montar en Docker Desktop como carpeta normal; hay que usar CIFS. Si no
  funciona con ese servidor, la parte 2 se detiene y se decide con el dueño.
- Recorrer una biblioteca grande por la red desde Docker puede ser más lento que hoy. Se mide en la parte 2.
- Quien ya usa la instalación de Windows tendrá que pasar a Docker; el aviso va en el release.

## Decisiones de quien construye

- El código de la línea de órdenes sigue en el repo: la página lo usa por dentro. Quien quiera órdenes a mano usa
  `docker compose exec`.
- Todo lo publicado va en español e inglés.
