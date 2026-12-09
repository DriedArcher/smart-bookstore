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


class Speaker:
    def __init__(self, platform=None, which=shutil.which, popen=subprocess.Popen):
        self.platform = platform or sys.platform
        self.which = which
        self.popen = popen
        self.proc = None

    def command(self, text):
        if self.platform == "darwin" and self.which("say"):
            return ["say", text]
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
