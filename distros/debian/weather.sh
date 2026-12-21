#!/usr/bin/env bash
# Keiko Linux Lab - current weather cache for Conky.
# Modernized 2026-12-20: load credentials locally, use TLS and JSON parsing,
# and replace the old cache only after a successful complete API response.
set -euo pipefail
umask 077

config_dir="${XDG_CONFIG_HOME:-$HOME/.config}"
config_file="$config_dir/keiko-installer/weather.env"

# Reuse the existing installer's local configuration convention.
if [[ -f "$config_file" ]]; then
    # shellcheck source=/dev/null
    source "$config_file"
elif [[ "$config_dir" != "$HOME/.config" && -f "$HOME/.config/keiko-installer/weather.env" ]]; then
    # shellcheck source=/dev/null
    source "$HOME/.config/keiko-installer/weather.env"
fi

api_key="${OPENWEATHER_API_KEY:-}"
[[ -n "$api_key" ]] || exit 0
if [[ ! "$api_key" =~ ^[[:alnum:]]+$ ]]; then
    printf '%s\n' 'OpenWeather: invalid API key format.' >&2
    exit 1
fi

for cmd in curl jq; do
    command -v "$cmd" >/dev/null 2>&1 || {
        printf 'OpenWeather: missing dependency: %s\n' "$cmd" >&2
        exit 1
    }
done

# Coordinates are preferred by OpenWeather. Preserve compatibility with
# existing city ID and city-name configurations as an optional fallback.
units="${OPENWEATHER_UNITS:-metric}"
case "$units" in
    metric|imperial|standard) ;;
    kelvin) units=standard ;;
    *) printf '%s\n' 'OpenWeather: invalid units.' >&2; exit 1 ;;
esac
args=(--data-urlencode "units=$units" --data-urlencode "lang=${OPENWEATHER_LANG:-en}")
if [[ -n "${OPENWEATHER_LAT:-}" && -n "${OPENWEATHER_LON:-}" ]]; then
    args+=(--data-urlencode "lat=$OPENWEATHER_LAT" --data-urlencode "lon=$OPENWEATHER_LON")
elif [[ -n "${OPENWEATHER_CITY_ID:-}" ]]; then
    args+=(--data-urlencode "id=$OPENWEATHER_CITY_ID")
elif [[ -n "${OPENWEATHER_CITY:-}" ]]; then
    location="$OPENWEATHER_CITY"
    [[ -z "${OPENWEATHER_COUNTRY:-}" ]] || location+=",$OPENWEATHER_COUNTRY"
    args+=(--data-urlencode "q=$location")
else
    printf '%s\n' 'OpenWeather: configure coordinates, a city ID or a city name.' >&2
    exit 1
fi

# Feed the credential to curl through stdin so it is not in its argument list.
if ! data=$(printf 'data-urlencode = "appid=%s"\n' "$api_key" |
    curl --config - --silent --fail --connect-timeout 5 --max-time 15 \
        --get "${args[@]}" 'https://api.openweathermap.org/data/2.5/weather'); then
    printf '%s\n' 'OpenWeather: request failed; existing cache retained.' >&2
    exit 1
fi

# Conky's existing configurations read this exact path and field format.
cache_dir="$HOME/.cache"
mkdir -p -- "$cache_dir"
temp_file=$(mktemp "$cache_dir/weather.txt.XXXXXX")
trap 'rm -f -- "$temp_file"' EXIT
if ! jq -er '
    select((.cod | tostring) == "200" and (.main.temp | type) == "number") |
    "city>\(.name // "")",
    "country>\(.sys.country // "")",
    "temp>\(.main.temp)",
    "description>\(.weather[0].description // "")",
    "min>\(.main.temp_min // "")",
    "max>\(.main.temp_max // "")",
    "humidity>\(.main.humidity // "")",
    "pressure>\(.main.pressure // "")",
    "wind>\(.wind.speed // "")"
' <<< "$data" > "$temp_file"; then
    printf '%s\n' 'OpenWeather: invalid response; existing cache retained.' >&2
    exit 1
fi
printf 'units>%s\n' "$units" >> "$temp_file"
printf 'update>%s\n' "$(date '+%Y-%m-%d %H:%M:%S')" >> "$temp_file"
mv -f -- "$temp_file" "$cache_dir/weather.txt"
