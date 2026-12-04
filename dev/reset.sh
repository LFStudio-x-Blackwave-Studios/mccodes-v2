#!/usr/bin/env bash
# Fresh start: copy the game files (repo root) into $MCC_RUN_DIR/site and recreate the (tmpfs) database.
set -euo pipefail
cd "$(dirname "$0")"
# Isolation: COMPOSE_PROJECT_NAME, MCC_WEB_PORT, MCC_DB_PORT and MCC_SUBNET pick a separate stack (defaults: mcc2, 4577, 33077, 10.250.77.0/24)
. ./paypal-env.sh
R=$MCC_RUN_DIR
# Game files are the repo root, minus our own folders
REPO=$(cd .. && pwd)
docker compose down -v >/dev/null 2>&1 || true
# the web server may leave files owned by www-data, so clear the tree from inside a container
if [ -d "$R/site" ] && docker image inspect mcc2-php:8.3 >/dev/null 2>&1; then
  docker run --rm -v "$R/site:/x" mcc2-php:8.3 sh -c "rm -rf /x/* /x/.[!.]*"
fi
rm -rf "$R/site" && mkdir -p "$R/site"
tar -C "$REPO" --exclude=./.git --exclude=./.claude --exclude=./.github --exclude=./dev --exclude=./docs -cf - . | tar -C "$R/site" -xf -
# Patches for the copy only (never the checkout):
#  MCC_SITE_PATCH=/path/to.patch applies one. The first pass used it to get past the MariaDB install
#    failure (K1) and see what else breaks there.
#  MCC_SITE_UNPATCH=/path/to.patch takes one out again (git apply -R). Used to show that a security
#    check fails on the code without its fix (see docs/verification-2026-12-04.md).
# When MCC_RUN_DIR is inside the checkout (the default), git apply run in site/ would find the
# checkout's repository and quietly skip every path outside site/, so the copy would not change at
# all. GIT_CEILING_DIRECTORIES stops git looking above site/, so it patches the copy as plain files.
CEIL=$(cd "$R" && pwd)
if [ -n "${MCC_SITE_PATCH:-}" ]; then
  (cd "$R/site" && GIT_CEILING_DIRECTORIES="$CEIL" git apply -p1 --whitespace=nowarn "$MCC_SITE_PATCH")
  echo "site copy patched with $MCC_SITE_PATCH"
fi
if [ -n "${MCC_SITE_UNPATCH:-}" ]; then
  (cd "$R/site" && GIT_CEILING_DIRECTORIES="$CEIL" git apply -R -p1 --whitespace=nowarn "$MCC_SITE_UNPATCH")
  echo "site copy: took out $MCC_SITE_UNPATCH"
fi
chmod -R a+rwX "$R/site"
mkdir -p "$R/logs" "$R/out" && chmod 777 "$R/logs" && rm -f "$R"/logs/*.log
docker compose up -d   # builds the PHP image on first run
for i in $(seq 1 60); do docker compose exec -T db mysqladmin -uroot -prootpass1 ping 2>/dev/null | grep -q alive && break; sleep 2; done
# MySQL answers ping a moment before it accepts queries from the network
for i in $(seq 1 30); do docker compose exec -T db mysql -uroot -prootpass1 -e "select 1" mccv2 >/dev/null 2>&1 && break; sleep 1; done
echo "reset done"
