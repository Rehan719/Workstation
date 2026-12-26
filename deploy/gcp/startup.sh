#!/bin/bash
# The release machine's startup script: Google Cloud, Container-Optimized OS (W1134, FU-603).
#
# Compute Engine runs it as root at every boot. On this OS /etc is stateless, so what it sets up - the mount, the host
# firewall's rules, the registry sign-in - it sets up again at every boot. It holds no key: the registry sign-in uses
# the machine's own service account. The steps that start the machine are in docs/DEPLOYMENT.md, "The Google Cloud
# deploy, step by step", each with the page it was read at.
#
# THE RECORDS: the platform keeps them as files under DATA_DIR (/app/data in the image), so they live on a disk of
# their own, which the machine's deletion leaves in place. This script refuses, rather than guesses, at the one step
# that could destroy them: the data disk is formatted ONLY when it is blank (its first MiB all zeros, and no ext4
# file system on it). A disk that holds anything else is left exactly as it is, and the platform is not started.
#
# A RELEASE OR A ROLLBACK is a change to the machine's metadata key image-tag followed by a re-run of this script
# (docs/DEPLOYMENT.md, step 8): the tag names the image the platform is started from.
#
# HTTPS AND SIGN-IN (W1140, FU-1284; W1191): the platform is served publicly only with its domain, HTTPS and sign-in
# on. With a domain in the machine's metadata (key domain, docs/DEPLOYMENT.md step 12) and sign-in turned on there
# (key auth-enabled, set to true by the Owner on the machine), Caddy answers on ports 80 and 443 in front of the
# platform and obtains the domain's certificate itself. The domain may be several names, separated by commas or
# spaces (W1250): each is served alike, over HTTPS with a certificate of its own, and none is redirected to another;
# one name that is not a host name refuses them all. A domain without sign-in turned on is refused: nothing
# public starts, and what runs is left as it was. With no domain, the platform publishes no public port: it
# listens on the machine's own 127.0.0.1:8000, which the Owner reaches through an SSH tunnel (step 7), with
# sign-in as the metadata sets it. A key the metadata server lists but does not hand over is never taken as unset:
# nothing is started. Nothing that deploys the release machine turns sign-in on: the machine's own metadata does,
# the Owner's switch (the Owner's ruling of 2026-11-21), with a domain or without one.
#
# THE EXTERNAL MODEL (W1258): off unless the machine's own metadata turns it on (key ai-allow-external, the Owner's
# switch, read as auth-enabled is). Its provider's key is never in the tree or the metadata: the metadata names the
# provider (ai-key-provider) and the Secret Manager secret that holds the key (ai-key-secret), and the script reads
# the secret's latest version at every start with the machine's own service account. The key is kept in this shell
# alone, handed to docker in its environment and to the platform by name, and never printed, logged or traced, and
# this script writes it to no file. Docker keeps it with the platform's container settings, under /var/lib/docker on
# the boot disk, where root alone reads them, and `docker inspect` shows it to root (measured with Docker 29.9.2 in
# W1258's review). A secret that cannot be read starts the platform with the external model off, and the log says
# why (docs/DEPLOYMENT.md, step 13).

set -u

DISK="${WORKSTATION_DISK:-/dev/disk/by-id/google-workstation-data}"
MNT="${WORKSTATION_MNT:-/mnt/disks/data}"
REGION="${WORKSTATION_REGION:-us-central1}"

log() { echo "workstation-startup: $*"; }

# The ext4 superblock begins 1024 bytes in; its magic number 0xEF53 sits 56 bytes into it, stored as 53 ef.
has_ext4() {
    [ "$(dd if="$1" bs=1 skip=1080 count=2 2>/dev/null | od -An -tx1 | tr -d ' \n')" = "53ef" ]
}

# A new persistent disk reads as zeros. Blank means the first MiB could be read whole and every byte of it is zero.
is_blank() {
    local n z
    n=$(head -c 1048576 "$1" 2>/dev/null | wc -c) || return 1
    [ "$n" -eq 1048576 ] || return 1
    z=$(head -c 1048576 "$1" 2>/dev/null | tr -d '\000' | wc -c) || return 1
    [ "$z" -eq 0 ]
}

# Leaves the disk ready to mount, or refuses: 0 when it holds ext4 (kept as it is) or was blank (formatted now).
prepare_disk() {
    local disk="$1"
    if [ ! -e "$disk" ]; then
        log "no data disk at $disk: the platform is not started"
        return 1
    fi
    if has_ext4 "$disk"; then
        log "the data disk holds its file system: kept as it is"
        return 0
    fi
    if is_blank "$disk"; then
        log "the data disk is blank: formatting it once"
        mkfs.ext4 -m 0 -E lazy_itable_init=0,lazy_journal_init=0,discard "$disk" </dev/null || return 1
        has_ext4 "$disk" || return 1
        return 0
    fi
    log "the data disk at $disk is neither blank nor ext4: NOT formatted, and the platform is not started"
    return 1
}

#  A domain is lower-case labels of letters, digits and hyphens joined by dots, the last beginning with a letter: never
#  an IP address, a bare name, or anything with a character a host name cannot hold (W1140)
valid_domain() {
    [ ${#1} -le 253 ] || return 1
    [[ "$1" =~ ^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]([a-z0-9-]{0,61}[a-z0-9])?$ ]]
}

#  W1250 - THE DOMAIN'S NAMES. The metadata's domain holds one name or several, separated by commas or spaces. Each is
#  checked as a host name, and a name given twice is kept once; one name refused refuses them all, and the log says
#  which. On success NAMES holds the names, each once and in the order given, separated by single spaces.
domain_names() {    # VALUE
    local -a given=()
    local name
    NAMES=""
    IFS=' ' read -r -d '' -a given < <(printf '%s' "${1//,/ }") || true
    if [ "${#given[@]}" -eq 0 ]; then
        log "the machine's domain holds no name: not started, and the running platform is left as it was"
        return 1
    fi
    for name in "${given[@]}"; do
        if ! valid_domain "$name"; then
            NAMES=""
            log "the machine's domain holds $(printf '%q' "$name"), which is not a host name: not started, and the" \
                "running platform is left as it was"
            return 1
        fi
        case " $NAMES " in *" $name "*) ;; *) NAMES="${NAMES:+$NAMES }$name" ;; esac
    done
}

#  THE HTTPS FRONT (W1140, FU-1284; W1250). Caddy answers on ports 80 and 443 for every name of the domain, obtains a
#  certificate for each from a public authority, keeps them renewed and redirects HTTP to HTTPS for each, from a
#  Caddyfile this script writes at every start (until W1250, Caddy's one-command reverse proxy, which takes one name).
#  The platform is on a private network with no port of its own, and believes a forwarded client address only from
#  Caddy's fixed address; Docker gives its own addresses from the network's top half, so Caddy's is never taken.
#  Caddy's certificates are kept in a Docker volume: /var/lib/docker is stateful on this OS, for the life of the boot
#  disk, and so is /var/lib/workstation, where the Caddyfile is kept.
CADDY_IMAGE="caddy:2.11.9@sha256:4851e54a46b206517c574821bb5cc67f170d2156041e9fbc4c9193b45e84a75b"
FRONT_NET=workstation-front
FRONT_IP=172.30.0.2
FRONT_DIR="${WORKSTATION_FRONT_DIR:-/var/lib/workstation}"

#  W1250 - the front's Caddyfile: one site for every name, and the platform behind it. As the one-command proxy had
#  it, Caddy keeps no admin API and saves no copy of its configuration; it sets X-Forwarded-For itself and ignores the
#  value a request brings for it (docs/DEPLOYMENT.md step 12)
front_caddyfile() {    # NAMES, each a checked host name, separated by single spaces
    printf '{\n\tadmin off\n\tpersist_config off\n}\n\n%s {\n\treverse_proxy workstation:8000\n}\n' "${1// /, }"
}

start_front() {    # IMAGE TAG DOMAIN SIGN-IN   (DOMAIN: one name or several, by commas or spaces, W1250)
    #  W1191 - the front opens ports 80 and 443 to the internet, so it starts only with sign-in on: its fourth
    #  argument is exactly true, whoever calls it, and the platform behind it is given that value, so the release
    #  machine's sign-in comes from its metadata, never from this script (P4.1)
    if [ "${4:-}" != "true" ]; then
        log "the front starts only with sign-in on (its fourth argument true): not started"
        return 1
    fi
    #  W1250 - the names are checked here too, whoever calls the front, before anything is written or started; the
    #  platform takes each name's HTTPS origin, and Caddy the Caddyfile written for them all, read-only. The origins
    #  and the names given to the platform are built from NAMES as checked here, never from DOMAIN as written
    domain_names "$3" || return 1
    local name cors="" hosts="${NAMES// /,}"
    for name in $NAMES; do cors="${cors:+$cors,}https://$name"; done
    { mkdir -p "$FRONT_DIR" && front_caddyfile "$NAMES" > "$FRONT_DIR/Caddyfile"; } \
        || { log "the front's Caddyfile could not be written under $FRONT_DIR: not started"; return 1; }
    docker network inspect "$FRONT_NET" >/dev/null 2>&1 \
        || docker network create --subnet=172.30.0.0/24 --ip-range=172.30.0.128/25 --gateway=172.30.0.1 "$FRONT_NET" \
        || return 1
    #  W1202 (FU-1835) - the platform behind the front refuses a write or a stream socket from a page of any origin
    #  but the domain's, and any request whose host name is neither the domain nor the machine's own. W1250: with
    #  several names, every name's origin and every name, each list comma-separated, as the guard reads them
    with_ai docker run --name=workstation --restart=always --detach --network="$FRONT_NET" \
        --env=FORWARDED_ALLOW_IPS="$FRONT_IP" --env=AUTH_ENABLED="$4" --env=CORS_ORIGINS="$cors" \
        --env=WORKSTATION_PAGE_ORIGINS="$cors" --env=WORKSTATION_SERVED_HOSTS="$hosts" \
        --env=SITE_HOSTS="${NAMES// /,}" --env=SITE_VERIFICATION="$SITE_VERIFICATION" \
        --volume="$MNT":/app/data \
        --log-opt max-size=10m --log-opt max-file=3 \
        --label=app=workstation --label=image-tag="$2" \
        "$1" || return 1
    docker run --name=caddy --restart=always --detach --network="$FRONT_NET" --ip="$FRONT_IP" \
        --publish=80:80 --publish=443:443 --volume=caddy-data:/data --volume=caddy-config:/config \
        --volume="$FRONT_DIR/Caddyfile":/etc/caddy/Caddyfile:ro \
        --log-opt max-size=10m --log-opt max-file=3 --label=app=workstation \
        "$CADDY_IMAGE" caddy run --config /etc/caddy/Caddyfile --adapter caddyfile
}

metadata() {
    curl -fsS "http://metadata.google.internal/computeMetadata/v1/$1" -H "Metadata-Flavor: Google"
}

#  W1191 - whether the machine's metadata lists KEY among its attributes: main() reads the list once, into attrs
listed() {
    printf '%s\n' "${attrs:-}" | grep -qxF -- "$1"
}

#  W1258 - THE EXTERNAL MODEL. main sets these from the machine's metadata and Secret Manager; with none set, as when
#  the drill sources this script, the platform is started with the external model off
AI_EXTERNAL=false     # the platform's AI_ALLOW_EXTERNAL: true only when the metadata turns it on and the key was read
AI_KEY_VAR=""         # ANTHROPIC_API_KEY or OPENAI_API_KEY, as the metadata's ai-key-provider names it
AI_KEY=""             # the key, read from Secret Manager, kept in this shell alone
AI_MODEL=""           # W2002 - the runtime model's name, from the metadata's ai-model-runtime-small (no default)
#  W2304 - SCHOLARLY RETRIEVAL (P10.5): the platform's SCHOLARLY_RETRIEVAL, false unless the machine's own metadata
#  turns it on (key scholarly-retrieval, read as ai-allow-external is). It is not the external model: it reads
#  published records, its first providers need no key, and it opens nothing to the public
SCHOLARLY=false
#  G156 - THE QUR'AN TEXT'S PUBLISHER: the platform's QURAN_TEXT_FETCH, false unless the machine's own metadata turns it
#  on (key quran-text-fetch, read as scholarly-retrieval is). Off, the pages show the texts the machine already keeps
QURAN_TEXT=false

#  W1263 - THE SEARCH SET-UP. The platform behind the front writes, for each name of the domain, a canonical address
#  and hreflang alternates on every page, and a sitemap and a robots.txt of its own (agentic_core/site_hosts.py).
#  start_front gives it the names as SITE_HOSTS, comma-separated, and as SITE_VERIFICATION the Search Console tokens
#  the machine's metadata gives (key site-verification: NAME=TOKEN pairs separated by spaces), which main reads and the
#  platform checks. Empty, as by default and when the drill sources this script, no verification tag is served.
SITE_VERIFICATION=""

#  W1258 - `docker run ARGUMENTS... IMAGE` for the platform, its external-model settings put before the image:
#  AI_ALLOW_EXTERNAL, and, when it is on, the key's variable by name alone (--env=NAME), which docker fills from its own
#  environment, exported in a subshell for that one run, so the key is never on a command line. Tracing is off here.
with_ai() {    # docker run ARGUMENTS... IMAGE
    { local trace=$- rc; set +x; } 2>/dev/null
    set -- "${@:1:$#-1}" --env=WS_MACHINE_ROLE=release "${!#}"    # W2008: the loop's sandbox never runs here
    set -- "${@:1:$#-1}" --env=SCHOLARLY_RETRIEVAL="$SCHOLARLY" "${!#}"    # W2304: the Owner's, from the metadata
    set -- "${@:1:$#-1}" --env=QURAN_TEXT_FETCH="$QURAN_TEXT" "${!#}"    # G156: the Owner's, from the metadata
    if [ "$AI_EXTERNAL" = "true" ] && [ -n "$AI_KEY_VAR" ] && [ -n "$AI_KEY" ]; then
        ( export "$AI_KEY_VAR=$AI_KEY"; "${@:1:$#-1}" --env=AI_ALLOW_EXTERNAL="$AI_EXTERNAL" --env="$AI_KEY_VAR" --env=WS_MODEL_RUNTIME_SMALL="$AI_MODEL" "${!#}" )
    else
        "${@:1:$#-1}" --env=AI_ALLOW_EXTERNAL=false "${!#}"
    fi
    rc=$?
    case "$trace" in *x*) set -x ;; esac
    return "$rc"
}

#  W1258 - the external model's key, read from Secret Manager with the machine's own service account: an access token
#  from the metadata server (instance/service-accounts/default/token), then the secret's latest version, GET
#  https://secretmanager.googleapis.com/v1/projects/PROJECT/secrets/NAME/versions/latest:access, whose payload.data is
#  the key in base64. The token reaches curl on its standard input, never its command line. On success AI_KEY holds
#  the key; on a failure it is empty and the log says why, never what the key or the token is. Tracing is off here.
read_ai_key() {    # PROJECT SECRET-NAME
    { local trace=$- token answer status body data said reason why read=1; set +x; } 2>/dev/null
    AI_KEY=""
    token=$(metadata instance/service-accounts/default/token | tr -d ' \t\r\n' \
        | sed -n 's|.*"access_token":"\([^"]*\)".*|\1|p')
    if [ -z "$token" ]; then
        log "the external model is off: the machine's service account gave no access token"
    else
        answer=$(printf 'Authorization: Bearer %s\n' "$token" | curl -sS -H @- -w '\n%{http_code}' \
            "https://secretmanager.googleapis.com/v1/projects/$1/secrets/$2/versions/latest:access")
        status=${answer##*$'\n'}
        body=${answer%"$status"}
        if [ "$status" = "000" ] || [ -z "$status" ]; then
            log "the external model is off: the secret $2 could not be read (no answer from Secret Manager)"
        elif [ "$status" != "200" ]; then
            #  an access-denied answer is an unreadable secret: its status and reason are said, in plain words where
            #  Google's error reasons give them (google/api/error_reason.proto)
            body=$(printf '%s' "$body" | tr -d ' \t\r\n')
            said=$(printf '%s' "$body" | sed -n 's|.*"status":"\([A-Z_]*\)".*|\1|p')
            reason=$(printf '%s' "$body" | sed -n 's|.*"reason":"\([A-Z_]*\)".*|\1|p')
            case "$reason:$status" in
                ACCESS_TOKEN_SCOPE_INSUFFICIENT:*) why="the machine's access scopes do not include cloud-platform" ;;
                SERVICE_DISABLED:*) why="the Secret Manager API is not enabled in the project" ;;
                *:403) why="the machine's service account may not read it (the Secret Accessor role on it)" ;;
                *:404) why="Secret Manager has no such secret, or no version of it" ;;
                *) why="" ;;
            esac
            log "the external model is off: the secret $2 could not be read (Secret Manager answered" \
                "$status${said:+ $said}${reason:+ $reason})${why:+: $why}"
        else
            data=$(printf '%s' "$body" | tr -d ' \t\r\n' | sed -n 's|.*"data":"\([A-Za-z0-9+/=_-]*\)".*|\1|p')
            AI_KEY=$(printf '%s' "$data" | base64 -d 2>/dev/null) || AI_KEY=""
            #  the line ending Enter leaves after a typed or pasted key is not the key: $( ) drops its newline, and this
            #  the carriage return a Windows terminal puts before it; a key of more than one line is still refused
            AI_KEY=${AI_KEY%$'\r'}
            if ! [[ "$AI_KEY" =~ ^[[:graph:]]+$ ]]; then
                AI_KEY=""
                log "the external model is off: the secret $2 holds no key (its latest version is empty, or is" \
                    "not one line of printable characters)"
            fi
        fi
    fi
    [ -n "$AI_KEY" ] && read=0
    case "$trace" in *x*) set -x ;; esac
    return "$read"
}

main() {
    prepare_disk "$DISK" || exit 1
    mkdir -p "$MNT"
    grep -qs " $MNT " /proc/mounts || mount -o discard,defaults "$DISK" "$MNT" || exit 1
    chown 1000:1000 "$MNT"    # the image's user, app, is uid 1000 (measured W1134)

    # This OS refuses incoming traffic by default. The VPC firewall rule (step 6, created at step 12) is what admits
    # ports 80 and 443 alone, and nothing answers on either until the machine has a domain and sign-in on (W1191).
    iptables -A INPUT -j ACCEPT
    iptables -A FORWARD -j ACCEPT

    local project tag image attrs domain="" auth=false external=false provider="" secret_name=""
    project=$(metadata project/project-id) || exit 1
    tag=$(metadata instance/attributes/image-tag) || { log "no image-tag in the machine's metadata: not started"; exit 1; }
    image="$REGION-docker.pkg.dev/$project/workstation/workstation:$tag"
    #  W1191 - "not set" is told apart from "not read": the keys are listed once, a key the list does not hold is
    #  unset, and a key it holds is read or the script stops, so a lost answer is never taken for "no domain" or
    #  for "sign-in off"
    attrs=$(metadata instance/attributes/) || { log "the machine's metadata could not be listed: not started, and" \
        "the running platform is left as it was"; exit 1; }
    if listed domain; then
        domain=$(metadata instance/attributes/domain) || { log "the machine's domain could not be read: not" \
            "started, and the running platform is left as it was"; exit 1; }
        domain=$(printf '%s' "$domain" | tr 'A-Z' 'a-z')    # none: no public port (W1191)
    fi
    #  W1250 - one name or several, each checked before anything running is stopped: one name that is not a host
    #  name refuses them all, and the log says which
    if [ -n "$domain" ]; then
        domain_names "$domain" || exit 1
        domain=$NAMES
    fi
    #  W1191 - SIGN-IN COMES FROM THE MACHINE'S OWN METADATA (key auth-enabled), never from the tree: true turns it
    #  on, unset or false leaves it off, and anything else is refused rather than guessed, with a domain or without
    if listed auth-enabled; then
        auth=$(metadata instance/attributes/auth-enabled) || { log "the machine's auth-enabled could not be read:" \
            "not started, and the running platform is left as it was"; exit 1; }
        auth=$(printf '%s' "$auth" | tr 'A-Z' 'a-z')
    fi
    case "$auth" in
        true) ;;
        ""|false) auth=false ;;
        *) log "the machine's auth-enabled is neither true nor false: not started, and the running platform is" \
               "left as it was"
           exit 1 ;;
    esac
    #  ...and the platform is served publicly only with its domain, HTTPS and sign-in on: a domain alone is refused,
    #  and an earlier front, if one runs, is left running as it was
    if [ -n "$domain" ] && [ "$auth" != "true" ]; then
        log "the machine has a domain but its metadata does not turn sign-in on (auth-enabled=true): nothing public is" \
            "started, and what is running, the front included if one runs, is left as it was"
        exit 1
    fi
    #  W1263 - the Search Console tokens (key site-verification), read with a domain only, as the other keys are read:
    #  a key the list holds is read or the script stops; the platform checks the value (docs/DEPLOYMENT.md step 12)
    if [ -n "$domain" ] && listed site-verification; then
        SITE_VERIFICATION=$(metadata instance/attributes/site-verification) || { log "the machine's site-verification" \
            "could not be read: not started, and the running platform is left as it was"; exit 1; }
    fi
    #  W1258 - THE EXTERNAL MODEL COMES FROM THE MACHINE'S OWN METADATA (key ai-allow-external), read as auth-enabled
    #  is: true turns it on, unset or false leaves it off, and anything else is refused. Turned on, the metadata names
    #  whose key it is (ai-key-provider) and the secret that holds it (ai-key-secret), each read or the script stops;
    #  the key is read from Secret Manager before anything running is stopped, and one that cannot be read leaves the
    #  external model off
    if listed ai-allow-external; then
        external=$(metadata instance/attributes/ai-allow-external) || { log "the machine's ai-allow-external could" \
            "not be read: not started, and the running platform is left as it was"; exit 1; }
        external=$(printf '%s' "$external" | tr 'A-Z' 'a-z')
    fi
    case "$external" in
        true) ;;
        ""|false) external=false ;;
        *) log "the machine's ai-allow-external is neither true nor false: not started, and the running platform" \
               "is left as it was"
           exit 1 ;;
    esac
    #  W2304 - SCHOLARLY RETRIEVAL FROM THE MACHINE'S OWN METADATA (key scholarly-retrieval), read as ai-allow-external
    #  is: true turns it on, unset or false leaves it off, and anything else is refused. On, each provider still needs
    #  the Owner's dated decision in the tree before anything is sent
    SCHOLARLY=false
    if listed scholarly-retrieval; then
        SCHOLARLY=$(metadata instance/attributes/scholarly-retrieval) || { log "the machine's scholarly-retrieval" \
            "could not be read: not started, and the running platform is left as it was"; exit 1; }
        SCHOLARLY=$(printf '%s' "$SCHOLARLY" | tr 'A-Z' 'a-z')
    fi
    case "$SCHOLARLY" in
        true) log "scholarly retrieval is on (the machine's scholarly-retrieval); each provider still needs the" \
                  "Owner's dated decision" ;;
        ""|false) SCHOLARLY=false ;;
        *) log "the machine's scholarly-retrieval is neither true nor false: not started, and the running platform" \
               "is left as it was"
           exit 1 ;;
    esac
    #  G156 - THE QUR'AN TEXT'S PUBLISHER, FROM THE MACHINE'S OWN METADATA (key quran-text-fetch), read the same way
    QURAN_TEXT=false
    if listed quran-text-fetch; then
        QURAN_TEXT=$(metadata instance/attributes/quran-text-fetch) || { log "the machine's quran-text-fetch could" \
            "not be read: not started, and the running platform is left as it was"; exit 1; }
        QURAN_TEXT=$(printf '%s' "$QURAN_TEXT" | tr 'A-Z' 'a-z')
    fi
    case "$QURAN_TEXT" in
        true) log "the Qur'an text's publisher is asked for a text not kept yet (the machine's quran-text-fetch)" ;;
        ""|false) QURAN_TEXT=false ;;
        *) log "the machine's quran-text-fetch is neither true nor false: not started, and the running platform is" \
               "left as it was"
           exit 1 ;;
    esac
    if [ "$external" = "true" ]; then
        if listed ai-key-provider; then
            provider=$(metadata instance/attributes/ai-key-provider) || { log "the machine's ai-key-provider could" \
                "not be read: not started, and the running platform is left as it was"; exit 1; }
            provider=$(printf '%s' "$provider" | tr 'A-Z' 'a-z')
        fi
        case "$provider" in
            anthropic) AI_KEY_VAR=ANTHROPIC_API_KEY ;;
            openai) AI_KEY_VAR=OPENAI_API_KEY ;;
            *) log "the machine's ai-key-provider is neither anthropic nor openai: not started, and the running" \
                   "platform is left as it was"
               exit 1 ;;
        esac
        #  W2002 (P7.2) - THE RUNTIME MODEL IS NAMED BY THE MACHINE'S METADATA (ai-model-runtime-small), never by a file
        #  in the tree, and has no default: with the external model on, absent, unreadable or not a model's name, the
        #  script stops before anything running is stopped, as for ai-key-provider
        if listed ai-model-runtime-small; then
            AI_MODEL=$(metadata instance/attributes/ai-model-runtime-small) || { log "the machine's" \
                "ai-model-runtime-small could not be read: not started, and the running platform is left as it was"
                exit 1; }
        fi
        if ! [[ "$AI_MODEL" =~ ^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,127}$ ]]; then
            log "the external model is on and the machine's ai-model-runtime-small does not name a model (absent," \
                "empty or not a model's name): not started, and the running platform is left as it was"
            exit 1
        fi
        if listed ai-key-secret; then
            secret_name=$(metadata instance/attributes/ai-key-secret) || { log "the machine's ai-key-secret could" \
                "not be read: not started, and the running platform is left as it was"; exit 1; }
        fi
        #  a provider's key pasted where the secret's name goes would pass the name check, and then be logged and sent
        #  in Secret Manager's address on curl's command line: both providers' keys begin sk-, and such a value is
        #  refused without being said (W1258's review)
        case "$secret_name" in
            sk-*) log "the machine's ai-key-secret looks like a provider's key, not a secret's name: not started, and" \
                      "the running platform is left as it was; take it out of the metadata and replace that key at" \
                      "its provider"
                  exit 1 ;;
        esac
        if ! [[ "$secret_name" =~ ^[A-Za-z0-9_-]{1,255}$ ]]; then
            log "the machine's ai-key-secret is not a Secret Manager secret's name: not started, and the running" \
                "platform is left as it was"
            exit 1
        fi
        if read_ai_key "$project" "$secret_name"; then
            AI_EXTERNAL=true
            log "the external model is on: $AI_KEY_VAR is read from the secret $secret_name"
        else
            AI_KEY_VAR=""
        fi
    fi
    #  W1258 - the registry sign-in below is the machine's own service account's, which docker-credential-gcr takes
    #  from the metadata server: Artifact Registry Reader on the repository and a scope that reads storage
    #  (cloud-platform does) are what it needs, on the default account or the dedicated one (docs/DEPLOYMENT.md step 13)

    export HOME=/home/appuser    # where the registry sign-in is kept
    docker-credential-gcr configure-docker --registries "$REGION-docker.pkg.dev" || exit 1
    docker pull "$image" || { log "the image $image could not be pulled: the running platform is left as it was"; exit 1; }
    if [ -n "$domain" ]; then
        docker image inspect "$CADDY_IMAGE" >/dev/null 2>&1 || docker pull "$CADDY_IMAGE" \
            || { log "the front's image could not be pulled: the running platform is left as it was"; exit 1; }
    fi
    docker stop caddy workstation || true
    docker rm caddy workstation || true
    if [ -n "$domain" ]; then
        start_front "$image" "$tag" "$domain" "$auth"
        return
    fi
    #  W1191 - NO DOMAIN, NO PUBLIC PORT: the platform listens on the machine's own 127.0.0.1 only, reached through
    #  an SSH tunnel from the Owner's port 8800 (docs/DEPLOYMENT.md, step 7). CORS_ORIGINS stops a page from another
    #  site reading its ordinary answers; WORKSTATION_PAGE_ORIGINS has the platform refuse a write or a stream socket
    #  from a page of any other origin, and any host name but the machine's own (W1202). Sign-in follows the
    #  metadata here too.
    with_ai docker run --name=workstation --restart=always --detach \
        --publish=127.0.0.1:8000:8000 --env=AUTH_ENABLED="$auth" --env=CORS_ORIGINS=http://localhost:8800 \
        --env=WORKSTATION_PAGE_ORIGINS=http://localhost:8800,http://127.0.0.1:8800 \
        --volume="$MNT":/app/data \
        --log-opt max-size=10m --log-opt max-file=3 \
        --label=app=workstation --label=image-tag="$tag" \
        "$image"
}

# Run, it starts the platform. Sourced (as test_w1134 does, with WORKSTATION_STARTUP_SOURCED=1), it only defines
# the steps above, so the disk step can be driven on its own against disk images, and main() and the front with
# docker, the metadata server and the host's firewall stood in for (test_w1191, test_w1250, test_w1258).
if [ "${WORKSTATION_STARTUP_SOURCED:-}" != "1" ] && [ "${BASH_SOURCE[0]}" = "$0" ]; then
    main "$@"
fi
