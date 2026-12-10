import re
import shutil
import subprocess
import sys


def speakable(text, limit=1400):
    text = re.sub(r"[_*#]+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return cut[:end + 1] if end > limit // 2 else cut


NOVELTY = {"Albert", "Bad News", "Bahh", "Bells", "Boing", "Bubbles", "Cellos", "Deranged", "Good News", "Hysterical",
           "Jester", "Organ", "Pipe Organ", "Superstar", "Trinoids", "Whisper", "Wobble", "Zarvox", "Fred", "Junior",
           "Kathy", "Ralph", "Eddy", "Flo", "Grandma", "Grandpa", "Reed", "Rocko", "Sandy", "Shelley"}
VOICE_LINE = re.compile(r"^(.+?)\s{2,}([a-z]{2,3}_[A-Z]{2})\s+#")
RATES = {"Slow": 150, "Normal": 180, "Fast": 215}


def rankVoice(name):
    if "Premium" in name:
        return 0
    if "Enhanced" in name:
        return 1
    return 2 if name in ("Samantha", "Daniel", "Karen", "Moira", "Tessa") else 3


class Speaker:
    def __init__(self, platform=None, which=shutil.which, popen=subprocess.Popen, run=subprocess.run):
        self.platform = platform or sys.platform
        self.which = which
        self.popen = popen
        self.run = run
        self.proc = None
        self.voice = None
        self.rate = RATES["Normal"]

    def voices(self):
        if self.platform != "darwin" or not self.which("say"):
            return []
        try:
            out = self.run(["say", "-v", "?"], capture_output=True, text=True, timeout=10).stdout
        except Exception:
            return []
        names = []
        for line in out.splitlines():
            m = VOICE_LINE.match(line)
            if m and m.group(2).startswith("en_") and m.group(1).split(" (")[0] not in NOVELTY:
                names.append(m.group(1).strip())
        return sorted(set(names), key=lambda n: (rankVoice(n), n))

    def hasNaturalVoice(self):
        return any(rankVoice(v) < 2 for v in self.voices())

    def command(self, text):
        if self.platform == "darwin" and self.which("say"):
            cmd = ["say"]
            if self.voice:
                cmd += ["-v", self.voice]
            return cmd + ["-r", str(self.rate), text]
        if self.platform.startswith("win"):
            safe = text.replace("'", "''")
            return ["powershell", "-NoProfile", "-Command",
                    "Add-Type -AssemblyName System.Speech; "
                    f"(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{safe}')"]
        for tool in ("spd-say", "espeak"):
            if self.which(tool):
                return [tool, text]
        return None

    def available(self):
        return self.command("x") is not None

    def isSpeaking(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self, text):
        self.stop()
        text = speakable(text)
        cmd = self.command(text) if text else None
        if cmd is None:
            return False
        self.proc = self.popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True

    def stop(self):
        if self.isSpeaking():
            self.proc.terminate()
        self.proc = None
