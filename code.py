# code.py — Weather display for 32×8 NeoPixel matrix
import board
import time
import neopixel
import wifi
import socketpool
import ssl
import adafruit_requests
import rtc
import os
import microcontroller
import adafruit_ntp
from watchdog import WatchDogMode
from adafruit_pixel_framebuf import PixelFramebuffer, VERTICAL

# === CONFIGURATION ===
LATITUDE = 42.3226
LONGITUDE = -71.1654
CITY_NAME = "Chestnut Hill"
UPDATE_INTERVAL = 900  # 15 minutes between normal weather updates

# --- Reliability settings ---
RETRY_INTERVAL = 60    # after a failed update, try again in 1 minute
MAX_FAILURES = 5       # this many failed updates in a row -> restart the board
REQUEST_TIMEOUT = 3    # seconds to wait on the network before giving up.
                       # Keep this at 3 or less: the requests library quietly
                       # tries twice, and 2 tries must fit inside the watchdog.
WATCHDOG_TIMEOUT = 8   # seconds. 8 is the most a Pico allows.
RESTART_HOUR = 3       # restart once a day during this hour (Eastern). 3 = 3am
MAX_UPTIME = 25 * 3600 # backup: restart after 25 hours even if the clock never got set

# === HARDWARE SETUP ===
WIDTH = 32
HEIGHT = 8
NUM_PIXELS = WIDTH * HEIGHT

pixels = neopixel.NeoPixel(
    board.GP16,
    NUM_PIXELS,
    brightness=0.3,
    auto_write=False,
    pixel_order=neopixel.GRB
)

pixel_framebuf = PixelFramebuffer(
    pixels,
    width=WIDTH,
    height=HEIGHT,
    orientation=VERTICAL,
    reverse_x=False,
    reverse_y=False,
    alternating=True
)

# === WATCHDOG ===
# The watchdog is a hardware timer. If the code doesn't "feed" it at least
# once every WATCHDOG_TIMEOUT seconds, the Pico restarts itself. This is what
# rescues us if a network call hangs and never comes back.
watchdog = microcontroller.watchdog
watchdog_on = False

def start_watchdog():
    global watchdog_on
    watchdog.timeout = WATCHDOG_TIMEOUT
    watchdog.mode = WatchDogMode.RESET
    watchdog_on = True
    watchdog.feed()

def stop_watchdog():
    global watchdog_on
    watchdog_on = False
    try:
        watchdog.deinit()
    except Exception:
        try:
            watchdog.mode = None
        except Exception:
            pass

def feed():
    if watchdog_on:
        watchdog.feed()

def nap(seconds):
    """Like time.sleep(), but keeps feeding the watchdog while it waits."""
    for _ in range(int(seconds * 4)):
        feed()
        time.sleep(0.25)
    feed()

def restart(reason):
    print(f"RESTARTING: {reason}")
    time.sleep(1)  # give the message time to reach the serial console
    microcontroller.reset()

def uptime():
    """Whole seconds since the board started. Unlike time.monotonic(),
    this doesn't lose precision the longer the board runs."""
    return time.monotonic_ns() // 1000000000

# === DISPLAY ===
def scroll_text(text, color=0x00FF00, speed=0.01):
    print(f"Scrolling: {text} in color {hex(color)}")
    text_width = len(text) * 6
    for scroll_pos in range(text_width + WIDTH):
        feed()
        pixel_framebuf.fill(0x000000)
        pixel_framebuf.text(text, WIDTH - scroll_pos, 0, color)
        pixel_framebuf.display()
        # time.sleep(speed) # I stopped sleep - it seems there was enough delay in just the running of this code.

def show_status(msg, color=0xFFFF00):
    pixel_framebuf.fill(0x000000)
    pixel_framebuf.text(msg, 1, 0, color)
    pixel_framebuf.display()
    nap(2)

# === WIFI AND TIME SETUP ===
def connect_wifi(timeout):
    wifi.radio.connect(
        os.getenv('CIRCUITPY_WIFI_SSID'),
        os.getenv('CIRCUITPY_WIFI_PASSWORD'),
        timeout=timeout
    )

def clock_is_set():
    # Before a successful time sync the Pico thinks it's the year 2000 or so.
    return time.localtime().tm_year >= 2024

def sync_time():
    print("Syncing time...")
    try:
        feed()
        ntp = adafruit_ntp.NTP(pool, tz_offset=0, socket_timeout=5)
        rtc.RTC().datetime = ntp.datetime
        feed()
        print("UTC time synced successfully!")
    except Exception as e:
        print(f"Time sync failed: {e}")

print(f"Last reset reason: {microcontroller.cpu.reset_reason}")
print("Connecting to WiFi...")
try:
    connect_wifi(10)
except Exception as e:
    # No WiFi at power-up: show it, wait a bit, then restart and try again.
    print(f"WiFi connect failed: {e}")
    show_status("WIFI?", 0xFF0000)
    time.sleep(10)
    restart("no WiFi at startup")
print(f"Connected! IP: {wifi.radio.ipv4_address}")

pool = socketpool.SocketPool(wifi.radio)
requests = adafruit_requests.Session(pool, ssl.create_default_context())

start_watchdog()
sync_time()

# === UTILITIES ===
def nth_sunday(year, month, n):
    """Day of the month of the nth Sunday (n=1 is the first Sunday)."""
    first_of_month = time.localtime(time.mktime((year, month, 1, 0, 0, 0, 0, 0, -1)))
    # tm_wday counts Monday as 0 and Sunday as 6
    first_sunday = 1 + (6 - first_of_month.tm_wday) % 7
    return first_sunday + 7 * (n - 1)

def is_daylight_saving(utc_seconds, year):
    """US rule: daylight saving time runs from 2am on the second Sunday of
    March until 2am on the first Sunday of November."""
    # 2am Eastern Standard Time is 7:00 UTC
    start = time.mktime((year, 3, nth_sunday(year, 3, 2), 7, 0, 0, 0, 0, -1))
    # 2am Eastern Daylight Time is 6:00 UTC
    end = time.mktime((year, 11, nth_sunday(year, 11, 1), 6, 0, 0, 0, 0, -1))
    return start <= utc_seconds < end

def get_eastern_time():
    utc_time = time.localtime()
    utc_seconds = time.mktime(utc_time)
    offset_hours = -4 if is_daylight_saving(utc_seconds, utc_time.tm_year) else -5
    return time.localtime(utc_seconds + offset_hours * 3600)

def get_temp_color(temp):
    if temp >= 80: return 0xFF2200  # Bright red
    if temp >= 70: return 0xFFAA00  # Orange
    if temp >= 60: return 0xFFFF00  # Yellow
    if temp >= 50: return 0x00FF00  # Green
    if temp >= 40: return 0x00FFFF  # Cyan
    if temp >= 32: return 0x0088FF  # Light blue
    return 0x0044FF  # Deep blue

def simplify_weather_description(desc):
    desc = desc.lower()
    if 'clear' in desc or 'sun' in desc: return 'sunny'
    if 'cloud' in desc: return 'cloudy'
    if 'rain' in desc or 'drizzle' in desc: return 'rainy'
    if 'snow' in desc: return 'snowy'
    if 'thunder' in desc or 'storm' in desc: return 'stormy'
    if 'fog' in desc or 'mist' in desc: return 'foggy'
    return 'changing'

def get_weather():
    """Returns a dict of weather data, or None if anything at all went wrong."""
    url = f"http://api.openweathermap.org/data/2.5/weather?lat={LATITUDE}&lon={LONGITUDE}&appid={os.getenv('OPENWEATHER_TOKEN')}&units=imperial"
    try:
        # If WiFi dropped since the last update, get it back first.
        if not wifi.radio.connected:
            print("WiFi dropped - reconnecting...")
            feed()
            connect_wifi(5)
            print("WiFi reconnected.")

        # If the time sync failed at startup, try again now.
        if not clock_is_set():
            sync_time()

        print("Fetching weather data...")
        feed()
        # "with" guarantees the connection is closed, even when there's an error.
        # timeout= makes a stalled request give up instead of waiting forever.
        with requests.get(url, headers={"Connection": "close"}, timeout=REQUEST_TIMEOUT) as response:
            feed()
            if response.status_code != 200:
                print(f"API Error: {response.status_code}")
                return None
            data = response.json()
        feed()

        temp = round(data['main']['temp'])
        description = data['weather'][0]['description']

        time_str = None
        if clock_is_set():
            eastern_time = get_eastern_time()
            hour = eastern_time.tm_hour
            minute = eastern_time.tm_min
            am_pm = "am" if hour < 12 else "pm"
            hour = 12 if hour == 0 else (hour - 12 if hour > 12 else hour)
            time_str = f"{hour}:{minute:02d}{am_pm}"

        print(f"{time_str} - {temp}F - {description}")
        return {
            'temp': temp,
            'description': description,
            'time': time_str
        }

    except Exception as e:
        print(f"Weather fetch error: {e}")
        return None

def create_weather_message(data):
    if not data:
        return "Weather data unavailable "
    temp = data['temp']
    simple = simplify_weather_description(data['description'])
    if data['time']:
        return f"{data['time']}-It's {temp} & {simple} in {CITY_NAME} "
    return f"It's {temp} & {simple} in {CITY_NAME} "  # clock not set yet, so skip the time

def check_daily_restart():
    up = uptime()
    if up > MAX_UPTIME:
        restart("up more than 25 hours")
    # "up > 3600" stops us from restarting over and over during the 3am hour.
    if up > 3600 and clock_is_set() and get_eastern_time().tm_hour == RESTART_HOUR:
        restart("daily restart")

# === MAIN LOOP ===
def main():
    print("Weather Display Starting...")
    show_status("WIFI OK", 0x00FF00)

    weather_data = None
    next_update = 0  # uptime (in seconds) when we should next fetch weather
    failures = 0     # failed updates in a row

    while True:
        try:
            feed()
            check_daily_restart()

            if uptime() >= next_update:
                show_status("UPDATE", 0x0000FF)
                new_data = get_weather()

                if new_data:
                    weather_data = new_data
                    failures = 0
                    next_update = uptime() + UPDATE_INTERVAL
                else:
                    # Keep showing the last good reading (its time stamp shows
                    # how old it is) and try again in a minute.
                    failures += 1
                    print(f"Update failed ({failures} of {MAX_FAILURES})")
                    show_status("ERROR", 0xFF0000)
                    if failures >= MAX_FAILURES:
                        restart("too many failed updates in a row")
                    next_update = uptime() + RETRY_INTERVAL

            msg = create_weather_message(weather_data)
            color = get_temp_color(weather_data['temp']) if weather_data else 0xFFFFFF
            scroll_text(msg, color)
            nap(1)

        except KeyboardInterrupt:
            print("Stopped by user.")
            break
        except Exception as e:
            print(f"Main loop error: {e}")
            show_status("ERROR", 0xFF0000)
            nap(5)

    stop_watchdog()
    pixel_framebuf.fill(0x000000)
    pixel_framebuf.display()

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # Anything that slips past main() would otherwise leave the display
        # dead until someone unplugged it. Restart instead.
        print(f"Fatal error: {e}")
        nap(10)
        restart("fatal error")
