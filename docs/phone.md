# A call you can hear

The app can ring a second screen. The agent speaks Hindi aloud, listens, and the officer's screen shows the call as it happens. Everything runs on your computer, and the sound is not kept.

## Set it up once

```
pip install -r requirements-voice.txt
python get_ready.py --voice
```

This downloads the voice (Kokoro) and the ears (a Hindi speech recogniser from IIT Madras), 1.1 GB, and keeps 330 MB.

## On one computer

1. Run `python run.py` and open http://127.0.0.1:8090.
2. Open http://127.0.0.1:8090/phone in a second window. This is the family's phone.
3. On the case desk, open a case, check the records, and press **Ring the phone**.
4. Answer in the second window and speak when the agent stops. It listens until you pause. You can also type, or press 1, 2 or 3 when the agent offers it.

## On an Android phone

A browser gives a page the microphone only on a safe address, and `localhost` counts as one. A USB cable makes the phone's `localhost` point to your computer.

1. On the phone, turn on USB debugging. Connect the cable and allow the computer.
2. With Android's platform tools installed, run `adb reverse tcp:8090 tcp:8090`.
3. Open http://localhost:8090/phone in Chrome on the phone, and allow the microphone.

**We have tried this between two windows on one computer, not yet on a phone.**

## What to expect

The recogniser gets about 30 in 100 words wrong on real village phone calls. A bare “हाँ” (yes) is the hardest, so answer in a few words: “हाँ, सही है”. The agent reads back what it will write. If it does not understand, it tells you which words to say and offers the buttons, which cannot be misheard.
