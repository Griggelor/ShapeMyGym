"""Startet ausschließlich einen eigenen Android-Emulator im temporären GitHub-Job."""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
APK = ROOT / "mobile/android/app/build/outputs/apk"
IMAGE = "system-images;android-35;google_apis;x86_64"
COMPONENT = "de.shapemygym.club.pilot.test/de.shapemygym.club.PilotInstrumentation"
PORT = 5554
SERIAL = f"emulator-{PORT}"


class Failure(Exception):
    """Nur feste Fehlerhinweise ausgeben. Keine Geräteprotokolle übernehmen."""


def require(condition, message):
    if not condition:
        raise Failure(message)


def command(args, timeout=15, *, env=None, data=None):
    result = subprocess.run(args, timeout=timeout, env=env, input=data, capture_output=True,
                            text=True, errors="replace", check=True)
    return result.stdout.strip()


def check_result(reply):
    # Der ADB-Prozess kann auch nach einem fehlgeschlagenen Test Exitcode 0 liefern.
    lines = reply.splitlines()
    status = [line for line in lines if line.startswith("INSTRUMENTATION_RESULT: smgStatus=")]
    codes = [line for line in lines if line.startswith("INSTRUMENTATION_CODE:")]
    if status != ["INSTRUMENTATION_RESULT: smgStatus=ok"] or codes != ["INSTRUMENTATION_CODE: -1"]:
        phase = next((s.split("=", 1)[1] for s in lines
                      if re.fullmatch(r"INSTRUMENTATION_RESULT: smgPhase=[A-Za-zÄÖÜäöüß -]{1,60}", s)), None)
        reasons = {"WEB_WAIT": "Webansicht erreichte den erwarteten Zustand nicht",
                   "WINDOW_WAIT": "Android-Fenster erreichte den erwarteten Zustand nicht",
                   "WEB_CALLBACK": "WebView antwortete nicht",
                   "CHECK": "Prüfwert abweichend",
                   "EXCEPTION": "Fehler in der Instrumentierung"}
        reason = next((message for code, message in reasons.items()
                       if "INSTRUMENTATION_RESULT: smgReason=" + code in lines), None)
        raise Failure("Geräteprobe fehlgeschlagen" + (" im Abschnitt " + phase if phase else "")
                      + (" · " + reason if reason else "") + ".")


@contextmanager
def emulator(sdk, work):
    name = "ShapeMyGym330"
    env = dict(os.environ, ANDROID_AVD_HOME=str(work), ANDROID_EMULATOR_HOME=str(work))
    manager = sdk / "cmdline-tools/latest/bin/avdmanager"
    command([manager, "create", "avd", "--name", name, "--package", IMAGE, "--device", "pixel_5"],
            timeout=60, env=env, data="no\n")
    adb = sdk / "platform-tools/adb"
    require(command([adb, "devices"]).splitlines() == ["List of devices attached"],
            "Die Probe benötigt einen frischen Runner ohne verbundene Geräte.")

    def device(*args, timeout=15):
        return command([adb, "-s", SERIAL, *args], timeout)

    args = [sdk / "emulator/emulator", "-avd", name, "-port", str(PORT), "-accel", "on",
            "-no-window", "-no-audio", "-no-snapshot", "-no-boot-anim", "-gpu", "swiftshader",
            "-camera-back", "none", "-camera-front", "none", "-cores", "2", "-memory", "2048"]
    with subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as process:
        try:
            deadline = time.monotonic() + 360
            while time.monotonic() < deadline:
                require(process.poll() is None, "Der Emulator wurde beim Start beendet.")
                try:
                    if device("shell", "getprop", "sys.boot_completed", timeout=5) == "1":
                        break
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                    pass
                time.sleep(2)
            else:
                raise Failure("Der Emulator wurde in sechs Minuten nicht betriebsbereit.")
            require(process.poll() is None and device("emu", "avd", "name").splitlines()[:1] == [name]
                    and device("shell", "getprop", "ro.kernel.qemu") == "1"
                    and device("shell", "getprop", "ro.build.version.sdk") == "35",
                    "Das Ziel ist nicht der erwartete Android-35-Emulator.")
            device("shell", "cmd", "connectivity", "airplane-mode", "enable")
            require(device("shell", "settings", "get", "global", "airplane_mode_on") == "1",
                    "Flugmodus nicht bestätigt.")
            yield device
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def main():
    require(os.getenv("RUNNER_ENVIRONMENT") == "github-hosted" and os.getenv("RUNNER_OS") == "Linux"
            and os.getenv("GITHUB_ACTIONS") == "true", "Nur im isolierten Linux-Job ausführen.")
    sdk = Path(os.environ["ANDROID_HOME"])
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"], prefix="smg-avd-") as directory:
        print("Android 35 · temporäres Testgerät starten", flush=True)
        with emulator(sdk, Path(directory)) as device:
            for path in (APK / "debug/app-debug.apk", APK / "androidTest/debug/app-debug-androidTest.apk"):
                require(device("install", "-t", path, timeout=90).endswith("Success"),
                        "Testpaket konnte nicht installiert werden.")
            print("Flugmodus bestätigt · Instrumentierung starten", flush=True)
            # Nur die Anzeige des eigenen AVD wecken. Keine Sperre entsperren.
            device("shell", "input", "keyevent", "KEYCODE_WAKEUP")
            check_result(device("shell", "am", "instrument", "-w", "-r", COMPONENT, timeout=240))
    print("ShapeMyGym Android-Pilot OK · Emulator beendet")


if __name__ == "__main__":
    try:
        main()
    except Failure as error:
        sys.exit(str(error))
    except subprocess.TimeoutExpired:
        sys.exit("Zeitlimit eines Android-Prüfschritts erreicht.")
    except (OSError, KeyError, subprocess.CalledProcessError):
        sys.exit("Android-Werkzeuge, Emulator und Testpakete prüfen.")
