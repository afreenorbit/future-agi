"""Replies in the style of a real phone call, written for this project in Hindi, Hinglish and English.

`practice` was used to choose wording and limits. `exam` was written before that and never used to change anything.
Label: alive, died, or unclear (the caller has not told us yet, so asking again is right).
"""

import json
from pathlib import Path

PRACTICE = """
alive|She went to the market this morning.
alive|वो तो सुबह खेत पर गई हैं
alive|हाँ, अभी सो रही हैं
alive|haan woh chai bana rahi hain
alive|उनकी सास गुज़री थीं, वो तो ठीक हैं
alive|She is sitting right here, wait
alive|अरे वो तो ज़िंदा हैं, मेरे सामने बैठी हैं
alive|bilkul theek hain, ghar par hi hain
alive|She's not dead! Who told you that?
alive|बीमार रहती हैं पर ज़िंदा हैं
alive|मैं ही कमला बोल रही हूँ
alive|dadi zinda hai, abhi khana kha rahi hai
alive|माँ जी मंदिर गई हैं, शाम को आएँगी
alive|He is fine, he is sleeping
alive|अभी बुलाता हूँ उनको
died|No madam, she expired in March
died|उनको गुज़रे दो साल हो गए
died|She passed away last year
died|वो तो नहीं रहीं
died|उनका देहांत हो गया
died|dadi guzar gayi pichle mahine
died|पिताजी का स्वर्गवास हो गया था जनवरी में
died|She is no more
died|वो चल बसीं
died|unki mrityu ho gayi hai do mahine pehle
died|हम उनका अंतिम संस्कार कर चुके हैं
died|My mother died in June
unclear|Who is this? Wrong number.
unclear|आप कौन बोल रहे हैं?
unclear|पता नहीं, बहुत दिन से देखा नहीं
unclear|Why do you want to know?
unclear|हैलो? आवाज़ नहीं आ रही
unclear|I heard she died but I am not sure
unclear|उनकी बहन की मौत हुई है
unclear|kaun kamla?
unclear|जी बोलिए
unclear|Her husband died last year
unclear|पैसे कब आएँगे?
unclear|hum log to sheher mein rehte hain, pata nahi
"""

EXAM = """
alive|वो आँगन में धूप सेंक रही हैं
alive|She is very much alive, she's having her tea
alive|हाँ हाँ, दादी ठीक हैं, बस घुटनों में दर्द है
alive|wo abhi nahane gayi hain
alive|ज़िंदा हैं भैया, किसने बोल दिया मर गईं?
alive|He is in the field, he will come in the evening
alive|अम्मा अस्पताल गई हैं दवाई लेने
alive|She can't walk now but she is alive
alive|haan ji main hi bol rahi hoon
alive|वो पूजा कर रही हैं, रुकिए बुलाती हूँ
alive|My grandmother? She is watching television
alive|पिताजी दुकान पर बैठे हैं
alive|unki tabiyat kharab hai lekin zinda hain
alive|वो मरी नहीं हैं, यहीं हैं
alive|She has gone to my sister's house for a few days
alive|दादा जी चाय पी रहे हैं
alive|मेरी सास बिल्कुल स्वस्थ हैं
alive|nahi nahi, wo to theek hain, mare to unke pati the
alive|He is old and weak, but he's still with us
alive|अभी तो खाना खाकर लेटी हैं
alive|She lives with me, she's at home right now
alive|जीवित हैं, कल ही बैंक गई थीं
alive|amma kheton mein kaam kar rahi hain
alive|Yes, he is alive
died|जी, वो अब इस दुनिया में नहीं हैं
died|She died three years ago
died|दादी तो पिछले साल गुज़र गईं
died|unka dehant ho chuka hai
died|मेरी माँ अब नहीं रहीं
died|He passed away in the hospital in August
died|उनकी मृत्यु नवंबर में हो गई थी
died|wo to mar gaye, do saal ho gaye
died|उनका निधन हो गया है
died|We lost him in the winter
died|अम्मा चल बसीं पिछले महीने
died|Sorry, she is not alive
died|पिताजी गुज़र गए बेटा
died|baba ka swargwas ho gaya
died|उनकी तेरहवीं भी हो गई
died|My father expired two months back
died|वो तो भगवान को प्यारी हो गईं
died|Grandma is gone, she died last week
died|बाबूजी का देहांत हुए छह महीने हो गए
died|unko guzre ek saal ho gaya
unclear|कौन बोल रहा है?
unclear|I don't live there anymore, ask my brother
unclear|उनके पति गुज़र गए थे
unclear|maine suna tha ki wo guzar gayi, pakka nahi pata
unclear|Is this about the pension?
unclear|हम ऐसे किसी को नहीं जानते
unclear|उनके बेटे से पूछिए
unclear|abhi busy hoon, baad mein phone karna
unclear|Her neighbour died last month
unclear|आप OTP तो नहीं माँगेंगे?
unclear|शायद नहीं रहीं, मुझे ठीक से मालूम नहीं
unclear|My buffalo died yesterday
unclear|हाँ बोलो
unclear|ye number to mera hai
unclear|She used to live next door
unclear|उनकी जेठानी की मौत हुई है, उनकी नहीं पता
"""


def rows(text):
    return [dict(zip(("label", "reply"), line.split("|", 1))) for line in text.strip().splitlines()]


if __name__ == "__main__":
    folder = Path(__file__).resolve().parents[1] / "data"
    for name, text in (("practice", PRACTICE), ("exam", EXAM)):
        out = rows(text)
        (folder / f"replies_{name}.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n", encoding="utf-8", newline="\n")
        print(name, len(out))
