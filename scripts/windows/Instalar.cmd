@echo off
rem Doble clic para instalar. Pide permiso de administrador.
powershell -NoProfile -Command "Start-Process powershell -Verb RunAs -ArgumentList '-NoExit -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"'"
