# RescueLink 360 design

## System and data flow

```mermaid
flowchart LR
 B[Role portals in Next.js] -->|same origin REST and cookies| A[FastAPI]
 A -->|SQLAlchemy transactions| P[(PostgreSQL)]
 A -->|validated evidence| F[(Private filesystem)]
 P -->|queued media| W[Single worker thread]
 F --> W
 W --> V[OpenCV and ONNX Runtime]
 V -->|detections and job state| P
 V -->|annotated files| F
 P -->|notification revision| A
 A -->|WebSocket change signal| B
 B -->|refresh authorized state| A
 B -->|map tiles| O[OpenStreetMap]
 A -. optional directions .-> R[Authorized OSRM]
```

Static export serves the Next.js browser bundle through the same origin as FastAPI. Dynamic data comes from authenticated requests. No secrets are built into JavaScript. The PWA has a manifest, install icon and offline navigation message. Reporting always requires a live server. No offline queue or push notification delivery.

## Relational model

```mermaid
erDiagram
 roles ||--o{ users : authorizes
 roles ||--o{ departments : categorizes
 departments o|--o{ users : registers
 users ||--o{ sessions : holds
 users ||--o{ incidents : reports
 incidents ||--o{ media : includes
 media ||--o{ detections : produces
 incidents ||--o{ assignments : coordinates
 users ||--o{ assignments : receives
 users ||--o| vehicles : operates
 vehicles ||--|| availability : has
 vehicles ||--o{ locations : records
 users ||--o| hospitals : manages
 hospitals ||--o{ capabilities : offers
 users ||--o{ notifications : receives
 incidents o|--o{ notifications : triggers
 incidents ||--o{ messages : contains
 incidents ||--o{ timeline : records
 users o|--o{ audit : acts
```

One account represents one response vehicle or facility. Departments are registered with staff accounts. Staff verification is administrative. The design uses typed relational records with denormalized incident hazard and required-service arrays. Identity and resource constraints are in migrations/versions/initial.py. Use Alembic upgrades and a database backup before changing schema. No destructive downgrade is supplied.

## End-to-end sequence

```mermaid
sequenceDiagram
 participant C as Citizen
 participant A as API and database
 participant W as Worker
 participant O as Operator
 participant U as Response units
 participant H as Hospital
 C->>A: Report and attach evidence
 A-->>O: Queue revision
 W->>A: Claim file, save boxes and annotated artifact
 C->>A: Confirm or correct evidence
 O->>A: Review, confirm hazards and agency set
 O->>A: Allocate in one transaction
 A-->>U: Assignment notifications
 U->>A: Accept, dispatch, arrive, start rescue
 U->>A: Ambulance records pickup and requests facility
 A-->>H: Hold bed and send estimated minutes
 H->>A: Accept
 U->>A: Transport
 H->>A: Confirm receipt
 U->>A: Complete tasks
 O->>A: Resolve then close
 A-->>C: Refresh timeline
```

## Components and invariants

* auth.py owns registration, Argon2id passwords, 15-minute JWT access and rotating seven-day refresh cookies backed by revocable sessions. HTTP-only SameSite Strict cookies use Secure when ORIGIN is HTTPS. Use the exact configured origin. POSTs check Origin and request length. Per-process IP quotas guard login and writes. This assumes a trustworthy reverse proxy and one server process.
* dispatch.py uses incident row locks for state transitions. Read authorization is owner, control room or assigned non-rejected account. Citizen chat is restricted to owner and control room. Department notes and timeline entries are visible to incident participants. Never include personal medical details. Notifications are persisted by recipient. The browser sends WebSocket heartbeats around every 1.3 seconds. The server checks session validity, compares the recipient's last notification ID and sends a revision. Clients refetch scoped state plus a 30-second fallback. Coordinates travel by REST with WebSocket invalidation.
* API reference is generated at /docs and /openapi.json. POST /api/register, /login, /refresh and /logout under /api manage identity. GET /api/desk supplies role-scoped queues. POST /api/profile handles approval, facility, GPS and duty. POST /api/report creates an incident. GET and POST /api/incident/{id} provide details and validated commands. POST /api/upload/{id} takes multipart file. GET /api/media/{id}?processed=true returns a protected artifact. GET /api/route/{incident}/{uid} requests directions on demand.
* The hazard union selects police and ambulance for road crashes, police and fire for vehicle fires, all three for building fires, fire for smoke, ambulance for medical and police for Other. Add Medical when indicated by human reports. Other is a provisional choice requiring review. Fire, medical or multiple hazards give High priority, remaining types Standard. This is operational priority only. The operator can change required agencies with a recorded reason. Model detections inform manual review and never trigger automatic dispatch.
* Ranking filters capability, readiness, GPS freshness and active reservations. Simulated training coordinates bypass freshness. Haversine uses Earth radius 6371 km and sorts ascending. Optional preferred account moves to the front within its service. The allocator checks each required kind under a row lock with SKIP LOCKED and unique partial indexes on active tasks. A rejection excludes that unit from retries for the incident. An unavailable service stays outstanding until retry. Completion makes a unit eligible again if still on duty. Global status tracks the furthest stage reached. Task state remains separate. Resolution requires every required agency completed and no active offers. Exceptional closure requires recorded justification, cancels remaining tasks and restores held beds. Reception consumes a bed until facility staff update capacity. Non-transport ambulance work can end following rescue.
* Hospital ranking uses available registered facilities, positive bed count and straight-line distance from incident. Human ambulance staff compare displayed services and submit an ETA in minutes. No clinical matching or diagnosis. Capacity is manually entered. The request transaction decrements the bed count only if positive. Rejection restores it.
* vision.py performs top-left 640-square letterboxing, RGB normalization, ONNX inference, per-class score threshold 0.35 and NMS at IoU 0.45. Video is sampled at approximately 3 Hz, with boxes held between samples. Greedy same-class overlap above 0.25 links adjacent sampled detections. Track IDs are temporary. Timestamps use frame number divided by nominal FPS. Summary counts distinct positive samples, not people or events. MP4 output is silent H.264. Stored boxes are source pixel corners. The UI limits display to 500 samples. The worker claims jobs from PostgreSQL, recovers leases after 30 minutes and records failures for manual review.
* adapters.py defines a future agency gateway with idempotency, status and cancellation. No external dispatcher is connected. Any implementation needs an agreement, authenticated endpoint, least-privilege scoped data, durable outbox, retries and acknowledgement reconciliation before activation.

## Operations and limits

Keep this instance on loopback. Host filesystem access exposes training credentials and evidence. Restrict ACLs, encrypt storage, back up PostgreSQL and private media together and test restoration. OpenStreetMap sees tile requests and approximate viewport. Do not use confidential coordinates. Browser location sharing is voluntary and stops when disabled or the tab closes. Prior coordinates remain until retention. Running retention.py previews eligible closed incidents. With --apply it removes aged evidence, detections, messages, details, old coordinates and notifications plus expired sessions. Default RETENTION_DAYS is 30. Schedule only after approval. Incident coordinates, timelines and audit remain. No automatic legal hold, complete erasure or immutable logging.

Before external use, provision individual identities, MFA, verified institutions, tested identity recovery and revocation, secure key management, TLS proxy, atomic distributed quotas, isolated media decoding, malware scanning, private tile service, backup recovery, monitoring and jurisdiction-specific safeguards. For scale, separate inference processes, add durable leases and retry limits, shared encrypted object storage, connection pooling, spatial indexing, paginated history and Redis pub/sub or PostgreSQL LISTEN/NOTIFY to replace per-connection polling. Test load, failover, accessibility and model performance on representative independent evidence. No operational reliability or emergency-service certification is claimed.

## Presentation additions, revision 002

The Vercel static export rewrites /api requests through a temporary Cloudflare tunnel to a separate Windows process on loopback port 8372. The mobile deployment checks notification revisions every 1.8 seconds while active and refetches scoped records when they change. Browser throttling and network latency may delay delivery. Local sessions on 8360 use WebSocket revision signals. The role query parameter selects a cookie namespace. A server-side role check on login and authenticated identity checks on every protected endpoint enforce authorization. Super administrator registration remains disabled.

The optional training checkbox records the supplied categories and sends assignments immediately to available seeded simulation accounts. It bypasses operator confirmation for this drill only. The normal path requires human review. Browser receipts are distinct from assignment acceptance. A signed-in control room fetching the queue acknowledges receipt using the receipts table. The same transaction sets delivered_at for a receiving unit. Delivery does not mean a person has read the message.

The voice endpoint permits an incident owner or operator to ring an active assignee. A single server process holds short-lived SDP in memory. No audio recording is implemented. Ringing expires after 45 seconds, answered sessions after 15 minutes. Browser WebRTC uses direct ICE candidates without a TURN relay. Cross-network audio may fail. Call requests and answers are recorded separately from WebRTC connectivity. Portal users must keep the app open. No external phone or agency API is invoked.
