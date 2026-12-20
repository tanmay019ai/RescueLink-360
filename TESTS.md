# Local verification record

Windows native install with SQLAlchemy and Alembic revision 001, PostgreSQL, FastAPI, Chrome and the production Next.js export. Checks use real test accounts and persist training activity. Run from the project root with the server idle and training units available. Use a disposable training database when repeating tests. Each successful transport consumes one training bed.

| Check | Observed result |
|---|---|
| Next production build, TypeScript and Python pip check | Passed. npm ls also listed optional transitive WASM packages as extraneous. |
| test_access.py | Denied admin self-registration, blocked pending staff, verified staff through admin, denied role escalation, recorded simulated GPS and availability, logout revoked access |
| test_reservations.py | Two concurrent reports competed for one ambulance. Exactly one active offer. Both drills closed. |
| test_flow.py with media | Registration, refresh, ownership denial, chat, bad upload refusal, evidence, duplicate allocation prevention, police rejection and reassignment, premature resolution refusal, hospital rejection and re-request, early reception refusal, transport, handover, resolution and closure passed. See incident 5. |
| browser_test.py | Independent citizen and operator Chrome contexts saw report delivery and synchronized review and closure. Latest run passed without JS errors. See incident 6. |
| test_media.py | All five original and annotated files available through authenticated APIs. See incidents 7–11. |
| Persistence | Earlier incidents survived an API restart. A database check after the media drills found 11 closed incidents, 12 assignment records, 18 media items, 211 detections and four chat messages. |
| Browser layout | Chrome showed no horizontal page overflow at 1366×850 for operator and 390×844 for citizen. Map rendered on desktop. |

## Observed media outputs

Counts are sampled frames containing a label. They are neither object totals nor accuracy scores. Each sample was uploaded to the server without a descriptive inference filename. Source links and modifications are in CREDITS.md.

| Sample | Result |
|---|---|
| Regular street traffic | Car 15, bus 20, truck 20. No fire or smoke labels. |
| Grey unsupported clip | No supported detections. |
| Crash-test aftermath image | Car and person labels. The person prediction appears spurious. No collision or injury inference. |
| Low-visibility vehicle fire | Person 20. Missed fire and smoke. Vehicle fire identification needs human evidence. |
| House fire | Fire 20, smoke 2, person 1. Building context supplied by the operator. |
| D-Fire reference montage | Fire, smoke and a spurious train prediction. |
| Original schematic videos | Generated road collision, building fire, vehicle fire, traffic and grey clips all processed. Misses and false positives included person predictions on drawings. These exercise codecs and workflow only. |

## Repeat locally

```bat
env\Scripts\python samples.py
env\Scripts\python test_access.py
env\Scripts\python test_reservations.py
env\Scripts\python test_flow.py private\fixtures\road_accident.mp4
env\Scripts\python browser_test.py
env\Scripts\python test_media.py
```

Browser test requires installed Google Chrome. test_media.py requires local files listed in CREDITS.md. Original third-party media are intentionally omitted from Git. test_flow.py also accepts additional filenames or no arguments.

## Outstanding validation

No representative accuracy benchmark, collision video model, medical assessment, independently validated vehicle/building context classifier, full live crash clip, actual GPS road exercise, OSRM instance, GPU benchmark, live government or hospital integration, push notifications, penetration test, load test, disaster recovery test or independent cloud backend. There is no background browser push when the app is closed. The two-browser UI test covers citizen and operator. Separate hosted checks also cover police, administrator and other roles. No training was run. This is a local training application and should not be relied on for real incidents.

## Upload and map regression checks

Run `env\Scripts\python test_upload_limits.py` for portrait encoding beyond two minutes, excessive duration, invalid input and size rejection. The short synthetic regression bypasses model inference to isolate the writer.

A separate isolated integration run used two supplied MP4s with real inference. Both were accepted, reached Ready, and returned decodable annotated downloads with all 548 and 2458 frames respectively. A Microsoft Edge check uploaded two generated clips to one report, verified four playback elements, checked the retry warning on invalid input and confirmed successful OpenStreetMap tile requests with the browser origin. No personal clips or credentials belong in the source repository.

## Hosted demonstration, revision 002

All seven role logins and scoped desk requests succeeded through the production Vercel URL. In one Edge browser with different role tabs, a citizen submitted a drill and a licensed traffic clip. The police and operator received the report. Police acceptance synchronized, the annotated player appeared, both WebRTC peers reached connected with browser-provided test microphone input and the operator closed the drill. The 390-pixel viewport showed no horizontal overflow. A fresh staff application failed login until the administrator selected Verify, after which it succeeded. This does not test physical phones, microphone quality, offline push, NAT traversal or public telephone calls.
