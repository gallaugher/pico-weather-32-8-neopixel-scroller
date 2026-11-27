# safemode.py — goes next to code.py on the CIRCUITPY drive.
#
# If CircuitPython itself crashes (a "hard fault"), the board restarts into
# "safe mode", where code.py does NOT run and the display just sits there
# showing whatever was last on it. CircuitPython runs this file when that
# happens, so we use it to restart normally instead.
#
# To get into safe mode on purpose (to stop everything and fix a file), plug
# the Pico in and then tap its BOOTSEL button within the first second (don't
# hold the button while plugging in - that opens the firmware drive instead).
# That kind of safe mode skips this file, so you can always get back in.
import microcontroller
import supervisor

if supervisor.runtime.safe_mode_reason != supervisor.SafeModeReason.PROGRAMMATIC:
    microcontroller.reset()
