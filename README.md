# RescueLink 360

**Intelligent Emergency Detection and Integrated Multi-Agency Response System**
Tanmay Srivastav · Galgotias University · B.Tech CSE (AI & ML)

Separate evidence channels, delayed identification and uncoordinated resource decisions can slow a response. This project centralizes reporting, visual evidence, human classification, internal dispatch and handover for registered training teams.

**Use only for training with fictional incidents and consenting test users.** No government agency is connected. This app cannot place an emergency call or guarantee a response. Capacity is manually entered by training accounts. Never enter patient identities or confidential location data.

## Local use on Windows

The prepared installation runs at [RescueLink 360](http://127.0.0.1:8360/) with [API docs](http://127.0.0.1:8360/docs). Use exactly this IP and port. The API checks the browser origin. Next.js builds the frontend and FastAPI serves its compiled files and live API together.

1. Open private/accounts.txt locally. Each line contains a username and a randomly generated password. Start with operator to review the history. Use a separate browser **profile** or another browser for each simultaneous role. Tabs share cookies.
2. For future launches use run.bat. If the site already responds, leave it running. For a fresh checkout on x64 Windows install Python 3.12 with py launcher, Node 22 and curl, then run setup.bat once before run.bat. Setup needs Internet and creates local dependencies, model files, database and training accounts. Avoid long Windows paths. Keep private/ backed up securely. Never commit it.
3. For a foreground launch stop the server using Ctrl+C. For the prepared hidden launch use stop.bat. Stop the app and PostgreSQL before reinstalling dependencies. To stop PostgreSQL alone use `env\Scripts\python local.py stop`. PostgreSQL listens only on 127.0.0.1 port 55439. Reopening run.bat applies pending migrations and preserves data.
4. Rebuild edited frontend code with `npm run build`. Restart the API after Python changes. Use `env\Scripts\python vision.py` to fetch missing models and verify checksums. If a distributor changes a binary the checksum check fails. Investigate before replacing a pin.

## Run a coordinated exercise

* In Profile, the seeded police, police2, ambulance and fire accounts have on-duty simulated positions near 28.458, 77.502. Hospital has a training capacity and an Emergency capability. Update capacity after a handover. New staff register a department and need admin verification in Profile. A responder needs a position and on-duty status. The simulation button records a labeled step. Live GPS requires opt-in and a supported browser. Stop sharing in Profile. Live fixes older than three minutes are ineligible for dispatch. Test and live locations can coexist in this training database.
* As citizen, report a road accident plus vehicle fire. Enter the exercise coordinates above, attach JPEG, PNG or MP4, then review evidence and send a correction or confirmation. The camera input is available under evidence on supported mobile browsers. Select one or more files up to 256 MiB each. Photos support up to 20 MP. MP4 clips support up to 10 minutes and 4096 × 2160 pixels or portrait equivalent. Use H.264 for browser compatibility. The worker retains originals and scales the longer side to at most 1280 pixels for annotated video. Video detection boxes use annotated-frame coordinates. The intake and upload are separate requests. An upload failure leaves the report available for retry.
* As operator, select the report, start review and confirm hazards. Check recommended agencies or record an override reason. Allocate all outstanding tasks. Police may reject to test reassignment to police2. If no alternative is available, enable a suitable unit and retry allocation.
* In each assigned portal accept, dispatch, arrive and start rescue. Enter site or rescue actions. Police and fire complete tasks. Ambulance records pickup, chooses a capable registered hospital and enters ETA. Hospital accepts, ambulance starts Patient Transport, hospital confirms reception and ambulance completes handover. The operator resolves and closes. Use justified exceptional closure for false reports.
* Queue, Alerts and Profile are role scoped. The alert history shows the last 60 records. Evidence, decisions, notes, chat and timeline remain accessible according to incident permissions. See [design and diagrams](DESIGN.md), [test record](TESTS.md) and [model and media credits](CREDITS.md).

## Environment and deployment

The observed laptop had 7.42 GiB usable RAM, about 660 MiB free at inspection, a GTX 1650 with 4096 MiB VRAM, Python 3.12 and 3.14, Node 22.20 and Git. Docker and standalone PostgreSQL were absent. The native setup uses the npm Windows PostgreSQL distribution pinned in package-lock.json (19 beta package), a single API process, one worker, two ONNX threads and CPU inference. A runtime exposing CUDA or DirectML is preferred if installed in a compatible environment. GPU execution was not tested. Keep the CPU environment intact when experimenting.

The Dockerfile and compose.yaml are an untested alternative for an isolated training host. Use a fresh directory, set DB_PASSWORD and JWT_KEY to distinct long random hex secrets in a private .env file, then run `docker compose up --build -d`. The stack uses PostgreSQL 17 with a separate volume, never the Windows data directory. Read generated training credentials locally with `docker compose exec app cat private/accounts.txt`. The default binding is loopback. Stop with `docker compose down` to preserve volumes. Do not use the native app and Compose on the same port simultaneously.

The container requires a persistent writable /app/private volume and PostgreSQL. The application uses DATABASE_URL in postgresql+psycopg:// form, JWT_KEY and exact ORIGIN. Optional OSRM_URL must identify an authorized routing server. A private tile service is recommended for sensitive contexts. Deploy behind an HTTPS reverse proxy with WebSocket upgrade support for /live, upload limits, timeouts and trusted forwarded headers. Public use requires replacing the training bootstrap and addressing [security and operations](DESIGN.md). A Vercel-only deployment cannot run this long-lived worker and WebSocket service. Splitting origins requires an authenticated gateway and corresponding cookie and socket configuration. No hosted backend, cloud database, Vercel deployment or real agency endpoint was provisioned.

## Academic context

A related [2023 software problem list archived by TCET, row 130](https://www.tcetmumbai.in/SIH/2023/Software%20Problem%20Statements.pdf#page=12) lists Ministry of Home Affairs SIH1440 concerning rescue-agency registration and location sharing during disasters. The official SIH archive could not be verified directly. Treat this as a related secondary reference only. The broader AI, response and hospital workflow is the project scope. Do not present it as the official SIH1440 specification.
