"""Local, generic school reminders. No student data or network service."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Lock

SCRIPTS = json.loads(Path(__file__).with_name("greeting.json").read_text(encoding="utf-8"))
VOICES = {"hi": "hi+f3", "gu": "gu+f3", "en": "en+f3"}
LOCK = Lock()


def paths(folder, lang):
    if lang not in VOICES:
        raise ValueError("Choose Hindi, Gujarati or English.")
    version = hashlib.sha256((SCRIPTS[lang]+VOICES[lang]).encode()).hexdigest()[:12]
    return folder / f"hanifa-{lang}.mp3", folder / f"auto-{lang}-{version}.mp3"


def source(folder, lang):
    custom, generated = paths(folder, lang)
    if custom.is_file():
        return "School recording"
    if generated.is_file():
        return "Saved synthetic voice"
    if shutil.which("espeak-ng") or (lang == "en" and shutil.which("ffmpeg")):
        return "Local synthesis on first play"
    return "Upload a recording or install eSpeak NG"


def write_file(path, audio):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(audio)
            out.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def encode(raw, fmt):
    if fmt not in ("mp3","wav"):
        raise ValueError("Use MP3 or WAV.")
    args = ["ffmpeg","-v","error","-nostdin","-protocol_whitelist","pipe","-f",fmt,
            "-i","pipe:0","-map","0:a:0","-map_metadata","-1","-vn","-t","61",
            "-ar","16000","-ac","1","-f","s16le","pipe:1"]
    pcm = subprocess.run(args,input=raw,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                         timeout=12,check=True).stdout
    if not 32000 <= len(pcm) <= 60*32000:
        raise ValueError("Choose a recording between 1 and 60 seconds.")
    return subprocess.run(["ffmpeg","-v","error","-f","s16le","-ar","16000","-ac","1",
                           "-i","pipe:0","-b:a","64k","-f","mp3","pipe:1"],
                          input=pcm,stdout=subprocess.PIPE,timeout=12,check=True).stdout


def synthesize(lang):
    if shutil.which("espeak-ng"):
        return subprocess.run(["espeak-ng","-v",VOICES[lang],"-s","145","--stdout","--stdin"],
                              input=SCRIPTS[lang].encode(),stdout=subprocess.PIPE,
                              timeout=15,check=True).stdout
    if lang != "en":
        raise FileNotFoundError("Install eSpeak NG for Hindi and Gujarati.")
    with tempfile.TemporaryDirectory() as folder:
        Path(folder,"speech.txt").write_text(SCRIPTS["en"])
        return subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                               "flite=textfile=speech.txt:voice=slt","-f","wav","pipe:1"],
                              cwd=folder,stdout=subprocess.PIPE,timeout=15,check=True).stdout


def read_voice(folder, lang):
    custom, generated = paths(folder, lang)
    with LOCK:
        if custom.is_file():
            return custom.read_bytes()
        if not generated.exists():
            write_file(generated, encode(synthesize(lang),"wav"))
        return generated.read_bytes()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("language", choices=[*VOICES,"all"], default="all", nargs="?")
    args = parser.parse_args()
    folder = Path(os.environ.get("FEE_DATA", Path(__file__).parent / "data"))
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    for code in (VOICES if args.language=="all" else [args.language]):
        print(code, len(read_voice(folder,code)), "bytes", source(folder,code))
