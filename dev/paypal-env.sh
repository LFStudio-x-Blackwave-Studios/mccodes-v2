# Sourced by reset.sh and run_all.sh. MCC_PAYPAL_MOCK=1 adds the fake PayPal (compose.paypal.yml)
# at .250 of the pinned subnet and points www.paypal.com / ipnpb.paypal.com in the web container at it.
# MCC_RUN_DIR (default: this folder) holds site/, logs/ and out/; point it outside the checkout if you like.
export MCC_RUN_DIR=${MCC_RUN_DIR:-$(pwd)}
if [ "${MCC_PAYPAL_MOCK:-0}" = 1 ]; then
  _sub=${MCC_SUBNET:-10.250.77.0/24}
  export MCC_PAYPAL_IP=${MCC_PAYPAL_IP:-${_sub%.*}.250}
  export COMPOSE_FILE=compose.yml:compose.paypal.yml
  mkdir -p "$MCC_RUN_DIR/out/paypal" && chmod 777 "$MCC_RUN_DIR/out/paypal"
  rm -f "$MCC_RUN_DIR/out/paypal/ipn.log" && echo VERIFIED > "$MCC_RUN_DIR/out/paypal/mode"
fi
