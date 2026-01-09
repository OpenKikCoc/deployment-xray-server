#!/bin/sh

# Load environment variables
if [ -f .env ]; then
  export $(cat .env | grep -v '#' | xargs)
else
  echo "Error: .env file not found. Please copy env.example to .env and configure it first."
  exit 1
fi

if [ -z "$DOMAIN" ] || [ -z "$UUID" ]; then
  echo "Error: DOMAIN or UUID is missing in .env"
  exit 1
fi

# Function to print section headers
print_header() {
  echo ""
  echo "============================================================"
  echo "   $1"
  echo "============================================================"
}

# 1. VLESS URL (Shadowrocket, V2RayN, v2rayNG, Qv2ray)
VLESS_URL="vless://${UUID}@${DOMAIN}:443?encryption=none&security=tls&type=tcp&sni=${DOMAIN}#${DOMAIN}"
VLESS_URL_COMPAT="vless://${UUID}@${DOMAIN}:443?security=tls&type=tcp&sni=${DOMAIN}#${DOMAIN}_Compat"

print_header "🚀 Universal VLESS Link (Shadowrocket / v2rayNG)"
echo ""
echo "Standard Link:"
echo "$VLESS_URL"
echo ""
echo "Compatibility Link (Try this if above fails):"
echo "$VLESS_URL_COMPAT"
echo ""

# Mode selection (default to GFW/Overseas mode if not set)
MODE="${MODE:-GFW}"

# ... (print helpers) ...

# 2. Stash / Clash YAML
print_header "🐱 Stash / Clash Complete Config (Mode: $MODE)"
echo "---"
echo "dns:"
echo "  enable: true"
echo "  listen: 0.0.0.0:5353"
echo "  ipv6: false"
echo "  enhanced-mode: fake-ip"
echo "  fake-ip-range: 198.18.0.1/16"
echo "  nameserver:"
echo "    - https://doh.pub/dns-query"
echo "    - https://dns.alidns.com/dns-query"
echo "    - 223.5.5.5"
echo ""
echo "proxies:"
echo "  - name: ${DOMAIN}"
echo "    type: vless"
echo "    server: ${DOMAIN}"
echo "    port: 443"
echo "    uuid: ${UUID}"
echo "    network: tcp"
echo "    tls: true"
echo "    servername: ${DOMAIN}"
echo "    udp: true"
echo "    client-fingerprint: chrome"
echo ""
echo "proxy-groups:"
echo "  - name: Proxy"
echo "    type: select"
echo "    proxies:"
echo "      - ${DOMAIN}"
echo "      - DIRECT"
echo ""
echo "rules:"

if [ "$MODE" = "CN" ]; then
  # === Mode: CN (Return to China) ===
  # Server is in China, Client is Overseas
  # Traffic to CN -> Proxy
  # Others -> Direct
  echo "  # Mode: CN (Return to China)"
  echo "  - GEOIP,CN,Proxy"
  echo "  - MATCH,DIRECT"
else
  # === Mode: GFW (Overseas Access / Default) ===
  # Server is Overseas, Client is in China
  # Traffic to CN -> Direct
  # Blocked Sites / Others -> Proxy
  echo "  # Mode: GFW (Overseas Access)"
  echo "  - DOMAIN-SUFFIX,google.com,Proxy"
  echo "  - DOMAIN-KEYWORD,github,Proxy"
  echo "  - GEOIP,CN,DIRECT"
  echo "  - MATCH,Proxy"
fi
echo ""

print_header "🎉 Done! Copy the content above to your client."

