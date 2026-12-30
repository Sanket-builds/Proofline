@echo off
rem Builds the demo image and writes a folder you can copy to another laptop. Needs internet once.
cd /d "%~dp0\.."
if not exist data\processed\run.json (echo Build the data first: .venv\Scripts\python.exe -m pipeline.run & exit /b 1)
docker compose build || exit /b 1
if not exist demo-package mkdir demo-package
echo Writing the package. This takes a minute or two.
docker save proofline-demo:latest -o demo-package\proofline-demo.tar || exit /b 1
.venv\Scripts\python.exe -c "import gzip,shutil; shutil.copyfileobj(open(r'demo-package\proofline-demo.tar','rb'), gzip.open(r'demo-package\proofline-demo.tar.gz','wb',6), 1<<20)" || exit /b 1
del demo-package\proofline-demo.tar
docker image inspect -f "{{.Id}}" proofline-demo:latest > demo-package\image-id.txt || exit /b 1
copy /y docker-compose.yml demo-package\ >nul
copy /y scripts\start-demo.cmd demo-package\ >nul
copy /y docs\CASE_STUDIES.md demo-package\ >nul
copy /y docs\OFFLINE_DEMO.md demo-package\ >nul
copy /y docs\INVESTIGATION_UPGRADE.md demo-package\ >nul
echo Done: demo-package
