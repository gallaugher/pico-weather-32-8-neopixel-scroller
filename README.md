# pico-weather-32-8-neopixel-scroller
Raspberry Pi Pico 2w on Wi-Fi. Get weather, scroll on a 32x8 display

<img width="800" height="461" alt="pico weather" src="https://github.com/user-attachments/assets/6c3e39c9-cc61-42a0-b2f1-2bb5730de873" />

## Hardware
Board: Pico2W
Display: Any 32x8 NeoPixel-standard or equiv (WS2812B standard - 3 pin for power/signal/ground)

| Display | Pico 2W |
|---|---|
| Power | VBUS |
| Ground | Any GND |
| Signal | GP16 |

## Files on CIRCUITPY
Copy all four of these files from this repo to the top level of the CIRCUITPY drive (not inside a folder):

| File | What it does |
|---|---|
| `code.py` | The weather scroller |
| `safemode.py` | Restarts the board if CircuitPython crashes into safe mode (otherwise the display would sit frozen) |
| `settings.toml` | Wi-Fi name, Wi-Fi password, and OpenWeather key (see below) |
| `font5x8.bin` | The font used to draw the text. **The code will not run without it**, and it must sit right next to `code.py` |

Libraries needed in the `lib` folder (from the Adafruit CircuitPython bundle):
`neopixel`, `adafruit_pixel_framebuf`, `adafruit_framebuf`, `adafruit_led_animation`, `adafruit_requests`, `adafruit_connection_manager`, `adafruit_ntp`

## Setup
Make sure any new device has the MAC address approved at helix.bc.edu
Settings file assumes "BostonCollege" network
Code assumes weather is for Chestnut Hill 02467. To change location, edit `LATITUDE`, `LONGITUDE`, and `CITY_NAME` at the top of `code.py`.

`settings.toml` needs these three lines (get a free key at openweathermap.org):

```toml
CIRCUITPY_WIFI_SSID = "BostonCollege"
CIRCUITPY_WIFI_PASSWORD = ""
OPENWEATHER_TOKEN = "your-openweather-api-key"
```

The password is left blank for "BostonCollege". On a different network, put in that network's name and password.

Don't post a `settings.toml` with a real password or key to GitHub.

## What you'll see on the display
| Display shows | What it means |
|---|---|
| WIFI OK | Just started up and connected to Wi-Fi |
| UPDATE | Getting new weather (every 15 minutes) |
| Scrolling message | Time of the last reading, temperature, and conditions. Text color changes with temperature (blue = cold, green = mild, red = hot) |
| ERROR | The last weather update failed. It keeps scrolling the last good reading and tries again in 1 minute |
| WIFI? | Couldn't connect to Wi-Fi at startup. It restarts and keeps trying until Wi-Fi is back |
| Weather data unavailable | No good reading yet since it started |

The time is shown in US Eastern time and switches to and from daylight saving time automatically.

## Built to run unattended
Earlier versions would occasionally freeze on the word UPDATE. This version recovers by itself:

- **Watchdog timer** - if the code ever stops responding (for example, a network request that never comes back), the Pico restarts itself after 8 seconds.
- **Failed updates** - retried every minute. After 5 failures in a row the board restarts.
- **Dropped Wi-Fi** - reconnects before the next update.
- **Daily restart** - the board restarts once during the 3am hour (Eastern) to re-sync the clock and start fresh.
- **Safe mode** - `safemode.py` restarts the board if CircuitPython itself crashes.

These can be adjusted in the "Reliability settings" at the top of `code.py`.

## Troubleshooting
- The first line printed to the serial console is `Last reset reason`. If it says `WATCHDOG`, the watchdog timer restarted the board.
- If the board keeps restarting and you need it to stop so you can fix a file: plug it in, then tap the BOOTSEL button within the first second (don't hold the button while plugging in). This starts safe mode, where no code runs.
- An error mentioning `font5x8.bin` means that file is missing from the CIRCUITPY drive. Copy it from this repo.
- No Wi-Fi on campus? Check that the board's MAC address is approved at helix.bc.edu.
