# Weather configuration

The Conky weather cache scripts read local settings from
`~/.config/keiko-installer/weather.env` (or its XDG configuration equivalent).
They require Bash, curl and jq. Credentials must never be committed.

Copy the [example configuration](../installers/keiko-endeavouros/config/weather.env.example)
to the local configuration directory if it does not exist:

```bash
mkdir -p ~/.config/keiko-installer
if [ ! -e ~/.config/keiko-installer/weather.env ]; then
    install -m 600 "installers/keiko-endeavouros/config/weather.env.example" ~/.config/keiko-installer/weather.env
fi
chmod 600 ~/.config/keiko-installer/weather.env
```

Edit your local file using a text editor. Enter your own OpenWeather API key
and either both coordinates, a city ID, or a city name and country. Leave
unused location fields blank. Metric units preserve the existing Conky
Celsius labels. Coordinate-based requests are preferred; city ID and city
name requests are retained for existing configurations.

The script performs one HTTPS request and atomically updates
`~/.cache/weather.txt` only after a valid response. An absent key leaves the
cache unchanged. No request is made without a configured key.

The separate i3blocks `openweather` script continues to support its own local
config file and setup wizard. The [legacy i3 weather plugin](../dotfiles/i3/.config/i3/weather-plugin.sh) is now a cache-only compatibility adapter. It reads the same `~/.cache/weather.txt` as Conky and displays the recorded unit. Missing or malformed cache data produces a placeholder; old cache data is marked stale. Run it with `--refresh` to explicitly call the installed `~/.config/weather.sh`. It no longer reads `~/.owm-key` or tries IP geolocation. Configure a location in the local weather settings instead.

If a key has ever been committed, revoke or rotate it in your provider
account. Removing the key from the latest files does not remove it from
Git history. Do not copy secret values into issues, commits or logs.

- [OpenWeather current weather API](https://openweathermap.org/api/current)
- [GitHub: removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository)
