#!/bin/bash
set -e

# Repository Config
REPO_URL="https://raw.githubusercontent.com/openkikcoc/deployment-xray-server/main"
INSTALL_DIR="${INSTALL_DIR:-$HOME/xray-server}"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}=============================================${NC}"
echo -e "${GREEN}   Xray Server One-Click Installer           ${NC}"
echo -e "${GREEN}=============================================${NC}"

# 1. Check Pre-requisites
if ! command -v docker &> /dev/null; then
    echo -e "${RED}[Error] Docker is not installed.${NC}"
    echo "Please install Docker first: curl -fsSL https://get.docker.com | bash"
    exit 1
fi

# 2. Setup Directory
echo -e "${YELLOW}[*] Setting up directory: ${INSTALL_DIR}${NC}"
mkdir -p "$INSTALL_DIR/scripts" "$INSTALL_DIR/config"
cd "$INSTALL_DIR" || exit 1

# 3. Download Files
echo -e "${YELLOW}[*] Downloading configuration files...${NC}"
curl -sSL "$REPO_URL/docker-compose.yml" -o docker-compose.yml
curl -sSL "$REPO_URL/config/config.json" -o config/config.json
# Download scripts
curl -sSL "$REPO_URL/scripts/generate_client_config.sh" -o scripts/generate_client_config.sh
curl -sSL "$REPO_URL/scripts/debug_server.py" -o scripts/debug_server.py
curl -sSL "$REPO_URL/uninstall.sh" -o uninstall.sh

chmod +x scripts/generate_client_config.sh scripts/debug_server.py uninstall.sh

# 4. Configure .env
if [ ! -f .env ]; then
    echo -e "${YELLOW}[*] Configuring environment variables...${NC}"
    
    read -p "Enter Domain (e.g. vpn.example.com): " DOMAIN
    read -p "Enter Cloudflare API Token: " CF_TOKEN
    read -p "Enter Cloudflare Email: " CF_EMAIL
    
    # Generate UUID if uuidgen exists, else fallback to python
    if command -v uuidgen &> /dev/null; then
        DEFAULT_UUID=$(uuidgen)
    else
        DEFAULT_UUID=$(python3 -c 'import uuid; print(uuid.uuid4())' 2>/dev/null || echo "please-generate-manually")
    fi
    
    read -p "Enter UUID [Press Enter for random: $DEFAULT_UUID]: " UUID
    UUID=${UUID:-$DEFAULT_UUID}
    
    echo ""
    echo "Select Mode:"
    echo "1) GFW (Default: Access Overseas from China)"
    echo "2) CN  (Access China from Overseas)"
    read -p "Enter choice [1]: " MODE_CHOICE
    
    if [ "$MODE_CHOICE" = "2" ]; then
        MODE="CN"
    else
        MODE="GFW"
    fi
    
    cat > .env <<EOF
DOMAIN=$DOMAIN
CF_Token=$CF_TOKEN
CF_Email=$CF_EMAIL
UUID=$UUID
MODE=$MODE
EOF
    echo -e "${GREEN}[+] .env created.${NC}"
else
    echo -e "${GREEN}[+] .env already exists, skipping configuration.${NC}"
fi

# 5. Deploy
echo -e "${YELLOW}[*] Starting Docker containers...${NC}"
docker compose pull
docker compose up -d

# 6. Show Client Config
echo -e "${GREEN}=============================================${NC}"
echo -e "${GREEN}   Deployment Success!                       ${NC}"
echo -e "${GREEN}=============================================${NC}"
echo ""
echo "Generating Client Links..."
./scripts/generate_client_config.sh

