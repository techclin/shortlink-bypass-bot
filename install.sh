#!/usr/bin/env bash
# © TECHCLIN Shortlink Bypass Bot — one-command VPS installer.
# Ubuntu / Debian. Run as root from a checkout of this repo:
#   sudo bash install.sh
# Safe to re-run: it updates the code, keeps .env and state/, and restarts.
set -euo pipefail

APP_NAME="techclin-shortlink-bypass-bot"
INSTALL_DIR="${INSTALL_DIR:-/opt/${APP_NAME}}"
SERVICE_USER="techclin-shortlink"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

info() { printf '\n==> %s\n' "$*"; }
die()  { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "Run as root: sudo bash install.sh"
[ -f "${SCRIPT_DIR}/bot.py" ] || die "bot.py not found next to install.sh. Clone the repo and run bash install.sh from inside it."
command -v apt-get >/dev/null 2>&1 || die "This installer needs Ubuntu or Debian (apt-get not found)."

info "Installing system packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3 python3-venv python3-pip git curl ca-certificates xvfb

if command -v google-chrome >/dev/null 2>&1 || command -v chromium >/dev/null 2>&1 \
   || command -v chromium-browser >/dev/null 2>&1; then
    info "Chromium/Chrome already present"
else
    info "Installing Chromium (needed by the browser lanes)"
    apt-get install -y chromium || apt-get install -y chromium-browser \
        || echo "WARNING: could not install Chromium. Browser lanes (Adlink fallback, GPLinks, XUT) will not work until Chrome/Chromium is installed."
fi

info "Creating service user and install directory"
id -u "${SERVICE_USER}" >/dev/null 2>&1 \
    || useradd --system --home-dir "${INSTALL_DIR}" --shell /usr/sbin/nologin "${SERVICE_USER}"
mkdir -p "${INSTALL_DIR}/state"

info "Copying bot files to ${INSTALL_DIR} (keeping .env and state/)"
# Copy everything except VCS, venv, runtime state and secrets.
tar --exclude='./.git' --exclude='./.venv' --exclude='./state' \
    --exclude='./.env' --exclude='./__pycache__' --exclude='*.pyc' \
    -cf - -C "${SCRIPT_DIR}" . | tar -xf - -C "${INSTALL_DIR}"

info "Installing Python dependencies"
if [ ! -x "${INSTALL_DIR}/.venv/bin/python" ]; then
    python3 -m venv "${INSTALL_DIR}/.venv"
fi
"${INSTALL_DIR}/.venv/bin/pip" install --upgrade pip
"${INSTALL_DIR}/.venv/bin/pip" install -r "${INSTALL_DIR}/requirements.txt"

# --- Configuration -----------------------------------------------------------
ENV_FILE="${INSTALL_DIR}/.env"
if [ -f "${ENV_FILE}" ] && grep -q '^TELEGRAM_BOT_TOKEN=.\+' "${ENV_FILE}"; then
    info "Keeping existing ${ENV_FILE}"
    read -r -p "Change the bot token / settings? [y/N] " CHANGE || CHANGE=""
else
    CHANGE="y"
fi

if [ "${CHANGE:-}" = "y" ] || [ "${CHANGE:-}" = "Y" ]; then
    TOKEN="${TELEGRAM_BOT_TOKEN:-}"
    if [ -z "${TOKEN}" ]; then
        echo "Get a token from @BotFather on Telegram ( /newbot )."
        read -r -s -p "Bot token (hidden): " TOKEN || TOKEN=""
        echo
    fi
    [ -n "${TOKEN}" ] || die "No bot token given. Nothing was started."

    GATE_ID="${SHORTLINK_REQUIRED_JOIN_CHAT_ID:-}"
    GATE_TITLE="${SHORTLINK_REQUIRED_JOIN_TITLE:-}"
    GATE_LINK="${SHORTLINK_REQUIRED_JOIN_LINK:-}"
    if [ -z "${GATE_ID}" ]; then
        read -r -p "Require users to join your Telegram group first? [y/N] " GATE || GATE=""
        if [ "${GATE}" = "y" ] || [ "${GATE}" = "Y" ]; then
            echo "The bot must be an admin in the group to check membership."
            read -r -p "Group chat ID (like -1001234567890): " GATE_ID || GATE_ID=""
            read -r -p "Group title: " GATE_TITLE || GATE_TITLE=""
            read -r -p "Group invite link: " GATE_LINK || GATE_LINK=""
        fi
    fi

    ADMIN_IDS="${SHORTLINK_ADMIN_IDS:-}"
    if [ -z "${ADMIN_IDS}" ]; then
        read -r -p "Your Telegram user ID for admin stats (optional, Enter to skip): " ADMIN_IDS || ADMIN_IDS=""
    fi

    umask 077
    {
        echo "TELEGRAM_BOT_TOKEN=${TOKEN}"
        if [ -n "${GATE_ID}" ] && [ -n "${GATE_TITLE}" ] && [ -n "${GATE_LINK}" ]; then
            echo "SHORTLINK_REQUIRED_JOIN_CHAT_ID=${GATE_ID}"
            echo "SHORTLINK_REQUIRED_JOIN_TITLE=${GATE_TITLE}"
            echo "SHORTLINK_REQUIRED_JOIN_LINK=${GATE_LINK}"
        fi
        [ -n "${ADMIN_IDS}" ] && echo "SHORTLINK_ADMIN_IDS=${ADMIN_IDS}"
        echo "SHORTLINK_DB_PATH=${INSTALL_DIR}/state/bot.db"
    } > "${ENV_FILE}"
    chmod 600 "${ENV_FILE}"
fi

chown -R "${SERVICE_USER}:${SERVICE_USER}" "${INSTALL_DIR}"
chmod 600 "${ENV_FILE}"

info "Installing systemd service"
cat > "/etc/systemd/system/${APP_NAME}.service" <<EOF
[Unit]
Description=TECHCLIN Shortlink Bypass Telegram Bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${SERVICE_USER}
WorkingDirectory=${INSTALL_DIR}
EnvironmentFile=${ENV_FILE}
Environment=PYTHONUNBUFFERED=1
ExecStart=${INSTALL_DIR}/.venv/bin/python ${INSTALL_DIR}/bot.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "${APP_NAME}" >/dev/null
RESTART_TS="$(date '+%Y-%m-%d %H:%M:%S')"
systemctl restart "${APP_NAME}"

info "Checking the bot"
# "active" alone is not proof: with a wrong token the process used to
# stay up retrying 401s. The bot now validates the token at startup
# and logs "Connected to Telegram as @..."; require that line from
# this restart, and require the service to still be active after it.
CONNECTED=""
for _ in $(seq 1 15); do
    if journalctl -u "${APP_NAME}" --no-pager --since "${RESTART_TS}" 2>/dev/null \
            | grep -q "Connected to Telegram as @"; then
        CONNECTED="yes"
        break
    fi
    if journalctl -u "${APP_NAME}" --no-pager --since "${RESTART_TS}" 2>/dev/null \
            | grep -q "Telegram rejected the bot token"; then
        break
    fi
    sleep 2
done
if [ -n "${CONNECTED}" ] && systemctl is-active --quiet "${APP_NAME}"; then
    systemctl --no-pager --lines=5 status "${APP_NAME}" || true
    cat <<EOF

============================================================
 © TECHCLIN Shortlink Bypass Bot is running.

 Open your bot on Telegram and send /start, then a shortlink.
 Supported sites and honest times: send /supported

 Useful commands:
   systemctl status ${APP_NAME}
   journalctl -u ${APP_NAME} -f
   systemctl restart ${APP_NAME}

 Note: Cuty, Exe and GPLinks also need a local Turnstile
 solver, Sfl needs a WARP proxy fallback, and XUT needs an
 IconCaptcha solver + FlareSolverr. See README "Extra services".
============================================================
EOF
else
    journalctl -u "${APP_NAME}" --no-pager --since "${RESTART_TS}" || true
    # Do not leave a crash/restart loop running on a bad token.
    systemctl stop "${APP_NAME}" || true
    die "Bot did not connect to Telegram. Check the log above (usually a wrong token), fix it, then re-run bash install.sh."
fi
