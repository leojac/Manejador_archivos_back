@echo off
mode 110,45
title Apps 
:inicio
echo ------------------------------------------------------------------
echo    Menu
echo ------------------------------------------------------------------
echo  1.- Infomacion del equipo
echo  2.- Abrir el editor de archivos
echo  3.- App King
echo  4.- Rondines
echo  5.-
echo ------------------------------------------------------------------
set /p dato=cual opcion escogeras: 

if "%dato%"=="1" goto opcion_1
if "%dato%"=="2" goto opcion_2
if "%dato%"=="3" goto opcion_3

:opcion_2
start python -u "D:\Programacion\Personal\Pruebas\Manejador\App.py"
cls
goto inicio

:opcion_1
cls
echo ------------------------------------------------------------------
echo    Menu
echo ------------------------------------------------------------------
echo  1.- datos de IP
echo  2.- comprobara la integridad de todos los archivos del sistema protegidos, si encuentra un problema, intentara repararlo.
echo  3.- comprueba todos los archivos y si tienes danados
echo  4.- escanear la integridad de archivos especificos y reparar si estan corruptos.
echo  5.- verificar la integridad de archivos especificos, pero sin repararlo.
echo  6.- hacer reparaciones en un directorio de arranque sin conexión
echo  7.- reparar un directorio de Windows sin conexion.
echo  8.- Especificar una ruta para guardar un archivo de registro con los resultados del analisis.
echo  9.- Caracteristicas de disco
echo  cualquier otra tecla.- salir al primer menu
echo ------------------------------------------------------------------
set /p dato2=cual opcion escogeras: 
:: 2: SFC/SCANNOW, 3: SFC/VERIFYONLY, 4:SFC/SCANFILE:, 5: SFC/VERIFYFILE:, 6:SFC/OFFBOOTDIR, 7:SFC/OFFWINDIR, 8:SFC/OFFLOGFILE
if "%dato2%"=="1" goto opcion_1_1
if "%dato2%"=="2" goto opcion_2_1
if "%dato2%"=="3" goto opcion_3_1
if "%dato2%"=="4" goto opcion_4_1
if "%dato2%"=="6" goto opcion_5_1
if "%dato2%"=="7" goto opcion_7_1
if "%dato2%"=="8" goto opcion_8_1
if "%dato2%"=="9" goto opcion_9_1
pause
cls
goto inicio

:opcion_1_1
cls
ipconfig
pause
cls
goto opcion_1

:opcion_2_1
cls
SFC/SCANNOW
pause
cls
goto opcion_1

:opcion_9_1
cls
echo ------------------------------------------------------------------
echo    Menu
echo ------------------------------------------------------------------
echo  1.- Comprueba un disco y muestra un informe de su estado.
echo  2.- Muestra o configura las propiedades de partición de disco.
echo  3.- Muestra el estado y las propiedades actuales del controlador de dispositivo.
echo  4.- Muestra archivos compartidos abiertos por usuarios remotos como recurso compartido de archivos.
echo  5.- Recupera la información legible de un disco dañado o defectuoso.
echo  6.- Muestra o configura servicios (procesos en segundo plano).
echo  7.- Termina o interrumpe un proceso o aplicación que se está ejecutando.
echo ------------------------------------------------------------------
set /p dato2=cual opcion escogeras: 

pause
cls
goto opcion_1

:: salto de linea    echo. 

::HKDSK         Comprueba un disco y muestra un informe de su estado.
::DISKPART       Muestra o configura las propiedades de partición de disco.
::DRIVERQUERY    Muestra el estado y las propiedades actuales del controlador de dispositivo.
::OPENFILES      Muestra archivos compartidos abiertos por usuarios remotos como recurso compartido de archivos.
::RECOVER        Recupera la información legible de un disco dañado o defectuoso.
::SC             Muestra o configura servicios (procesos en segundo plano).
::TASKKILL       Termina o interrumpe un proceso o aplicación que se está ejecutando.

