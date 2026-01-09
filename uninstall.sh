#!/bin/bash

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${RED}=============================================${NC}"
echo -e "${RED}   Xray Server Uninstaller                   ${NC}"
echo -e "${RED}=============================================${NC}"
echo ""
echo -e "${YELLOW}Warning: This will stop all services and delete all data!${NC}"
echo -e "${YELLOW}Including certificates and configuration files.${NC}"
echo ""
read -p "Are you sure you want to uninstall? [y/N]: " CONFIRM

if [[ "$CONFIRM" != "y" && "$CONFIRM" != "Y" ]]; then
    echo "Aborted."
    exit 0
fi

# Check if we are in the right directory (basic check)
if [ ! -f "docker-compose.yml" ]; then
    echo -e "${YELLOW}[Warning] docker-compose.yml not found.${NC}"
    echo -e "${YELLOW}Attempting to stop containers by name (acme, xray, xray-init)...${NC}"
    docker stop acme xray xray-init 2>/dev/null
    docker rm acme xray xray-init 2>/dev/null
else
    echo -e "${YELLOW}[*] Stopping containers...${NC}"
    docker compose down
fi

# Optional: Remove images
read -p "Do you want to remove docker images? [y/N]: " RM_IMAGES
if [[ "$RM_IMAGES" == "y" || "$RM_IMAGES" == "Y" ]]; then
    echo -e "${YELLOW}[*] Removing images...${NC}"
    docker compose down --rmi all
fi

echo -e "${YELLOW}[*] Cleaning up files...${NC}"
# We don't want to delete the script itself while it's running if possible,
# but usually it's loaded into memory.
# Let's delete everything else first.

rm -rf acme_data certs config/ docker-compose.yml scripts/

read -p "Do you want to delete .env config file? [y/N]: " RM_ENV
if [[ "$RM_ENV" == "y" || "$RM_ENV" == "Y" ]]; then
    rm -f .env
    echo "Deleted .env"
else
    echo "Kept .env"
fi

echo -e "${GREEN}[+] Uninstallation complete.${NC}"
echo "You can now remove this directory: cd .. && rm -rf $(pwd)"

