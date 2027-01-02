# Practice calls with real people

Real people act a made-up family, in their own words. This shows how the agent does with people, and not only with callers that an AI wrote. It does **not** count as a real pensioner or a real family, and we never say so.

## Who to ask

Five to ten grown-ups who speak Hindi or English at home. Older people and people who seldom use computers are the most useful. Nobody needs to know how the project works, and it is better if they do not.

## The easiest way: you type for them

1. Start the app with `python run.py` and open http://127.0.0.1:8090/practice.
2. Phone or sit with one person. Read them the note, and tick it only if they agree. Give them a code such as V1, never their name.
3. Let them choose a card. [All cards on paper](http://127.0.0.1:8090/practice/cards) can be printed or sent as a PDF.
4. Read out what the computer says. Type **exactly** what they answer: every word, also "umm", also the mistakes. Do not help, and do not make it tidier.
5. At the end they answer three short questions before they see what the computer wrote. Two or three cards for each person are plenty.

## If they can sit at the screen

They type for themselves. Nothing else changes.

## If they want to speak

The app speaks and listens by itself after `python get_ready.py --voice`. The browser needs the microphone. On an Android phone, connect the cable as in [phone.md](phone.md), run `adb reverse tcp:8090 tcp:8090`, and open http://localhost:8090/practice on the phone. Press "Turn on sound and microphone". Typing keeps working.

## Afterwards

```
python experiments/volunteers.py            the count, and every call that went wrong, word by word
python experiments/volunteers.py --save     writes results/volunteers.json and data/volunteer_calls.jsonl
```

What is right was written down for every card before anybody played it: `data/role_cards.json`. **right** means the agent ended as the card says. **visit** means that it did not know, said so, and would send an officer. **wrong** means it wrote down something that is not so. We show all three, and no call is left out.

What is kept: the words, the card, the code, the language. Not kept: names and sound. The calls stay on this computer, in `~/.still-here/practice`, until you save them into the project. A volunteer can delete a call at its end, or later by asking you for the file with their code.

Some people type a real name by habit. Read the saved calls once before you push them.

## Other things only a person can do

- [Every Hindi sentence on one sheet](hindi-sentences.csv), for a native speaker. The ones about danger and death come first.
- [Questions for a pensioner or an official](questions.md)
