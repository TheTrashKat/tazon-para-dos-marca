@echo off
rem Entrada de material desde Drive -> piezas pendientes de aprobacion en Publicaciones (:8790)
rem   entrada_material.bat            vigila la carpeta (Ctrl+C para detener)
rem   entrada_material.bat --estado   muestra el estado de cada carpeta
cd /d "%~dp0.."
python -I tools\entrada_material.py %*
