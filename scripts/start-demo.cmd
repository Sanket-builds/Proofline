@echo off
rem Starts the Proofline demo from the package folder. Needs Docker Desktop. Needs no internet.
cd /d "%~dp0"
docker info >nul 2>&1 || (echo Docker is not running. Open Docker Desktop, wait until it says it is running, then start this again. & pause & exit /b 1)
rem image-id.txt names the image in this package. If the laptop has another one, or none, load this one.
set "WANT="
set "HAVE="
if exist image-id.txt set /p WANT=<image-id.txt
for /f %%i in ('docker image inspect -f "{{.Id}}" proofline-demo:latest 2^>nul') do set "HAVE=%%i"
set "LOAD="
if not defined HAVE set LOAD=1
if defined WANT if not "%WANT%"=="%HAVE%" set LOAD=1
if defined LOAD (
  if not exist proofline-demo.tar.gz (echo proofline-demo.tar.gz is missing from this folder. & pause & exit /b 1)
  echo Loading the demo. This happens once for each new package and can take a few minutes.
  docker load -i proofline-demo.tar.gz || (pause & exit /b 1)
)
docker compose up -d --no-build --wait || (echo The demo did not start. If port 8766 is in use, close the other copy of Proofline and try again. & pause & exit /b 1)
echo Proofline is running at http://127.0.0.1:8766
if not "%1"=="/quiet" start "" http://127.0.0.1:8766
