#!/usr/bin/env bash
# Runs run_all.sh across DB engines and SQL modes; keeps each run's outputs in out/matrix/<name>/
# Honours the same isolation variables as run_all.sh (COMPOSE_PROJECT_NAME, MCC_WEB_PORT, MCC_DB_PORT, MCC_SUBNET,
# MCC_RUN_DIR, MCC_PAYPAL_MOCK).
cd "$(dirname "$0")"
. ./paypal-env.sh
O=$MCC_RUN_DIR/out
# MCC_COMBOS limits the run, e.g. MCC_COMBOS="mariadb:10.11/loose mariadb:10.6/loose"
COMBOS=${MCC_COMBOS:-"mysql:8.0/loose mysql:8.0/strict mariadb:10.11/loose mariadb:10.11/strict mariadb:10.6/loose mariadb:10.6/strict"}
for combo in $COMBOS; do
  set -- ${combo/\// }; name="${1//[:.]/-}-$2"
  echo "=== $name $(date +%T)"
  DB_IMAGE=$1 SQL_MODE=$2 ./run_all.sh > "$O/run-$name.log" 2>&1
  mkdir -p "$O/matrix/$name" && cp "$O"/verify-*.json "$O/summary.txt" "$O/matrix/$name/" 2>/dev/null; cp -r "$O/crawl-seeded" "$O/matrix/$name/" 2>/dev/null
  cp "$MCC_RUN_DIR/logs/php_errors.log" "$O/matrix/$name/php_errors.log" 2>/dev/null
  grep -E "passed|^FAIL|^TOTAL|requests" "$O/run-$name.log"
done
echo "=== matrix done $(date +%T)"
