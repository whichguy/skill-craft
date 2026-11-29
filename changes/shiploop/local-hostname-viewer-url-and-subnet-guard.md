---
bump: patch
---
Advertise the machine's short local hostname in ShipLoop viewer and Hub URLs (enabling Tailscale and local `/24` browser access from phones/LAN), enforce client source-network filtering (`127.0.0.0/8`, local `/24` subnets, and Tailscale `100.64.0.0/10` / `fd7a:115c:a1e0::/48` when present), and add `--bind` / `SHIPLOOP_VIEWER_BIND` for explicit bind control.
