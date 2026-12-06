# Before / After Behaviour

## Comparison (H1 + M3)

| Aspect | Before | After |
|---|---|---|
| Cross-industry select | Allowed | Blocked at chip + result |
| Peer sector | Ignored | Same industry **or** peer_sector required |
| Years / bases | Shared intersection | Unchanged requirement; blockers listed |
| Metric | Hardcoded `revenue` | User-selected from allowlist |
| Small peer pool | Generic n warning | Registry peer-pool size + warn if n&lt;3 |
| Coverage | Not checked | Warn if &lt;2 companies have analysis PKR |

## Phase 14 evidence (H3)

| Aspect | Before | After |
|---|---|---|
| UI label | “unavailable” | “OIDs absent (historical)” when applicable |
| API | Boolean only | `observation_linkage` + corpus summary |
| Root cause | Unexplained in UI | Coverage + findings banner + derived JSON |
| Frozen CSV | Untouched | Still untouched |

## Observations (M2)

| Aspect | Before | After |
|---|---|---|
| Null analysis | Shown as “missing” | Distinguishes missing / comparative / observed-only / analysis PKR |
| Zero coercion | None | Still none |

## Mid Enterprise link (M1)

| Aspect | Before | After |
|---|---|---|
| URL | Hardcoded `http://localhost:3000/` | `FINSIGHT_ENTERPRISE_ORIGIN` or hidden |

## Flask start (M5)

| Aspect | Before | After |
|---|---|---|
| Busy port | Opaque / stale app risk | Explicit exit + `FINSIGHT_FLASK_PORT` guidance |
