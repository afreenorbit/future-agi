"""Download what Still Here runs on, once. Every file is pinned to a version and checked against its fingerprint.

    python get_ready.py             TrajectDB (73 MB) and the language model (3.4 GB)
    python get_ready.py --light     TrajectDB only; replies are then understood with the word list alone
    python get_ready.py --omega     only Omega (Node packages, 59 MB). The two commands above fetch it too, if Node is there
    python get_ready.py --voice     only the agent's voice and ears, for a call to a second phone (1.1 GB to download, 330 MB kept)
                                    first: pip install -r requirements-voice.txt

Files go to ~/.still-here, or to STILLHERE_HOME. Nothing is sent anywhere.
"""

import hashlib
import io
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

HOME = Path(os.environ.get("STILLHERE_HOME", Path.home() / ".still-here"))
MODEL = ("https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf/resolve/675cff42a74c774d6cb76f76d8eacb49b48c9b93/gemma-4-E2B_q4_0-it.gguf", "fa401b55b07ee70a54c6dae3903c783a6e65064312529ea57175cb5f8dec6634")
LLAMA = "https://github.com/ggml-org/llama.cpp/releases/download/b13710/llama-b13710-bin-"
RUNNERS = {
    ("Windows", "amd64"): ("win-cpu-x64.zip", "bcb60afc6f5d6ef4bb534fc150429d91862a2d1596aa6a7994a03464664593b8"),
    ("Windows", "arm64"): ("win-cpu-arm64.zip", "0f5475e2d74f1dfc12b3f5814426c0c7ec2c2e696717a6af470192e1300b06e7"),
    ("Linux", "amd64"): ("ubuntu-x64.tar.gz", "6ba5cdcfdaba4168a839c376a87619314eaa0fa2722d8e2653572556d8387c1c"),
    ("Linux", "arm64"): ("ubuntu-arm64.tar.gz", "e589a316a56925268b60adb13f9516f9f0a1d737b3175d5050fd1c925c70b8d8"),
    ("Darwin", "arm64"): ("macos-arm64.tar.gz", "b7230e12bf630c17c6a152aed77c5c9f9e2e154203013c0e54d5c1be7febb55d"),
}
CLIENT = ("https://raw.githubusercontent.com/future-agi/trajectdb/v1.12.0/sdk/python/trajectdb.py", "262fc5ab79d56617ea7b234e491240c8ca1c2ecddfbbf04b326c5b4bd48cc8e4")
RELEASE = "https://github.com/future-agi/trajectdb/releases/download/v1.12.0/trajectdb-v1.12.0-"
PROGRAMS = {
    ("Windows", "amd64"): ("windows-amd64.zip", "d485fa45c404a750e660af04033b1b44a0a4876b4e9b4f8320d03727722458ef"),
    ("Linux", "amd64"): ("linux-amd64.tar.gz", "e7ba1e628add53450616b94f78d1e763bd42b2c7a728671a87030e819aedda61"),
    ("Linux", "arm64"): ("linux-arm64.tar.gz", "f4ae583b56bcfc0eb3b1786f9a3d13b9ff0ab816468575e6c782b7c367221e22"),
    ("Darwin", "arm64"): ("darwin-arm64.tar.gz", "492ffeede40cdafde3385adcb7831be2cdbd55a1d3d768426e5e1c7878a4586e"),
}

KOKORO = "https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/resolve/1939ad2a8e416c0acfeecc08a694d14ef25f2231/"
VOICE = {
    "onnx/model_quantized.onnx": "fbae9257e1e05ffc727e951ef9b9c98418e6d79f1c9b6b13bd59f5c9028a1478",
    "voices/hf_beta.bin": "cd83ae0bb9b2e4e4fb92b4973bd8d1822ca0036d3c498bf4fc89aa8e33917cc7",
    "tokenizer.json": "77a02c8e164413299b4b4c403b14f8e0e1c1b727db4d46a09d6327b861060a34",
}
WHISPER = "https://huggingface.co/vasista22/whisper-hindi-small/resolve/fb4a24afc20c42906deed31c3689e4be31da41fe/"
EARS = {
    "added_tokens.json": "5687ef031827f4c9fa3e7cbdd7fd915de0d6c7c6416463a28c63cbe1cf99a07a",
    "config.json": "62e4df45b37c4a4edec274bf54a8e634be9949a2508f16ef35deb63ac8a6878e",
    "generation_config.json": "4b29269d449f2c19d43cfc8ab4a97d52e13cfa55318f24965a3e99d88e6bd336",
    "merges.txt": "78f27f801feb4283ae969d4cadacb28fc051b655647402b1a252c7079ea11c46",
    "normalizer.json": "bf1c507dc8724ca9cf9903640dacfb69dae2f00edee4f21ceba106a7392f26dd",
    "preprocessor_config.json": "9b5cd03a36fbb8a627c64d98a5b5b126ead95a77720723944487311f0110b666",
    "pytorch_model.bin": "a19127581a96928c53cc8322249610df2cd59c59e6d06a707d9b1a1b9b25e2d9",
    "special_tokens_map.json": "87870d95726faac1641b583cbbb6d8a0c22deab726bcaeac9bb06c350bc638b1",
    "tokenizer_config.json": "96517041b75e6037309356564e6038c9f94554e140d1c3495ae64ab4ef6f006f",
    "vocab.json": "e2aa043ef015641d363d8288e7c241c85e36a5c761fb303598e0710233344387",
}
WORDS = ("https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/tokenizer.json", "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab")


def fingerprint(file: Path) -> str:
    seen = hashlib.sha256()
    with open(file, "rb") as f:                     # in pieces, because the language model is larger than some computers' memory
        while block := f.read(1 << 22):
            seen.update(block)
    return seen.hexdigest()


def here(table: dict) -> tuple[str, str] | None:
    machine = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(platform.machine().lower(), "")
    return table.get((platform.system(), machine))


def fetch(url: str, want: str, to: Path) -> None:
    if to.exists() and fingerprint(to) == want:
        print("  already here:", to.name)
        return
    to.parent.mkdir(parents=True, exist_ok=True)
    part, seen, done = to.with_suffix(to.suffix + ".part"), hashlib.sha256(), 0
    with urllib.request.urlopen(url, timeout=60) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        while block := r.read(1 << 20):
            f.write(block)
            seen.update(block)
            done += len(block)
            print(f"\r  {to.name}: {done >> 20} of {total >> 20 or '?'} MB", end="", flush=True)
    print()
    if seen.hexdigest() != want:
        part.unlink()
        raise SystemExit(f"{to.name} is not the file we expected, so it was deleted. Please try again.")
    part.replace(to)


def trajectdb() -> None:
    found = here(PROGRAMS)
    if not found:
        raise SystemExit("TrajectDB has no ready-made download for this computer. Set STILLHERE_MEMORY=in-process to run without it.")
    folder, exe = HOME / "trajectdb", "trajectdb.exe" if platform.system() == "Windows" else "trajectdb"
    fetch(*CLIENT, folder / "trajectdb.py")
    if (folder / exe).exists():
        print("  already here:", exe)
        return
    pack = folder / found[0]
    fetch(RELEASE + found[0], found[1], pack)
    data = pack.read_bytes()
    if pack.suffix == ".zip":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            program = z.read(next(n for n in z.namelist() if n.split("/")[-1] == exe))
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            program = t.extractfile(next(m for m in t.getmembers() if m.isfile() and m.name.split("/")[-1] == exe)).read()
    (folder / exe).write_bytes(program)             # only the program itself is taken out of the archive
    (folder / exe).chmod(0o755)
    pack.unlink()


def language_model() -> None:
    """Google's Gemma 4 E2B, and llama.cpp, the small program that runs it."""
    found, folder = here(RUNNERS), HOME / "llm"
    if not found:
        print("  There is no ready-made llama.cpp for this computer. Replies will be understood with the word list alone.")
        return
    if any((folder / "bin").rglob("llama-server*")):
        print("  already here: llama.cpp")
    else:
        pack = folder / found[0]
        fetch(LLAMA + found[0], found[1], pack)
        (folder / "bin").mkdir(parents=True, exist_ok=True)
        if pack.suffix == ".zip":
            with zipfile.ZipFile(pack) as z:
                z.extractall(folder / "bin")
        else:
            with tarfile.open(pack) as t:
                t.extractall(folder / "bin", filter="data")
        pack.unlink()
    fetch(*MODEL, folder / "models" / "gemma-4-e2b.gguf")
    try:
        from stillhere.listener import Listener
    except ImportError:                             # the image for the simulator gets the agent's own files later
        return
    print("  The language model reads its instructions. This takes about a minute, and only once.")
    Listener().close()                              # what it made of them is kept, so that after a stop it is back in seconds


def voice() -> None:
    """The voice, and a Hindi speech recogniser rewritten into a small, fast form that runs without a graphics card."""
    folder = HOME / "voice"
    for name, want in VOICE.items():
        fetch(KOKORO + name, want, folder / name.split("/")[-1])
    ears = folder / "whisper-hindi"
    if (ears / "model.bin").exists():
        print("  already here: whisper-hindi")
        return
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
        from ctranslate2.converters import TransformersConverter
    except ImportError as e:
        raise SystemExit("Please run this first: pip install -r requirements-voice.txt") from e
    source, part = folder / "whisper-source", folder / "whisper-part"
    for name, want in EARS.items():
        fetch(WHISPER + name, want, source / name)
    print("  Making it smaller. This takes about a minute.")
    TransformersConverter(str(source)).convert(str(part), quantization="int8", force=True)
    fetch(*WORDS, part / "tokenizer.json")
    part.replace(ears)
    for name in EARS:                               # one gigabyte that is not needed any more
        (source / name).unlink()
    source.rmdir()


def omega():
    """The program that runs a whole job and goes on after a stop. It is a Node package, so it needs Node."""
    folder = Path(__file__).parent / "omega"
    node, npm = shutil.which("node"), shutil.which("npm")
    version = tuple(int(x) for x in subprocess.run([node, "-v"], capture_output=True, text=True).stdout.strip("v\n").split(".")[:2]) if node else (0, 0)
    if version < (22, 18) or not npm:
        return print("  Omega needs Node 22.18 or newer, from https://nodejs.org. Install it and run: python get_ready.py --omega\n  Until then everything works except giving the agent a whole list.")
    if all((folder / "node_modules" / p / "package.json").exists() for p in ("@future-agi/omega-core", "esbuild")):
        print("  Omega is here already.")
    else:
        print("  Fetching Omega, exactly the versions in omega/package-lock.json")
        subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=folder, check=True)
    one_file(folder, node)


def one_file(folder: Path, node: str) -> None:
    """Omega is more than two thousand small files, and reading them takes seconds. As one file it is back at work much sooner after a stop."""
    to = folder / "node_modules/.still-here/desk.mjs"
    part = to.with_suffix(".part")
    head = "import{createRequire as still_here_require}from'node:module';const require=still_here_require(import.meta.url);"
    done = subprocess.run([node, "node_modules/esbuild/bin/esbuild", "desk.ts", "--bundle", "--platform=node", "--format=esm", "--target=node22", f"--banner:js={head}", f"--outfile={part}", "--log-level=error"], cwd=folder)
    if done.returncode:
        to.unlink(missing_ok=True)
        return print("  Omega could not be put into one file. It works all the same, and is back a few seconds later after a stop.")
    part.replace(to)
    print("  Omega is ready, in one file.")


if __name__ == "__main__":
    print("Getting ready in", HOME)
    if "--voice" in sys.argv:
        voice()
        raise SystemExit("The voice is ready. Next: python run.py, then open /phone on the second phone.")
    if "--omega" in sys.argv:
        omega()
        raise SystemExit
    if "--no-trajectdb" not in sys.argv:                # that is the small image for the simulator, which needs neither
        trajectdb()
        omega()
    if "--light" not in sys.argv:
        language_model()
    print("Ready. Next: python run.py")
