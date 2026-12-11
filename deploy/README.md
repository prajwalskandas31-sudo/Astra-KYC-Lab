# Deploying Astra Voice on the shared VPS

Server: `skanda@200.234.32.65`, code in `~/astra-voice-kyc`, public URL https://voice.astraconsultants.in
(DNS A record `voice` → 200.234.32.65 in Hostinger hPanel).

The host already runs Caddy (systemd, `/etc/caddy/Caddyfile`) for other sites on 80/443. Astra
only listens on `127.0.0.1:3005`; Caddy terminates HTTPS and proxies to it.

## Update the app

    # from the repo root on your laptop
    git archive --format=tar HEAD | ssh -i ~/.ssh/pradeep_deploy_v2 skanda@200.234.32.65 "mkdir -p ~/astra-voice-kyc && tar -x -C ~/astra-voice-kyc"
    ssh -i ~/.ssh/pradeep_deploy_v2 skanda@200.234.32.65 "cd ~/astra-voice-kyc && docker compose -p astra-voice-kyc -f docker-compose.yml -f deploy/docker-compose.server.yml up -d --build"

`.env` lives only on the server (`~/astra-voice-kyc/.env`, mode 600) and is never in git.

## One-time Caddy entry (needs sudo, run by the server owner)

    sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak-astra
    printf '\nvoice.astraconsultants.in {\n\tencode gzip\n\treverse_proxy 127.0.0.1:3005\n}\n' | sudo tee -a /etc/caddy/Caddyfile >/dev/null
    sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy

If validation fails, restore with `sudo cp /etc/caddy/Caddyfile.bak-astra /etc/caddy/Caddyfile`; the
running Caddy is untouched until the reload.
