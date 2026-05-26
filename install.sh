#!/usr/bin/env bash
set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

REPO_URL="${REPO_URL:-https://github.com/raimovar/autoservice-staff-control.git}"
INSTALL_DIR="${INSTALL_DIR:-$HOME/autoservice-staff-control}"
BRANCH="${BRANCH:-main}"
DOCKER_COMPOSE_FILE="docker/docker-compose.yml"
DOCKER_ENV_EXAMPLE="docker/.env.example"
DOCKER_ENV_FILE="docker/.env"

header() {
  echo -e "\n${BLUE}════════════════════════════════════════════${NC}"
  echo -e "${BLUE}$1${NC}"
  echo -e "${BLUE}════════════════════════════════════════════${NC}\n"
}

require_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo -e "${RED}✗ Required command not found: $1${NC}"
    exit 1
  fi
}

check_requirements() {
  header "Checking requirements"
  require_command git
  require_command docker
  require_command python3
  docker compose version >/dev/null 2>&1 || {
    echo -e "${RED}✗ Docker Compose plugin is required${NC}"
    exit 1
  }
  echo -e "${GREEN}✓ Requirements satisfied${NC}"
}

generate_env() {
  if [ ! -f "$DOCKER_ENV_FILE" ]; then
    cp "$DOCKER_ENV_EXAMPLE" "$DOCKER_ENV_FILE"
    python3 - <<'PY'
from pathlib import Path
import secrets
p = Path('docker/.env')
text = p.read_text()
replacements = {
    'POSTGRES_PASSWORD=autoservice': f"POSTGRES_PASSWORD={secrets.token_hex(16)}",
    'ADMIN_LOGIN=__GENERATE_ME__': 'ADMIN_LOGIN=admin',
    'ADMIN_PASSWORD=__GENERATE_ME__': f"ADMIN_PASSWORD={secrets.token_urlsafe(18)}",
    'AUTH_SECRET_KEY=__GENERATE_ME__': f"AUTH_SECRET_KEY={secrets.token_urlsafe(48)}",
}
for old, new in replacements.items():
    text = text.replace(old, new)
p.write_text(text)
PY
    echo -e "${GREEN}✓ Generated docker/.env${NC}"
  else
    echo -e "${YELLOW}! docker/.env already exists, keeping current values${NC}"
  fi
}

clone_or_update_repo() {
  header "Preparing repository"
  if [ -d "$INSTALL_DIR/.git" ]; then
    git -C "$INSTALL_DIR" fetch origin "$BRANCH"
    git -C "$INSTALL_DIR" checkout "$BRANCH"
    git -C "$INSTALL_DIR" pull origin "$BRANCH"
  else
    git clone --branch "$BRANCH" "$REPO_URL" "$INSTALL_DIR"
  fi
}

start_stack() {
  header "Starting containers"
  (
    cd "$INSTALL_DIR"
    generate_env
    docker compose -f "$DOCKER_COMPOSE_FILE" up --build -d
  )
  echo -e "${GREEN}✓ Stack started${NC}"
}

print_summary() {
  header "Autoservice Staff Control installed"
  echo -e "App directory: ${INSTALL_DIR}"
  echo -e "Frontend: http://localhost:3000"
  echo -e "Backend:  http://localhost:8000/health"
  echo -e "Readiness: http://localhost:8000/ready"
  echo -e "\nUseful commands:"
  echo -e "  cd ${INSTALL_DIR}"
  echo -e "  docker compose -f ${DOCKER_COMPOSE_FILE} ps"
  echo -e "  docker compose -f ${DOCKER_COMPOSE_FILE} logs -f"
}

check_requirements
clone_or_update_repo
start_stack
print_summary
