# Reference Product Audit — SeemaNetra

## Scope and evidence
Read-only review of https://www.seemanetra.site/ on 15 September 2026. The site identifies itself as a prototype; its own footer says feeds, detections, records, coordinates, and integrations are simulated. It is an inspiration source, not a source of real operational data or implementation claims.

## Product structure observed
- A role selector exposes BOP Operator, Control Room Operator, Sector Control Room, Battalion HQ, Response Team, Maintenance Team, System Administrator, Authorized Government Authority, and Auditor.
- Global shell: live health strip, dark/light theme, BOP dashboard switcher, navigation groups, and a Notifications entry with Alt+T shortcut.
- Core pages: command dashboard, system flow, BOP directory, live surveillance, border map, alerts/incidents, people, vehicles/ANPR, virtual fences, blind spots, AI analytics, evidence, blockchain/hash/audit, dispatch, communication, camera health, cybersecurity, configuration, and reports.

## Verified workflow
1. AI event is created with a risk score.
2. A critical alert is generated and the control room is notified.
3. Operator can acknowledge it, flag it as false positive, escalate it, or open an incident.
4. Incident is routed to response/dispatch.
5. Dispatch progresses through dispatched, acknowledged, en route, on site, action taken, and resolved states.
6. System and human actions appear in the immutable audit table.

## Verified alert data and controls
Alert records display: alert ID, BOP, event, risk score, severity, camera ID, subject/track identifier, time, status, and actions.

Supported actions displayed: Acknowledge, Open Incident, Escalate, False Positive. Severity filter values: All, Critical, Elevated, Monitor, Info.

## Verified operations data
- Camera health: camera/BOP status, online percentage, network link state, heartbeat, recording, AI, storage, and last-seen style health information.
- Evidence: incident, BOP, camera, media type, timestamp, SHA-256 hash, ledger/verification state, and verification action.
- Audit log: timestamp, actor, role, action, record, BOP, outcome.
- Response view: incident assignment, resource, unit/BOP, resource type, strength, ETA and status.
- Map: BOP markers, border/state filters, layer toggles for satellite, terrain, and fences/cameras.

## Role observations
| Reference role | Intended scope | Observed capabilities |
| --- | --- | --- |
| BOP Operator | Single BOP | local camera, detection, alert, evidence, response workflow |
| Control Room Operator | Broad operational scope | cross-border monitoring, alerts, incidents, response |
| Sector Control Room | Sector scope | map, alerts, intelligence, evidence, response, camera health, reports |
| Battalion HQ | Battalion scope | subordinate BOP monitoring, incident and response coordination, reports |
| Response Team | Assigned incidents | resource/dispatch status and progress |
| Maintenance Team | Equipment estate | diagnostics and camera/device health |
| System Administrator | Platform controls | users, roles, system and AI configuration |
| Authorized Government Authority | Evidence/governance | evidence, hash/ledger verification, audit, reports |
| Auditor | Read-only governance | audit records, evidence integrity, ledger checks |

## Important reference weaknesses to avoid in IBVAP
- The reference Sector Control Room and Battalion HQ dashboards visibly showed country-wide data despite their stated scope. IBVAP must enforce permitted frontier/state/BOP scope in backend queries and API authorization, not merely hide menu links.
- Its continually generated simulated alerts create an unrealistic flood. IBVAP must use confirmation windows, per-track cooldowns, deduplication, confidence thresholds, and a false-positive feedback loop.
- Blockchain labels are not proof of a real ledger. IBVAP should show hash verification and only describe external ledger integration after it exists.

## Direct implications for IBVAP
1. Keep the current four real project roles: Force HQ, Frontier HQ, State Command, BOP. Do not add the reference's extra roles unless the project requirements change.
2. Use the reference's action pattern in our existing alert/incident workflow: acknowledge, escalate, mark false positive, create/reopen/resolve incident, dispatch/update response, audit every change.
3. Add scoped notification routing: BOP -> State Command -> Frontier HQ -> Force HQ based on severity and escalation policy.
4. Make Force HQ read cross-frontier summaries; Frontier HQ read only its assigned states/BOPs; State Command only its BOPs; BOP only local devices/events.
5. Store evidence off-database in object/file storage with immutable metadata and SHA-256 hash in the database. Add retention rules.
6. Keep map markers, surveillance, and analytics backed by real authorised camera and incident records only.

## Build priorities after the role-page work
1. API-enforced area scope and permission matrix.
2. Alert lifecycle and false-positive feedback.
3. Evidence retention, hashes, and incident timeline.
4. Response/dispatch module suitable for the user's approved operating model.
5. Camera-health monitoring and offline/escalation rules.
6. Reports with filters and CSV export.
