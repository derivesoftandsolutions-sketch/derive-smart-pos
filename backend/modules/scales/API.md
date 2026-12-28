# Scales API (mount at `api/scales/`)

`GET settings/` → `{allowed, enabled, mode, connection, profile, baud, data_bits, parity, stop_bits, flow, unit, poll_command, poll_ms, stable_ms, noise_g, min_g, pattern, pins}` (billing screen: `pos.use`)

`PATCH settings/` any of those keys except `allowed` (`settings.manage`). Errors: `BAD_VALUE`, `NEED_PATTERN` (custom type without a pattern), `FEATURE_LOCKED` (403).
