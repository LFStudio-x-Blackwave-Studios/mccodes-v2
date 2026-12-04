#!/usr/bin/env bash
# Full pass from nothing: fresh copy + DB, the web installer, then the checks and the crawl.
# SQL_MODE=strict keeps the database's default strict mode; anything else sets the shared-hosting style NO_ENGINE_SUBSTITUTION.
# Isolation: COMPOSE_PROJECT_NAME, MCC_WEB_PORT, MCC_DB_PORT, MCC_SUBNET, MCC_RUN_DIR (see reset.sh). MCC_PAYPAL_MOCK=1 adds the fake PayPal.
set -euo pipefail
cd "$(dirname "$0")"
. ./paypal-env.sh
./reset.sh
O=$MCC_RUN_DIR/out
rm -rf "$O"/verify-*.json "$O/summary.txt" "$O/crawl-seeded"
if [ "${SQL_MODE:-loose}" != strict ]; then
  docker compose exec -T db mysql -uroot -prootpass1 -e "SET GLOBAL sql_mode='NO_ENGINE_SUBSTITUTION'" 2>/dev/null
fi
if ! ./install.sh; then
  echo "TOTAL       0 steps: the web installer failed, nothing else ran" | tee "$O/summary.txt"
  exit 0
fi
python3 -I verify_seed.py || true
python3 -I verify_play.py || true
# Extended checks. Each writes out/verify-<name>.json.
# verify_crons.py switches the game to real-crontab mode, so it runs last and switches it back.
for v in verify_accounts.py verify_social.py verify_economy.py verify_staff.py verify_stafftools.py verify_more.py verify_crons.py; do
  [ -f "$v" ] && python3 -I "$v" || true
done
# Security regression checks, one script per fix group, then the follow-up checks.
for v in verify_sec_*.py verify_sec2_*.py verify_followups.py; do
  [ -f "$v" ] && python3 -I "$v" || true
done
# Second-audit checks (docs/security-fixes/audit2-*.md), one script per fix group.
for v in verify_sec2_*.py; do
  [ -f "$v" ] && python3 -I "$v" || true
done
# Second-audit regression checks, one script per fix group.
for v in verify_sec2_*.py; do
  [ -f "$v" ] && python3 -I "$v" || true
done
python3 -I crawl.py "$MCC_RUN_DIR/site" "$O/crawl-seeded" 2000 || true
python3 -I summary.py || true
