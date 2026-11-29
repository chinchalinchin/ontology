#!/bin/bash
set -euo pipefail

exec > >(tee /var/log/mcp-bootstrap.log) 2>&1

export DEBIAN_FRONTEND=noninteractive

# 1. Install build dependencies (matching ontology Dockerfile) + Caddy for TLS
apt-get update
apt-get install -y --no-install-recommends \
  curl \
  ca-certificates \
  git \
  gcc \
  build-essential \
  libsdl2-dev \
  libsdl2-image-dev \
  libsdl2-ttf-dev \
  libsdl2-mixer-dev \
  graphviz \
  debian-keyring \
  debian-archive-keyring \
  apt-transport-https

curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | tee /etc/apt/sources.list.d/caddy-stable.list
apt-get update && apt-get install -y caddy
rm -rf /var/lib/apt/lists/*

# 2. Install uv and pre-install Python 3.14
curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="/usr/local/bin" sh
uv python install 3.14

# 3. Prepare workspace directory for Ontology repo deployment
mkdir -p /opt/ontology

# 4. Configure Caddy reverse proxy (443 -> 127.0.0.1:8000)
if [ -n "${mcp_domain}" ]; then
  cat <<EOF >/etc/caddy/Caddyfile
${mcp_domain} {
    reverse_proxy 127.0.0.1:8000 {
        flush_interval -1
    }
}
EOF
else
  cat <<EOF >/etc/caddy/Caddyfile
:443 {
    tls internal
    reverse_proxy 127.0.0.1:8000 {
        flush_interval -1
    }
}
EOF
fi

systemctl enable --now caddy

# 5. Create systemd unit for the Python MCP ASGI server
cat <<EOF >/etc/systemd/system/ontology-mcp.service
[Unit]
Description=Ontology MCP Streamable HTTP Server
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/ontology
Environment="PYTHONUNBUFFERED=1"
Environment="OAUTH_SECRET_ARN=${oauth_secret_arn}"
ExecStart=/usr/local/bin/uv run uvicorn prompts.mcp_server:app --host 127.0.0.1 --port 8000
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable ontology-mcp.service