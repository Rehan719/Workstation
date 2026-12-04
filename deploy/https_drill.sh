#!/bin/bash
# FU-1284's drill (W1140), on a machine with Docker: nothing is deployed and no account is touched.
# Usage: deploy/https_drill.sh IMAGE   (an image built from this tree's Dockerfile)
# The startup script's own HTTPS front (start_front in deploy/gcp/startup.sh) is started for two names at once, as the
# machine's domain may hold several (W1250): workstation.localhost and workstation-two.localhost, names Caddy serves
# with certificates from its own local authority: a public authority certifies only a domain, which is the Owner's to
# buy. Ports 80 and 443 of this machine are used, as the release machine uses them.
#   AN INVALID SECOND NAME: the front told a good name and an IP address starts nothing and writes no Caddyfile.
#   HTTPS: both names answer through Caddy, neither redirected to the other, each with a certificate of its own; HTTP
#            is redirected to HTTPS for each; the platform has no port of its own and takes both names' origins.
#   THE CLIENT'S ADDRESS: the platform logs the address Caddy saw a request come from, and does not believe a forwarded
#            address the caller wrote itself; started without the setting, it logs Caddy's own address instead. Since
#            W1746 the log keeps only the address's network (/24 or /48) and no query string, so each request is marked
#            in its path and each reading is a network: a forged address shows as its own network, and Caddy's own
#            address and the one it saw may share one network on this machine's bridge.
#   THE PAGE'S ORIGIN (W1202): on each name, a write from a page of another origin is refused (403), and one from that
#            name's own page reaches sign-in (401: the front has sign-in on); the platform's request guard is given
#            both names' origins and both names, comma-separated (W1250).
# Prints one KEY=VALUE line per measurement.
set -u
IMG=${1:?platform image}
ONE=workstation.localhost
TWO=workstation-two.localhost
BAD=203.0.113.7         # an IP address, never a host name
DOM="$ONE,$TWO"         # the machine's domain as its metadata may hold it: two names, separated by a comma
HERE=$(cd "$(dirname "$0")" && pwd)
for c in caddy workstation; do
  docker inspect "$c" >/dev/null 2>&1 && { echo "REFUSED: a container named $c is already on this machine"; exit 1; }
done
docker network inspect workstation-front >/dev/null 2>&1 && { echo "REFUSED: a network named workstation-front is already on this machine"; exit 1; }
M=$(mktemp -d); chown 1000:1000 "$M"
F=$(mktemp -d)
cleanup() { docker rm -f caddy workstation >/dev/null 2>&1; docker network rm workstation-front >/dev/null 2>&1
            docker volume rm -f caddy-data caddy-config >/dev/null 2>&1; rm -rf "$M" "$F"; }
trap cleanup EXIT

#  the startup script's own steps, sourced: only its functions are defined, and its records' folder and the folder of
#  its Caddyfile are the drill's
export WORKSTATION_STARTUP_SOURCED=1 WORKSTATION_MNT="$M" WORKSTATION_FRONT_DIR="$F"
. "$HERE/gcp/startup.sh"
domain_names "$DOM" >/dev/null && [ "$NAMES" = "$ONE $TWO" ] || { echo "REFUSED: the startup script would not take $DOM"; exit 1; }

#  the front, as the release machine starts it, for the names DOM holds: told that sign-in is on, as it starts only
#  with sign-in on, its fourth argument (W1191); /health answers with sign-in on
front() { start_front "$IMG" drill "$DOM" true 2>&1; }
get() { curl -sk --noproxy '*' --resolve "$ONE:443:127.0.0.1" --resolve "$TWO:443:127.0.0.1" "$@"; }
code() { get -o /dev/null -w '%{http_code}' "$1"; }
healthy() {
  for _ in $(seq 1 120); do
    [ "$(code "https://$ONE/health")" = "200" ] && [ "$(code "https://$TWO/health")" = "200" ] && return 0; sleep 1
  done
  return 1
}
seen() {    # the network the platform's access log gives for the request marked $1 (W1746: the log drops the query)
  docker logs workstation 2>&1 | grep "GET /health/drill-$1 " | tail -1 | awk '{print $2}' | sed 's/:[0-9]*$//'
}
served() { echo | openssl s_client -connect 127.0.0.1:443 -servername "$1" 2>/dev/null; }
issuer() { served "$1" | openssl x509 -noout -issuer 2>/dev/null | sed 's/^issuer= *//'; }
certified() { served "$1" | openssl x509 -noout -ext subjectAltName 2>/dev/null | grep -o 'DNS:[^, ]*' | tr '\n' ' ' | sed 's/ $//'; }

#  AN INVALID SECOND NAME STOPS THE START: a good first name and an IP address; nothing is started, nothing written
REFUSAL=$(DOM="$ONE,$BAD"; front) && { echo "BAD_SECOND_NAME_STARTED"; exit 1; }
echo "BAD_SECOND_NAME_REFUSAL=$REFUSAL"
echo "AFTER_THE_REFUSAL_CONTAINERS=$(for c in caddy workstation; do docker inspect "$c" >/dev/null 2>&1 && echo "$c"; done | grep -c .)"
echo "AFTER_THE_REFUSAL_NETWORK=$(docker network inspect workstation-front >/dev/null 2>&1 && echo made || echo none)"
echo "AFTER_THE_REFUSAL_CADDYFILE=$([ -e "$F/Caddyfile" ] && echo written || echo none)"

#  BOTH NAMES
t0=$(date +%s.%N)
front >/dev/null || { echo "FRONT_START_FAILED"; exit 1; }
healthy || { echo "FRONT_NOT_HEALTHY"; docker logs --tail 20 caddy; exit 1; }
echo "FRONT_TO_HEALTH_SECONDS=$(python3 -c "import time; print(round(time.time() - $t0, 1))")"
echo "IMAGE=$IMG"
echo "CADDY_IMAGE=$CADDY_IMAGE"
echo "CADDY_RUNS=$(docker inspect caddy --format '{{join .Config.Cmd " "}}')"
echo "CADDYFILE=$(tr -s '\n\t' '  ' < "$F/Caddyfile")"
for n in "$ONE" "$TWO"; do
  k=$([ "$n" = "$ONE" ] && echo ONE || echo TWO)
  echo "HTTPS_HEALTH_$k=$(code "https://$n/health")"
  echo "HTTP_ANSWER_$k=$(curl -s --noproxy '*' --resolve "$n:80:127.0.0.1" -o /dev/null -w '%{http_code} %{redirect_url}' "http://$n/health")"
  echo "CERT_ISSUER_$k=$(issuer "$n")"
  echo "CERT_NAMES_$k=$(certified "$n")"
  echo "CORS_ALLOWS_$k=$(get -o /dev/null -D - -X OPTIONS -H "Origin: https://$n" -H 'Access-Control-Request-Method: GET' "https://$n/health" | tr -d '\r' | sed -n 's/^[Aa]ccess-[Cc]ontrol-[Aa]llow-[Oo]rigin: *//p')"
done
echo "PLATFORM_CORS_ORIGINS=$(docker inspect workstation --format '{{range .Config.Env}}{{println .}}{{end}}' | sed -n 's/^CORS_ORIGINS=//p')"
echo "PLATFORM_PORTS_PUBLISHED=$(docker port workstation | grep -c .)"
echo "CADDY_ADDRESS=$(docker inspect caddy --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')"
echo "PLATFORM_ADDRESS=$(docker inspect workstation --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')"
echo "GATEWAY=$(docker network inspect workstation-front --format '{{range .IPAM.Config}}{{.Gateway}}{{end}}')"
get -o /dev/null "https://$ONE/health/drill-plain"
get -o /dev/null -H 'X-Forwarded-For: 203.0.113.7' "https://$ONE/health/drill-forged"
get -o /dev/null "https://$TWO/health/drill-second"
sleep 1
echo "PLATFORM_SAW=$(seen plain)"
echo "PLATFORM_SAW_WITH_A_FORGED_HEADER=$(seen forged)"
echo "PLATFORM_SAW_ON_THE_SECOND_NAME=$(seen second)"
#  W1202: start_front gives the platform every name's origin, so a page of another origin cannot write through it on
#  either name, and a page of each name reaches sign-in on its own name (W1250)
for n in "$ONE" "$TWO"; do
  k=$([ "$n" = "$ONE" ] && echo ONE || echo TWO)
  echo "FOREIGN_PAGE_WRITE_$k=$(get -o /dev/null -w '%{http_code}' -X POST -H 'Origin: https://evil.example' \
    "https://$n/api/v1/heartbeat/stop")"
  echo "OWN_PAGE_WRITE_$k=$(get -o /dev/null -w '%{http_code}' -X POST -H "Origin: https://$n" \
    "https://$n/api/v1/heartbeat/stop")"
done

#  the control: the same platform on the same network, started without the setting
docker rm -f workstation >/dev/null
docker run --name=workstation --detach --network=workstation-front --volume="$M":/app/data "$IMG" >/dev/null || {
  echo "CONTROL_START_FAILED"; exit 1; }
healthy || { echo "CONTROL_NOT_HEALTHY"; exit 1; }
get -o /dev/null "https://$ONE/health/drill-control"
sleep 1
echo "WITHOUT_THE_SETTING_PLATFORM_SAW=$(seen control)"
echo "DRILL_DONE=yes"
