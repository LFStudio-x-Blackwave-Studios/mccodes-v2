#!/usr/bin/env bash
# Runs the shipped web installer exactly as a person would: GET diagnostics, GET config form, POST the form.
set -euo pipefail
cd "$(dirname "$0")"
. ./paypal-env.sh
B=${MCC_BASE:-http://127.0.0.1:${MCC_WEB_PORT:-4577}}
[ -f test-accounts.env ] || { echo "ADMIN_USER=mccadmin"; echo "ADMIN_PASS=$(openssl rand -hex 8)"; } > test-accounts.env
. ./test-accounts.env
O=$MCC_RUN_DIR/out
mkdir -p "$O"
# The web container can take a moment to answer after it starts: wait for it, so curl doesn't end the script silently
for i in $(seq 1 60); do
  [ "$(curl -s -o /dev/null -w '%{http_code}' "$B/" || true)" != 000 ] && break
  sleep 1
done
J=$(mktemp -p "$O" cookies.XXXXXX)
curl -s -c "$J" -b "$J" "$B/installer.php" > "$O/01-diagnostics.html"
curl -s -c "$J" -b "$J" "$B/installer.php?code=config" > "$O/02-config.html"
curl -s -c "$J" -b "$J" "$B/installer.php?code=install" \
  --data-urlencode driver=mysqli --data-urlencode hostname=db --data-urlencode username=root \
  --data-urlencode password=rootpass1 --data-urlencode database=mccv2 \
  --data-urlencode 'game_name=MCC2 Local' --data-urlencode game_owner=LocalOwner --data-urlencode 'game_description=Local test install' \
  --data-urlencode paypal=paypal@example.test --data-urlencode "a_username=$ADMIN_USER" --data-urlencode "a_password=$ADMIN_PASS" \
  --data-urlencode "a_cpassword=$ADMIN_PASS" --data-urlencode a_email=admin@example.test --data-urlencode gender=Male > "$O/03-install.html"
rm -f "$J"
# The installer deletes itself only after a complete install, so a 404 now means it finished
if curl -s -o /dev/null -w '%{http_code}' "$B/installer.php" | grep -q 404; then
  echo "install posted"
else
  echo "INSTALL FAILED: installer.php is still there; see $O/03-install.html"
  sed 's/<[^>]*>//g' "$O/03-install.html" | grep -m3 -iE "fatal|error|exception" || true
  exit 1
fi
