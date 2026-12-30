# Run the demo offline on another laptop

The package is one folder with the app, the website and the processed data. It needs Docker Desktop, and no internet once Docker is installed.

## Do this days before the event
On the demo laptop, while it is online:
1. Install Docker Desktop from <https://www.docker.com/products/docker-desktop/> and restart if asked. It needs an administrator and Windows virtualisation switched on. **This is the step most likely to go wrong, so do it early.**
2. Open Docker Desktop once and wait until it says it is running.
3. Copy the `demo-package` folder onto the laptop's own drive. Don't run it from the USB stick.
4. Double-click `start-demo.cmd`. The first start loads the demo and can take a few minutes. Your browser opens when it is ready.
5. **Turn Wi-Fi off, restart the laptop and do step 4 again.** This is the real test.
6. Complete the [17 Offices investigation walkthrough](INVESTIGATION_UPGRADE.md), including synthetic uploads, confirmed BOQ matches, RTI correction/reversal and export. Also walk through [CASE_STUDIES.md](CASE_STUDIES.md).

**Replacing an older package:** copy the new folder over and start it. It notices that the laptop has an older version and loads the new one. Saved cases stay.

## On the day
1. Open Docker Desktop and wait until it says it is running.
2. Double-click `start-demo.cmd`, or open <http://127.0.0.1:8766> if it is already running.
3. Close PowerPoint, spare browser windows and anything else heavy if the laptop has 16 GB of memory or less.

Links to outside websites, such as the source datasets and the RTI rules, do not open offline. Everything else works. The developer page `/docs` also needs internet.

## If something goes wrong
| What you see | Do this |
|---|---|
| "Docker is not running" | Open Docker Desktop and wait. The first start after a restart can take a minute or two |
| "The demo did not start" | Another copy may be using port 8766. Close it, or restart the laptop |
| The page does not open | Go to <http://127.0.0.1:8766>, not `https` |
| Docker will not start at all | Use the plan B laptop: the one Proofline was built on runs it without Docker. See the [README](../README.md) |

## Commands
Run these in the `demo-package` folder.

```powershell
docker compose stop
```
stops the demo and keeps saved cases and uploaded documents in the persistent `/cases` volume.

```powershell
docker compose cp app:/cases/cases.sqlite .\cases-backup.sqlite
```
copies the saved cases out. The package keeps its own cases. It does not include the ones on your laptop.

```powershell
docker compose down
```
removes the container and keeps saved cases. Adding `--volumes` deletes the saved cases too.

## Make the package again
Do this after any change to the code or data. It needs Docker, and internet for the first build.

```powershell
.\scripts\package-demo.cmd
```

**Do not put the image or the package online.** The data files inside hold the real names of individual contractors. Carry it by USB stick or a private drive.

## How it is locked down
The demo answers only on the laptop itself, not on the network. It runs as an ordinary user with a read-only file system, no extra rights and at most 1 GB of memory. Only the saved-cases volume can be written.
