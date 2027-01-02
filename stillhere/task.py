"""What does the officer want done, and for whom? One sentence in, a list of people out.

The words are read twice. Here, with a word list, which turns them into conditions and looks the people up. And by an Omega agent on the
language model of this computer (../omega/reader.ts), which fills in a short form about the same sentence. The agent can only add doubt:
where the two do not agree, the officer is asked.

Five rules keep a misread sentence from becoming work:
  * Nobody is named and no word means "everybody": it asks. It never takes that for the whole list.
  * A name or a place that is not on the list: it says so.
  * A number, or a word that chooses among people, that it cannot explain: it asks.
  * A wish it cannot follow, such as an hour or a language: it says so. It never drops one quietly.
  * The officer sees who is meant, and which words were not used, and only then presses Start.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date, timedelta
from difflib import SequenceMatcher

from .names import similarity
from .reader import digits

# ---- one word for each meaning. English, Hinglish and Hindi ----
SAME = {
    "all": "all every everyone everybody whole entire complete sab sabhi sabka sabki sabke sabko sare sara saare saara saari saron poora poori puri pura सब सभी सबका सबकी सबके सबको सारे सारी सारा पूरी पूरा पूरे हर har evry1 every1 evryone",
    "not": "not no nobody none never nothing without zero nil lacking lacks missing avoid don't dont dnt donot cannot doesn't doesnt didn't didnt isn't aren't hasn't haven't won't nahi nahin nahii nhi nai naa mat mt bina bagair नहीं नही मत न ना बिना बगैर बग़ैर",
    "phone": "phone phones phoned phoning telephone telephoning telephonic call calls called calling ring rings ringing fon phon foon fone kol kaul dial dialling फोन फ़ोन कॉल काल",
    "only": "only just sirf bas keval solely merely सिर्फ सिर्फ़ केवल बस",
    "record": "record records paper papers paperwork document documents documentation file files kagaz kagaj kaagaz kagzat kagzaat kaagzat dastavez dastavej dastaavez दस्तावेज अभिलेख कागजात रिकॉर्ड रिकार्ड पेपर पेपर्स डॉक्यूमेंट डॉक्यूमेंट्स कागज कागज़ काग़ज़ फाइल फ़ाइल",
    "cert": "certificate certificates cert certs certificat praman pramaan pramanpatra प्रमाण प्रमाणपत्र सर्टिफिकेट सर्टिफ़िकेट dc",
    "women": "woman women lady ladies female females widow widows grandmother grandmothers grandma grandmas granny grannies mahila mahilaon mahilaen mahilayen mahilaein mahilayein aurat aurten aurtein auraten auratein auraton vidhwa vidhva amma dadi लेडीज महिला महिलाएँ महिलाएं महिलाओं औरत औरतें औरतों विधवा विधवाओं",
    "men": "man men male males gents gent gentleman gentlemen grandfather grandfathers grandpa grandpas purush purushon mard mardon aadmi aadmiyon admi admiyon dada पुरुष पुरुषों मर्द मर्दों आदमी आदमियों",
    "years": "year years yr yrs yo saal sal saalo saalon varsh baras बरस साल सालों वर्ष",
    "age": "age aged ages umar umra umr old उम्र आयु",
    "months": "month months mahina mahine mahino mahinon maheene maah mahiney महीना महीने महीनों माह",
    "over": "over exceed exceeds above older more greater beyond past exceeding crossed upar uper oopar zyada jyada zyaada jyaada paar par badi bade bada ऊपर ज़्यादा ज्यादा अधिक पार बड़े बड़ी बड़ा",
    "under": "under below younger less fewer lower kam se_kam neeche niche chhote chote choti chhoti junior कम नीचे छोटे छोटी",
    "least": "least atleast minimum kamsekam",
    "born": "born birth birthyear janme janma janm janam janmi janmey paida जन्म जन्मे पैदा जन्मतिथि",
    "before": "before until till earlier prior pehle pahle phle पहले तक",
    "after": "after since later onwards baad ke_baad बाद",
    "between": "between beech बीच",
    "oldest": "oldest eldest elderly buzurg bujurg budhe budhi boodhe buddhe बुज़ुर्ग बुजुर्ग बूढ़े बूढे वृद्ध",
    "youngest": "youngest",
    "most": "most sabse सबसे",
    "longest": "longest lambe lamba लंबे",
    "first": "first top pehla pahla",
    "money": "money funds pension pensions payment payments dhanrashi raashi धनराशि राशि paisa paise paisaa amount arrears dues पैसा पैसे पेंशन पैंशन पेमेंट भुगतान रकम",
    "unpaid": "unpaid",
    "paid": "paid received getting mila mile milaa milta milti मिला मिले मिली मिलता मिलती",
    "marked": "struck marked mark declared flagged listed shown reported entered said bataya batya likha darj मृत मरा डेथ डेड मार्क मार्क्ड बताया दर्ज लिखा घोषित मृतक mrit marked_dead died dead death मृत्यु",
    "object": "object objection objections objecting deadline deadlines aapatti apatti expires expire expiring आपत्ति आपत्तियाँ आक्षेप",
    "last": "last final aakhri aakhiri akhri akhiri antim आख़िरी आखिरी आखरी अंतिम",
    "day": "day days date dates dated tarikh tareekh taareekh tarik din तारीख़ तारीख दिन",
    "today": "today aaj आज", "tomorrow": "tomorrow tmrw tmrow kal कल", "week": "week weeks hafte hafta हफ्ते हफ़्ते सप्ताह",
    "worker": "worker workers wrker karyakarta karyakartaa asha anganwadi वर्कर कार्यकर्ता आशा",
    "field": "field फील्ड फ़ील्ड",
    "match": "match matched matching matches automatic automatically automated auto database databases db computer computerised computerized aadhaar aadhar adhar data linked link milan डेटाबेस कंप्यूटर कम्प्यूटर आधार मिलान ऑटोमैटिक",
    "check": "check checked checks checking chek chk cheque verify verification verified jaanch janch jaanchna जाँच जांच चेक सत्यापन",
    "yearly": "yearly annual annually salana saalana varshik jeevan jivan सालाना वार्षिक जीवन life",
    "miss": "miss missed misses missing_check skipped chhoot chhut chut chuki chuk छूट चूक",
    "because": "because due owing basis reason account karan wajah vajah kaaran कारण वजह आधार_पर through via",
    "surname": "surname surnames lastname upnaam उपनाम",
    "village": "village villages gaon gaanv ganv gav gaav gaaon gram गाँव गांव गाँवों गांवों ग्राम",
    "except": "except excepting excluding exclude besides skip skipping leaving omit omitting ignore ignoring barring minus drop dropping chhod chod chhodkar chodkar chhodke छोड़ छोड़कर छोड छोडकर अलावा सिवाय alawa siwa siwaye",
    "plus": "plus additionally",
    "act": "ruka ruki ruke ruk atka atki atke रुका रुकी रुके अटका अटकी stop stopped stopping cancel restart resume restore release pay transfer approve sanction block unblock delete remove terminate close reopen refund disburse credit chalu shuru band bnd kaat kaato kat hata hatao jaari jari चालू बंद शुरू काट हटा जारी रोक डिलीट रिमूव कैंसिल कैंसल स्टॉप रीस्टार्ट rok roko",
    "do": "do kar karo kro kr karen kare karein kijiye kijiyega karna krna krdo kardo dena dijiye dijiyega de कर करो करें कीजिए करना दो दीजिए दें दे",
    "list": "list lists suchi soochi लिस्ट सूची",
    "people": "people person persons pensioner pensioners pentioner pensionbhogi pensiondhari beneficiary beneficiaries labharthi laabharthi hitgrahi vyakti लाभार्थी हितग्राही व्यक्ति पेंशनरों पेंशनर्स पेंशनधारी पेंशनधारियों पेंशनधारक पेंशनधारकों case cases name names folks log logon logo लोग लोगों पेंशनर पेंशनभोगी मामला मामले मामलों केस नाम naam anybody anyone somebody someone",
}
NUMBER = {w: n for n, words in enumerate(("", "one ek एक", "two do दो couple pair", "three teen tin तीन", "four char chaar चार", "five paanch panch पाँच पांच", "six chhah chhe chhah छह छः", "seven saat सात", "eight aath आठ", "nine nau नौ", "ten das दस",
                                          "eleven gyarah ग्यारह", "twelve barah dozen बारह")) for w in words.split()} | {"fifteen": 15, "twenty": 20, "bees": 20, "बीस": 20, "fifty": 50, "sixty": 60, "saath": 60, "साठ": 60, "seventy": 70,
          "sattar": 70, "सत्तर": 70, "eighty": 80, "assi": 80, "अस्सी": 80, "ninety": 90, "nabbe": 90, "नब्बे": 90}
MONTH = {w: n for n, words in enumerate(("", "january jan janvari जनवरी", "february feb farvari फरवरी फ़रवरी", "march मार्च", "april apr अप्रैल", "may मई", "june jun जून", "july jul जुलाई", "august aug अगस्त", "september sept sep सितंबर सितम्बर",
                                         "october oct अक्टूबर अक्तूबर", "november nov नवंबर नवम्बर", "december dec disambar दिसंबर दिसम्बर")) for w in words.split()}
# words that say nothing about who is meant
QUIET = set("""pata kiya likhe likha likhi gaye gayi gaya gae zinda jinda zindaa jeevit jivit lagao lagana lagaiye lagaao ne पता जीवित ज़िंदा जिंदा ज़िन्दा लगाइए लगाओ लगाएँ करके किया गया गए गई ने कि a an the of in on at to for from by with and or then than that those these this there who whom whose which what is are was were be been being have has had having does did done it its their his her him
 those them they our your you we me my i i'd i'll i'm am im sir madam mam ma'am dear hello hi please pls plz kindly also next now morning evening possible quickly fast soon asap urgently if whether so as up out into about still really actually order
 start starting begin beginning look looking go through get tell let know make sure need needs want wants wanted find finding take taking work working see show give bring handle sort process review ask asking contact confirm investigate
 family families home house household number numbers person's today's marked other others some any one ones both kind too very much many well thanks thank would could should will can may might must if when where how same rest
 ka ki ke ko se me mein mai hai hain ho hua hui hue tha thi the kya aur ya jo jin jinka jinki jinke jinko jinhe jinhein unke unki unka unko unhe un in inko inka wo woh vo ye yeh is us isko usko uska uski uske wale wali walon wala walo
 karke dekho dekh dekhna dekhne dekhiye dekhlo lo lena lijiye nikalo nikaal nikal bhi hi toh to phir fir abhi jaldi zara jara please saab sahab ji aap mujhe hame humein chahiye honi hona hone laga lagi lage lga hua waqt samay jitne jitni jitna kisi koi kuch
 की के का को से में मे है हैं हो हुआ हुई हुए था थी थे और या जो जिन जिनका जिनकी जिनके जिन्हें जिनको उनके उनकी उनका उनको उन्हें उन इन इनका वो वह ये यह इस उस इसे उसे वाले वाली वालों वाला ने पर भी ही तो फिर अभी जल्दी ज़रा कृपया जी आप मुझे हमें चाहिए लगा लगी लगे देखो देख देखना देखिए देखें लो लीजिए निकालो जितने किसी कोई कुछ वे क्या
 ghar gharon ghar_par gharwalon gharwale घर घरों बात baat baaton pucho poocho pooch पूछो पूछ kaise kaisi कैसी कैसे कैसा usse isse उससे itself such ones pending anywhere anyway anymore
 each looked again batch window smt smt. shri sri shree mr mrs ms sh श्री श्रीमती श्रीमति सुश्री स्व late far yaad yad baat umm um uh reference department collector collector's residing staying belong belongs problem complaint complaints unclear anything waiting whoever whatever whichever own living alive entries entry rows row run verified written speak talk talking relatives relative children neighbours neighbors office made making dated once onwards_ exactly together lot far concerned wish reach comes soonest attached available present inside there's here's he she they've sent done late early shall lets let's s re ve ll d t village's list's only-if ends included inclusive including include consider examine identify establish individual individuals remain remaining sounds e priority both dono donon दोनों fact beginning
 assistant sahayak respected sincerely faithfully regards yours designation officer subject namaste namaskar dhanyavaad dhanyawad shukriya beta bhai yaar boss team holder holders sun suno sunn suniye samjhe samjha samajh theek thik achha acha hey listen ok okay yeah got
 सहायक महोदय महोदया श्रीमान नमस्ते नमस्कार धन्यवाद शुक्रिया प्रिय भवदीय बेटा भाई सुनो सुनिए समझे समझा ठीक अच्छा
 following follow specific specifically criteria criterion condition conditions detail details information provided submitted shared correct exact strictly carefully based case's task job jobs work message mistake mistakenly mistaken error erroneously erroneous wrongly incorrectly focus things thing stuff call's immediate immediately attention matter procedure established deceased verification status update updates report's favour favor quick here hereby refrain
 kaam karne karte karti karta bahut bohot important sensitive zaroori zaruri jaruri dhyan dhyaan rakhna rakho rakhiye lekin magar matlab galti galat tareeke tarike se tum tumhe tumhein tumko aapko inhe inhen inhein unhen neeche niche diye diya gai di dhoondh dhoondho dhoondhna dhoondna dhundh dhundho dhundhna dhundhne khojo turant report update bata batao batana dikkat sahi confirm clear situation hisaab hisab mujhko apne apna apni unpar
 निम्नलिखित नीचे ऊपर दिए दी गलती ग़लती गलत तरीके तरीक़े से सूचित लक्षित ध्यान रखें रखना लेकिन मगर समीक्षा संपर्क सम्पर्क काम ज़रूरी जरूरी महत्वपूर्ण संदेश यहाँ जाता जाए जानकारी विवरण अनुसार आपको मुझको इन्हें तुम तुम्हें तुरंत बताओ बताइए ढूँढो ढूंढो खोजो मदद करनी प्लीज प्लीज़ अर्जेंट असिस्टेंट सर मैडम नंबर फैमिली फ़ैमिली परिवार परिवारों रिपोर्ट रिव्यू ओके""".split())
CANON = {w: k for k, words in SAME.items() for w in words.split()}


def _plain(w: str) -> str:
    """Hindi is typed with and without its dots: कागज़ and कागज, गाँव and गांव."""
    return unicodedata.normalize("NFD", w).replace("\u093c", "").replace("\u0901", "\u0902")


_CANON_HI, _QUIET_HI = {_plain(w): k for w, k in CANON.items() if not w.isascii()}, {_plain(w) for w in QUIET if not w.isascii()}


def _stems(w: str) -> list[str]:
    """The word without the ending for "many" or "of many": लाभार्थियों, कागज़ों, महिलाएँ, and in Latin letters kagazon, pensionbhogiyon."""
    if w.isascii():
        return [w[:-len(end)] + put for end, put in (("iyon", "i"), ("iyo", "i"), ("iyan", "i"), ("on", ""), ("on", "a")) if w.endswith(end) and len(w) - len(end) > 3]
    w = _plain(w)
    return [w] + [w[:-len(end)] + put for end, put in (("ियों", "ी"), ("ियां", "ी"), ("ों", ""), ("ों", "ा"), ("ें", ""), ("एं", ""), ("ओं", "")) if w.endswith(end) and len(w) - len(end) > 1]
WORD = r"[^\W\d_](?:[^\W\d_]|[\u0900-\u0963'’])*"
TOKEN = re.compile(rf"\d+|{WORD}|[^\w\s]|_")
WHO = ("case", "name", "surname", "village", "women", "men", "age", "born", "marked_by", "why_marked", "marked_when", "certificate", "months_without_money", "last_day_to_object", "phones")
WHY = {"field_report": "a field worker’s report", "data_match": "an automatic match", "certificate": "a death certificate", "missed_check": "a missed yearly check"}
ORDER = {"marked_first": "marked first of all", "marked_last": "marked last of all", "longest_without_money": "longest without money first", "oldest": "oldest first", "youngest": "youngest first", "last_day_to_object": "nearest last date for objections first"}
# the form for the agent. The answer that changes nothing comes first where there is one
FORM = {
    "wants": ("check people on the list", "stop, start, pay, close or change a pension or a case", "something that has nothing to do with this list", "it is not clear whom to check"),
    "phone": ("may phone the families, or phoning is not mentioned", "must not phone anybody"),
    "sex": ("women and men, or not said", "only women", "only men"),
}
ROLE = ("wanted", "left out", "mentioned for another reason")
_THAT_ONE = re.compile(r"(?i)\b(?:that|this|the same|us|wo|woh)\s+(?:lady|woman|man|person|gentleman|pensioner|case|widow|aadmi|admi|aurat|mahila)\b|(?:उस|वो|वह)\s+(?:औरत|महिला|आदमी|व्यक्ति)")
CANNOT = "I can only check people who are marked dead: look at the records, phone the families, and put the files in front of you. I cannot stop, restart or pay a pension."
QUESTION = "I take jobs here, I do not answer questions. Tell me whom to check: “everyone”, names, a village, an age."
WHOM = "Whom do you mean? Say “everyone”, or name people, a village, an age, or who marked them dead."


# ---- wishes about how to do the job, which it understands but cannot follow. It says so, next to the names ----
_DAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday|weekend|somwar|somvar|mangalwar|mangalvar|budhwar|budhvar|guruwar|guruvar|shukrawar|shukravar|shaniwar|shanivar|raviwar|ravivar|itwar|itvar"
_DAYS_HI = "सोमवार|मंगलवार|बुधवार|गुरुवार|शुक्रवार|शनिवार|रविवार|इतवार"
_LETTER = "\u0900-\u0963"                                       # Python's \b does not know where a Hindi word ends
_WHEN = re.compile(rf"""(?ix)
    \b(?:(?:only|just)\s+)?(?:(?:after|before|by|at|till|until|from|around|between)\s+)\d{{1,2}}(?:[:.]\d\d)?(?:\s*(?:am|pm))?(?:\s*(?:and|to|-)\s*\d{{1,2}}(?:[:.]\d\d)?)?\s*(?:am|pm|a\.m\.|p\.m\.|o'?\s?clock|baje)(?!\w)(?:\s+only)?
  | \b\d{{1,2}}\s*(?:am|pm|baje)\b(?:\s+(?:ke\s+baad|se\s+pehle))?
  | (?<![\w{_LETTER}])\d{{1,2}}\s*बजे(?:\s+(?:के\s+बाद|से\s+पहले))?
  | (?<!good\s)(?<!this\s)\b(?:(?:only|just)\s+)?(?:(?:in|during|at|by|before|after)\s+)?(?:the\s+)?(?:(?:early|late)\s+)?(?:mornings?|afternoons?|evenings?|nights?|lunch\s?time|midday)\b(?:\s+(?:only|time))*
  | \b(?:subah|dopahar|dopeher|shaam|sham|raat)\s+(?:ko|me|mein|ke\s+(?:baad|samay|waqt)|se\s+pehle)\b(?:\s+(?:hi|only))?
  | (?<![\w{_LETTER}])(?:(?:सिर्फ़?|केवल)\s+)?(?:सुबह|दोपहर|शाम|रात)\s+(?:को|में|के\s+(?:बाद|समय|वक़्त|वक्त)|से\s+पहले)(?![{_LETTER}])(?:\s+ही(?![{_LETTER}]))?
  | \b(?:(?:only|just)\s+)?(?:(?:on|by|before|after|till|until|from|over)\s+)?(?:(?:the|this|next|coming)\s+)*(?:{_DAYS})s?\b(?:\s+(?:morning|afternoon|evening|night)s?\b)?(?:\s+(?:only|tak|ko|se)\b)?
  | (?<![\w{_LETTER}])(?:{_DAYS_HI})(?:\s+(?:को|तक|से|के\s+बाद))?(?![{_LETTER}])
  | \b(?:but\s+)?not\s+(?:today|now)\b | \b(?:(?:from|by|before|until|only)\s+)?tomorrow\b(?!'s)(?:\s+(?:morning|afternoon|evening|night)\b)?(?:\s+only)? | \bnext\s+week\b | \baaj\s+(?:nahi|nahin|nhi|mat)\b | \bkal\s+se\b
  | (?<![\w{_LETTER}])(?:आज\s+(?:नहीं|मत)|कल\s+(?:(?:सुबह|दोपहर|शाम|रात)\s+)?(?:से|को))(?![{_LETTER}])""")
_ABOUT_A_DAY = re.compile(r"(?i)\b(?:marked|object\w*|last day|deadline|dead|died|reported|struck|declared|born|paid|since)\b[^.;,]*$|(?:आपत्ति|मृत|तारीख़?|दर्ज)[^।.;,]*$")
_DAY_OF_A_CASE = re.compile(r"(?i)^[^.;,]*\b(?:marked|object\w*|last day|deadline)\b")          # "tomorrow is their last day to object" is about the people
_TONGUES = {"bhojpuri": "भोजपुरी", "maithili": "मैथिली", "magahi": "मगही", "awadhi": "अवधी", "rajasthani": "राजस्थानी", "marwari": "मारवाड़ी", "haryanvi": "हरियाणवी", "punjabi": "पंजाबी", "bengali": "बंगाली", "bangla": "बांग्ला",
            "marathi": "मराठी", "gujarati": "गुजराती", "tamil": "तमिल", "telugu": "तेलुगु", "kannada": "कन्नड़", "malayalam": "मलयालम", "odia": "ओड़िया", "urdu": "उर्दू", "nepali": "नेपाली", "santali": "संताली", "hindi": "हिंदी", "english": "अंग्रेज़ी"}
_TONGUE = re.compile(rf"(?i)(?<![\w{_LETTER}])(?:(?:only\s+)?in\s+)?({'|'.join([*_TONGUES, *_TONGUES.values(), 'हिन्दी', 'अंग्रेजी'])})(?![\w{_LETTER}])(?:\s+(?:mein|me|में)(?![\w{_LETTER}]))?(?:\s+only\b)?")
_PAPERWORK = (
    (re.compile(r"(?i)\b(?:and |then |also )*(?:write|send|draft|prepare|print|make|post)\b(?: \w+){0,3}? letters?\b(?: (?:to|for) (?:each |all |every )?(?:of )?(?:the |her |his |their |them)?\s?(?:family|families|relatives)?)?"), "I do not write letters as part of a job. When a file is ready, its page has a letter that the family can take to the office."),
    (re.compile(r"(?i)\b(?:and |then |also )*(?:write|send|draft|prepare|print|make|give me)\b(?: \w+){0,2}? visit(?:ing)? list\b(?: for (?:the |a |our )?(?:field )?(?:officer|worker|team|staff)s?)?"), "I do not print the visit list as part of a job. When the files are ready, the Agent’s record page has it."),
)
_A_PART = re.compile(r"(?i)\b(?:half|a third|a quarter|two thirds)\b(?: of (?:the |this |my )?(?:list|people|cases|them))?|\bnames? (?:\w+ )?(?:start|begin|end)\w* (?:with|in|from)\b(?: \S+)?|(?<!\S)(?:aadhe|adhe|aadhi|adhi|आधे|आधी)(?!\S)(?: (?:log|logon|list|लोग|लोगों|लिस्ट|सूची))?")
_CHANCE = re.compile(r"(?i)\b(?:at random|random(?:ly)?)\b")
_BAD_CERT = re.compile(r"(?i)\b(?:mis-?match(?:ed|ing)?|wrong|fake|false|forged|doubtful|suspicious|incorrect)(?= (?:death )?(?:certificate|record|paper|document)s?\b)")
_ALL_ALIVE = re.compile(r"(?i)\b(?:which|who)(?: (?:ones?|people|all))?(?: (?:of|from|on|in))? (?:these|those|them|the|this|our)(?: (?:people|pensioners?|persons?|names|cases|folks|list|ones))*(?: (?:is|are|were|really|actually|still|truly|in fact))* (?:alive|living|dead)\b")


_TENS = {w: 10 * n for n, w in enumerate("ten twenty thirty forty fifty sixty seventy eighty ninety".split(), 1)} | {"fourty": 40}
_ONES = {w: n for n, w in enumerate("one two three four five six seven eight nine".split(), 1)}
_TEENS = {w: n for n, w in enumerate("eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 11)}
_SAID_YEAR = re.compile(rf"\b(nineteen|twenty|two thousand)(?: and)?[ -](?:(oh|{'|'.join(_TENS)})(?:[ -]({'|'.join(_ONES)}))?|({'|'.join(_TEENS)})|({'|'.join(_ONES)}))\b", re.I)


def _year_words(text: str) -> str:
    """"nineteen forty three" is how somebody dictates 1943. "Twenty five people" is no year."""
    def year(m: re.Match) -> str:
        first, tens, ones, teen, one = (g.lower() if g else "" for g in m.groups())
        if first != "two thousand" and (one or first == "twenty" and tens == "oh" and not ones):
            return m[0]
        return str({"nineteen": 1900, "twenty": 2000, "two thousand": 2000}[first] + _TENS.get(tens, 0) + _ONES.get(ones, 0) + _TEENS.get(teen, 0) + _ONES.get(one, 0))
    return _SAID_YEAR.sub(year, text)


_DECADE = {"sixties": 60, "seventies": 70, "eighties": 80, "nineties": 90}


# who marked them is written in English letters on the list, and may be said in Hindi
_SOURCES = [(re.compile(rf"(?<![{_LETTER}]){hindi}"), name) for hindi, name in ((r"(?:वर्कर|कार्यकर्ता)(?: नंबर| नम्बर| न\.| सं\.)? ?(?=\d)", "Worker "), (rf"ब्लॉक (?:ऑफ़िस|ऑफिस|आफिस|कार्यालय|दफ़्तर|दफ्तर)(?![{_LETTER}])", "Block office"), (rf"डेटाबेस लिंक(?![{_LETTER}])", "Database link"))]


def _written_out(text: str) -> str:
    """Signs and short forms as plain words: ">= 80", "29.12.2026", "the 1950s", "in their eighties", "a month or more"."""
    text = re.sub(r"≥", ">=", re.sub(r"≤", "<=", text))
    text = re.sub(r"([<>])\s*(=?)\s*(\d+)", lambda m: f"{m[3]} or {'over' if m[1] == '>' else 'under'}" if m[2] else f"{'over' if m[1] == '>' else 'under'} {m[3]}", text)
    text = re.sub(r"\b(\d\d?)([./-])(\d\d?)\2(20\d\d)\b", lambda m: f"{m[4]}-{int(m[3]):02}-{int(m[1]):02}" if 0 < int(m[3]) < 13 and 0 < int(m[1]) < 32 else m[0], text)
    text = re.sub(r"(?i)\b(?:the )?(1[89]\d0|20[0-2]0)'?s\b", lambda m: f"{m[1]} to {int(m[1]) + 9}", text)
    text = re.sub(r"(?i)\b(in (?:their|his|her|the) )(?:([4-9]0)'?s|(" + "|".join(_DECADE) + r"))\b", lambda m: m[1] + f"{(t := int(m[2] or _DECADE[m[3].lower()]))} to {t + 9} years", text)
    text = re.sub(r"(?i)\bmar\.?(?= (?:20\d\d|\d\d?)\b)", "March", text)                       # elsewhere "mar" is Hindi for dying
    text = re.sub(r"(?i)\b(worker) (?:no\.?|number|num\.?|nr\.?|#) ?(?=\d)", r"\1 ", text)
    for hindi, name in _SOURCES:
        text = hindi.sub(name, text)
    text = re.sub(r"(?i)(?<=[\s.,!।])(?:(?:with |best |warm |kind )*regards|yours (?:sincerely|faithfully|truly)|sincerely|भवदीय)\s*[,.\n].*$", "", text, flags=re.S)       # who signs is not whom they mean
    text = re.sub(r"\[[^\]\d]*\]", " ", text)                                                        # "[Your name]", left in a letter that somebody copied
    if re.search(r"(?<!\S)1[.)]\s", text) and re.search(r"(?<!\S)2[.)]\s", text):                     # "1. over 75  2. no money for two months": the points of a list, no numbers of people
        text = re.sub(r"(?<!\S)\d{1,2}[.)]\s+(?=[^\W\d])", "; ", text)
    who_ = r"((?:[^\s,.;:!?।]+ ){1,4}?)"
    text = re.sub(rf"(?i)(?<!\S)(?:but|lekin|par|magar|aur|and|लेकिन|मगर|पर|और) {who_}(?:ko |को )(?:(?:is|iss|us|इस|उस) )?(?:list|suchi|soochi|लिस्ट|सूची) (?:se|से) (?:hata|nikaal|nikal|bahar|हटा|निकाल|बाहर)(?: (?:do|dena|dijiye|dijiyega|rakho|rakhna|kar do|दो|देना|दीजिए|रखो|रखना))?(?!\S)", r", \1ko chhodkar", text)
    text = re.sub(rf"(?i)(?<!\S)(?:but|and) (?:remove|drop|take|strike|keep) {who_}(?:out of|off|from) (?:the |this |your )?list\b", r"but leave out \1", text)
    return re.sub(r"(?i)\ba (month|year)(?= (?:or|and) (?:more|longer|over|above)\b)", r"1 \1", text)


def _day_before(day: str) -> str:
    return (date.fromisoformat(day) - timedelta(days=1)).isoformat()


def _day_after(day: str) -> str:
    y, m, d = map(int, day.split("-"))
    try:
        return (date(y, m, d) + timedelta(days=1)).isoformat()
    except ValueError:                                          # "2025-09-31" stands for the end of the month
        return f"{y + m // 12}-{m % 12 + 1:02}-01"


class Reading:
    """The sentence as a row of words, each with its meaning and its place, and the conditions found in it."""

    def __init__(self, text: str, cases: list[dict], today: date):
        text = re.sub(r"\b(?:ev\w*r\w*)1\b", "everyone", _written_out(_year_words(digits(text)).replace("’", "'")), flags=re.I)
        if (m := re.search(r"(?i:\b(?:thanks|thank you|best|cheers|shukriya|dhanyavaad|dhanyawad)|धन्यवाद|शुक्रिया)\s*[,.!।\n-]+\s*([^,.;:!?।\n]{2,40})(?:,[^.;:!?।]{2,40})?\.?\s*$", text)) and len(m[1].split()) < 5 and (m[1].istitle() or not m[1].isascii()) \
                and not {w.lower() for w in m[1].split()} & {w.lower() for c in cases for n in (c["name"], c.get("name_hi"), c.get("village"), c.get("village_hi")) if n for w in n.split()}:
            text = text[:m.start(1)]                             # "Thanks, Suresh Yadav": who signs is not whom they mean, unless that name is on the list
        text = re.sub(r"(?i)^\W*(?:(?:good (?:morning|afternoon|evening|day)|hello|hi|hey|namaste|namaskar|sir|madam)[\s,.!]*)*(?:this is|i am|i'm|we are|main|hum) [^.,;:!?।]{0,50}?\b(?:speaking|here|calling|bol (?:raha|rahi|rahe) (?:hoon|hun|hu|hain|hai))\b", "", text)     # "this is the block office speaking"
        self.text, self.cases, self.today = re.sub(r"\s+", " ", text).strip(), cases, today
        self.found: list[dict] = []
        self.problem, self.doubts, self._once = "", [], False      # _once: no number may be taken twice
        names = {w.lower() for c in cases for n in (c["name"], c.get("name_hi"), c.get("village"), c.get("village_hi"), c["flag"]["by"]) if n for w in n.split()} - {"gaon", "गाँव", "गांव"}
        self.tokens = [(self._meaning(m.group().lower(), names), *m.span()) for m in TOKEN.finditer(self.text)]
        for n, (w, a, b) in enumerate(self.tokens):              # "the family may still object" is not the month
            near = [self.tokens[i][0] if 0 <= i < len(self.tokens) else "" for i in (n - 1, n + 1)]
            if w == "do" and self.text[a:b].lower() in ("do", "दो") and near[1] in ("months", "years", "week", "people", "women", "men", "village"):
                self.tokens[n] = ("2", a, b)                     # "दो महीने": two months. Elsewhere it is "do" or "give"
            if w == "may" and not any(x.isdigit() for x in near) and near[0] not in ("in", "of", "during", "since", "before", "after", "from", "to", "between", "last", "this", "every", "any", "marked", "-", "and") + tuple(MONTH):
                self.tokens[n] = ("can", a, b)
        self.used = [False] * len(self.tokens)
        # a string of meanings, so that patterns can be short, and where each of its letters comes from
        self.row, self.at = "", []
        for n, (w, _, _) in enumerate(self.tokens):
            self.at += [n] * (len(w) + 1)
            self.row += w + " "
        self.left_out = self._left_out()

    @staticmethod
    def _meaning(w: str, names: set[str]) -> str:
        w = w.strip("'") or w
        w = w[:-2] if w.endswith("'s") and w[:-2] in CANON else w                # "a field worker's report"
        if w in CANON and w not in names:
            return CANON[w]
        if w in NUMBER and w not in names:
            return str(NUMBER[w])
        if w not in names and w not in QUIET and (stem := next((x for x in _stems(w) if x in (CANON if w.isascii() else _CANON_HI)), "")):
            return (CANON if w.isascii() else _CANON_HI)[stem]
        if w in names or w in QUIET or w in MONTH or len(w) < 4 or not w.isalpha():
            return w
        if len(w) > 4 and (month := next((x for x in MONTH if len(x) > 4 and x[0] == w[0] and SequenceMatcher(None, w, x).ratio() >= 0.86), "")):
            return month
        near = max(((SequenceMatcher(None, w, x).ratio(), x) for x in CANON if x[0] == w[0] and abs(len(x) - len(w)) < 3 and len(x) > 4), default=(0, ""))     # a typing mistake
        return CANON[near[1]] if near[0] >= 0.84 else w

    def _left_out(self) -> list[tuple[int, int]]:
        """The parts of the sentence that name who is NOT meant: after "except", and in Hindi before "छोड़कर"."""
        out = []
        places = "|".join(sorted({re.escape(w) for c in self.cases for v in (c.get("village"), c.get("village_hi")) if v for w in v.lower().split()[:1]})) or "-"
        listed = {w for c in self.cases for v in (c["name"], c.get("name_hi"), c.get("village"), c.get("village_hi")) if v for w in v.lower().split()}
        joins = (",", "and", "or", "aur", "ya", "और", "या", "तथा", "&", "the", "village", "ji", "जी", "ko", "को", "ke", "के", "of", "both", "dono", "दोनों")
        for m in re.finditer(r"(?<!\S)(?:except(?: aside| out)?|other than|apart from|aside from|(?:set|put) aside|rule out|save for|(?<=all )but|(?:all|every|any|each) village but|outside(?: of)?(?= (?:the |village |{places})\b)|not (?:in|from)(?= (?:the |village |{places})\b)|(?:, |but |^)not(?= (?:the )?(?:women|men|people|\S+$))|(?:, |but )not|(?:but )?leave(?: out| aside)?(?! the phone| phone| \w+ alone)|not(?= {listed}(?!\S)))(?!\S)".replace("{places}", places).replace("{listed}", f"(?:{'|'.join(map(re.escape, sorted(listed)))})"), self.row):
            if m[0] == "not" and self.text[slice(*self.tokens[self.at[m.start()]][1:])].lower() != "no" and m.start() and self.row[m.start() - 2] not in ",":
                continue                                        # "no raghunath singh" leaves him out. "not" alone may belong to the word before it
            if re.search(r"(?:^|, |but )not$", m[0]) and self.text[slice(*self.tokens[self.at[m.end() - 1]][1:])].lower() in ("bina", "without", "बिना", "bagair", "बगैर", "बग़ैर", "lacking", "lacks", "missing", "avoid", "never", "nobody", "none", "nothing", "zero", "nil"):
                continue                                        # "Achha suno, bina certificate wale": those are the ones they want
            n, hindi = self.at[m.start()], self.text[self.tokens[self.at[m.start()]][1]:].lower()
            if re.match(r"(?:chh?od|छोड|छोड़|अलावा|सिवाय|alawa|siwa)", hindi):
                stop = max([i for i in range(n) if self.tokens[i][0] in (",", ".", ";", ":", "।", "aur", "और", "only")], default=-1)
                k = n - 1
                while k >= 0 and self.tokens[k][0] in ("ko", "को", "ke", "के", "village", "ji", "जी"):
                    k -= 1
                if k >= 0 and self.text[slice(*self.tokens[k][1:])].lower() in listed:             # "80 se upar ke, Khedi ko chhodkar": only the names right before it
                    while k >= 0 and (self.text[slice(*self.tokens[k][1:])].lower() in listed or self.tokens[k][0] in joins[:10] and k and self.text[slice(*self.tokens[k - 1][1:])].lower() in listed):
                        k -= 1
                    stop = k
                out.append((stop + 1, n))
            else:
                last = self.at[m.end() - 1]
                stop = next((i for i in range(last + 2, len(self.tokens)) if self.tokens[i][0] in (".", ";", ":", "।", "(", "but", "then") or self.tokens[i][0] in ("who", "whose") and self.tokens[i - 1][0] not in ("people", "all", "those", "ones") or self.tokens[i][0] == "," and self.tokens[min(i + 1, len(self.tokens) - 1)][0] not in ("and",)), len(self.tokens))
                k = last + 1
                while k < stop and self.tokens[k][0] in ("the", "village", "both", "for", "those", "in", "of", "from"):
                    k += 1
                if k < stop and self.text[slice(*self.tokens[k][1:])].lower() in listed:            # "except Khedi and born after 1950": the year is a wish again
                    more = next((i for i in range(k, stop) if self.text[slice(*self.tokens[i][1:])].lower() not in listed and self.tokens[i][0] not in (*joins, "women", "men")), stop)
                    if more < stop and self.tokens[more][0] not in ("people", "those", "all", "anyone", "anybody"):
                        stop = more
                out.append((last + 1, stop))
            self._use(m.span())
            if re.search(r"(?<!\S)(?:other|others|rest|baaki|baki|बाकी|दूसरे)(?!\S)", " ".join(t[0] for t in self.tokens[slice(*out[-1])])):
                for n in range(*out.pop()):                     # "not the others" adds nothing to what was already said
                    self.used[n] = True
        # "Nathu Ram ko ismein mat dhoondna", "Khedi wale nahi chahiye": do not look for them
        for m in re.finditer(r"(?<!\S)(?:ko|को|wale|walon|वाले|वालों) (?:(?:is|us|ismein|isme|usmein|usme|inme|inmein|me|mein|list|bhi|check|shamil|shaamil|include|में|इसमें|उसमें|भी|शामिल) ){0,3}not (?:dhoondna|dhoondhna|dhundhna|dhundna|lena|lo|lijiye|shamil|shaamil|include|rakhna|rakho|jodna|jodo|ginna|dekhna|dekho|check|chahiye|do|ढूँढना|ढूंढना|लेना|लो|लीजिए|शामिल|रखना|रखो|जोड़ना|जोड़ो|गिनना|देखना|देखो|चाहिए)(?!\S)", self.row):
            k = n = self.at[m.start()]
            while k and self.text[slice(*self.tokens[k - 1][1:])].lower() in listed:
                k -= 1
            if k < n:
                out.append((k, n))
                self._use(m.span())
        return out

    def _use(self, span: tuple[int, int]) -> None:
        for n in range(self.at[span[0]], self.at[max(span[0], span[1] - 1)] + 1):
            self.used[n] = True

    def _add(self, what: str, value="", span=None, tokens=None, no: bool | None = None) -> None:
        first, last = tokens or (self.at[span[0]], self.at[max(span[0], span[1] - 1)])
        for n in range(first, last + 1):
            self.used[n] = True
        self.found.append({"what": what, "value": value, "at": first, "group": 0, "part": sum(t[0] in ("and", "or", ",", "aur", "ya", "और", "या", "&") for t in self.tokens[:first]), "not": any(a <= first < b for a, b in self.left_out) if no is None else no, "words": self.text[self.tokens[first][1]:self.tokens[last][2]]})

    def _look(self, pattern: str, fresh: str = ""):
        """The first place where this pattern stands and at least one word is still unexplained. The word `fresh` must be: the "not" of "do not
        phone" does not also take away the certificate that stands before it."""
        for m in re.finditer(rf"(?<!\S)(?:{pattern})(?!\S)", self.row):
            here = range(self.at[m.start()], self.at[m.end() - 1] + 1)
            if not all(self.used[n] for n in here) and not any(self.used[n] and (self.tokens[n][0] == fresh or self._once and self.tokens[n][0].isdigit()) for n in here):
                return m
        return None

    # ---- what it cannot follow ----
    def _wishes(self) -> None:
        """An hour, a day, a language, a letter. The words are taken out before anybody looks for names, so that Bhojpuri is no village and 6 pm no six people."""
        on_the_list = {n.lower() for c in self.cases for n in (c["name"], c.get("name_hi"), c.get("village"), c.get("village_hi")) if n}

        def take(m: re.Match) -> bool:
            here = [n for n, (_, a, b) in enumerate(self.tokens) if a < m.end() and b > m.start()]
            if not here or all(self.used[n] for n in here) or m[0].strip().lower() in on_the_list:      # "but not today": the "but not" is already taken
                return False
            for n in here:
                self.used[n] = True
            return True

        times = [m[0].strip() for m in _WHEN.finditer(self.text) if not _ABOUT_A_DAY.search(self.text[:m.start()]) and not (re.search(rf"(?i)day|week|tomorrow|aaj|kal|war\b|{_DAYS_HI}|आज|कल", m[0]) and _DAY_OF_A_CASE.search(self.text[m.end():])) and take(m)]
        if times:
            self.doubts.append(f"I cannot keep to {_and([f'“{t}”' for t in times])}. I ring between 9 am and 8 pm, or when a family asks for a time, and I begin when you press Start.")
        tongues = [m[1].lower() for m in _TONGUE.finditer(self.text) if take(m)]
        other = [t for t in tongues if t not in ("hindi", "english", "हिंदी", "हिन्दी", "अंग्रेज़ी", "अंग्रेजी")]
        if other:
            self.doubts.append(f"I cannot phone in {_and([t.capitalize() for t in other])}, only in Hindi and English.")
        elif "english" in tongues or {"अंग्रेज़ी", "अंग्रेजी"} & set(tongues):
            self.doubts.append("I cannot choose English for a whole job. I answer each family in Hindi or English, whichever they speak.")
        for pattern, answer in _PAPERWORK:
            if (m := pattern.search(self.text)) and take(m):
                self.doubts.append(answer)
        if (m := _CHANCE.search(self.text)) and take(m):
            self.doubts.append("I cannot pick at random. I take them in the order of the desk, the longest without money first.")
        if (m := _BAD_CERT.search(self.text)) and take(m):
            self.doubts.append("Whether a certificate is really this person’s is what I find out. So I take everybody who has one.")

    # ---- the word list ----
    def read(self) -> Reading:
        self._wishes()
        if m := self._look(r"(?:(?:with|have|has|had|got) )*(?:at )?(?:(over|under|least|only|exactly)(?: than)? )?(\d+|not)(?: or (over|under))?(?: (?:working|different|known))? phone (?:number|numbers)(?: \S+ file)?"):
            n = "0" if m[2] == "not" else m[2]
            self._add("phones", {"over": ">", "under": "<", "least": ">="}.get(m[1], {"over": ">=", "under": "<="}.get(m[3], "")) + n, m.span())
        some = r"(?:(?!not |phone |money |paid |unpaid |cert |months |village |forget |fail |hesitate |bhoolna |bhulna |भूलना )[^\s,.;!?।]+ )"                       # a word in between, inside one part of the sentence
        no = r"not (?!(?:hai|h|hain|hua|hue|hui|है|हैं|हुआ|हुए|हुई|yet|in|from) )"                 # "jinka certificate nahi hai, sab ko phone karo": they want the call
        no_more = r"not(?! (?:(?:in|from|of|yet|over|under|born|marked|outside) |(?:[^\s,.;!?।]+ ){0,3}?(?:cert|money|paid|unpaid|months)(?!\S)))"                  # "phone those without a certificate" too
        if m := self._look(r"not (?:[^\s,.;!?।]+ ){0,3}?(?:except|forget|fail|hesitate|miss) (?:[^\s,.;!?।]+ ){0,3}?phone|phone (?:= )+on"):
            self._use(m.span())                                 # "don't you dare skip the call": they want the call
        elif m := self._look(rf"phone (?:= )+off|phone : (?:not|off)|phone stay down|{no}{some}{{0,4}}?phone|phone {some}{{0,2}}?{no_more}|leave {some}?phone alone|only {some}{{0,2}}?record|record {some}{{0,2}}?only|not {some}{{0,4}}?(?:disturb|contact|contacted|contacting|approach|approached|visit|bother)|desk check(?: only)?"):
            self._add("do_not_phone", span=m.span(), no=False)
        if m := self._look(r"(?:not |koi |kisi |कोई |किसी |any |people |ek |एक )(?:\S+ ){0,3}?(?:miss|except)(?: (?:honi|hona|jaye|jaaye|paye|paaye|जाए|पाए|होनी|जाना))* not(?: (?:honi|hona|chahiye|hai|jana|jaye|paye|चाहिए|होनी|होना|है|पाए|जाए))*"):
            self._use(m.span())                                 # "koi bhi chhoot nahi honi chahiye": nobody is to be missed
        if m := self._look(r"(?:criteria|criterion|conditions?|requirements?|details?|description|shart|sharten|sharton|शर्त|शर्तें|शर्तों) (?:[^\s,.;]+ ){0,3}?match(?: (?:karne|karte|karti|karta|do|wale|करने|करते))*|match (?:[^\s,.;]+ ){0,3}?(?:criteria|criterion|conditions?|requirements?|details?|description)"):
            self._use(m.span())                                 # people who match what the officer asks for, not a match with a database
        while m := self._look(r"(?:these |those |the |both |in |inhi |इन |इन्हीं )*(?:(?:\d+|next|second|other|another|dusra|doosra|agla|दूसरा|अगला) )(?:over |small |under |zaroori |ज़रूरी |aur |और )*(?:things?|conditions?|criteria|points?|rules?|tasks?|jobs?|kaam|baat|sharten|sharton|baatein|baaton|baton|cheezein|cheezon|शर्तें|शर्तों|बातें|बातों|चीज़ें|चीज़ों|काम|बात)|(?:right |ok |okay |and |now |the )*next 1(?= [.,:!])"):
            self._use(m.span())                                 # "only those two things" are not two people
        self._names()
        self._why()
        if m := self._look(rf"not {some}{{0,5}}?cert|cert (?:patra |पत्र )?{some}{{0,3}}?(?<!or )(?<!ya )(?<!या )not(?! (?:yet|in|from|over|under)(?!\S))|cert (?:patra |पत्र )?(?:is |are |was )?miss", "not"):
            self._add("certificate", "no", m.span(), no=False)
        elif m := self._look(r"cert(?: patra| पत्र)?|marked record"):
            self._add("certificate", "yes", m.span())
            if m := self._look(r"(?:but |that |it |this |is )*not (?:the |a |their |its )*because(?: (?:they|he|she|were|was|marked|for|it|of))*"):
                self._add("why_marked", "certificate", m.span(), no=True)      # "they have a certificate, but that is not the reason"
        if m := self._look(r"(?:women|men) (?:ho |हो |hon |हों )?(?:or|and|ya|aur|या|और|/) (?:women|men)"):
            self._use(m.span())                                 # "women or men" is everybody
        for sex in ("women", "men"):
            while m := self._look(sex):
                here = self.at[m.start()]
                if any(c["what"] == sex and c["not"] == any(a <= here < b for a, b in self.left_out) for c in self.found):
                    self._use(m.span())                         # "sirf purush (men)" says it twice
                else:
                    self._add(sex, "", m.span())
        self._numbers()
        self._how()
        named = {i for c in self.found if c["what"] in ("case", "name") and not c["not"] for i in c["value"]}
        for n, (w, _, _) in enumerate(self.tokens):             # "104, 105 and 107, all three"
            if w.isdigit() and not self.used[n] and int(w) in (len(named), 0 if named else 1):
                self.used[n] = bool(named)
        if m := self._look(r"(?:the )?(?:all|whole)(?: the| of)*(?: list| people)?|(?:the|this|on) list|list"):
            self._add("everybody", "", m.span(), no=False)
        return self

    def _names(self) -> None:
        words = [(n, self.text[a:b]) for n, (_, a, b) in enumerate(self.tokens) if self.text[a].isalnum()]

        def place(name: str, close: float = 0.86):
            """The run of words that spells this name, or almost. Digits must be the same: Worker 4 is not another spelling of Worker 3."""
            want = name.split()
            best = (0.0, None)
            for i in range(len(words)):
                for size in {len(want), len(want) + 1, max(1, len(want) - 1)}:                         # "Shiv Charan" and "Mahuatola"
                    run = words[i:i + size]
                    if len(run) < size or any(self.used[n] for n, _ in run) or run[-1][0] - run[0][0] != size - 1:
                        continue
                    here = " ".join(w for _, w in run)
                    if here.isascii() != name.isascii() or re.sub(r"\D", "", here) != re.sub(r"\D", "", name) or here[0].lower() != name[0].lower():
                        continue
                    if all(self.tokens[n][0] in SAME for n, _ in run) and here.lower() != name.lower() and not re.search(r"\d", name):
                        continue
                    if any((w.lower() in QUIET or _plain(w.lower()) in _QUIET_HI) and w.lower() not in name.lower().split() for _, w in run):
                        continue                                # "धन्यवाद" (thank you) is not the village धनवार
                    if here.isascii() and len(want) == size == 1 and SequenceMatcher(None, here.lower(), name.lower()).ratio() < 0.7:
                        continue                                # "sounds" is not Sundarpur
                    if len(here.replace(" ", "")) < 0.7 * len(name.replace(" ", "")):
                        continue                                # "Nathu Ram ka case" is not Rampur Kalan
                    if len(here) < 4 and here.lower() != name.lower() or size == len(want) and any(max(similarity(a, b), SequenceMatcher(None, a.lower(), b.lower()).ratio()) < 0.72 for (_, a), b in zip(run, want)):
                        continue                                # "Rampur Khurd" is another village than "Rampur Kalan"
                    joined = SequenceMatcher(None, here.replace(" ", "").lower(), name.replace(" ", "").lower()).ratio()
                    alike = 1.0 if here.lower() == name.lower() else max(joined, similarity(here, name) if size == len(want) else 0) * (1 if size == len(want) else 0.98)
                    if alike >= close and alike > best[0]:
                        best = (alike, (run[0][0], run[-1][0]))
            return best

        # case numbers: 104, "101 to 109", P-7
        ids = {self._id(c["id"]): c["id"] for c in self.cases}
        kinds = sorted({k[0] for k in ids if k[0]}, key=len, reverse=True)
        letter = rf"(?:({'|'.join(map(re.escape, kinds))}) (?:- )?)?" if kinds else "()"
        while m := self._look(rf"{letter}(\d+) (?:to|-|se|se lekar|till|before|through|thru|–) {letter}(\d+)"):
            a, b = (m[1] or "", int(m[2])), (m[3] or m[1] or "", int(m[4]))
            here = [i for k, i in ids.items() if k[0] == a[0] == b[0] and a[1] <= k[1] <= b[1]]
            if a not in ids or b not in ids:
                break
            self._add("case", here, m.span())
        for m in re.finditer(rf"(?<!\S){letter}(\d+)(?!\S)", self.row):
            key, before, after = (m[1] or "", int(m[2])), self.row[:m.start()], self.row[m.end():]
            if m[1] and key not in ids and not self.problem:
                self.problem = f"I do not find “{self._raw(m.span()).upper()}” on this list."
            if key in ids and not self.used[self.at[m.end() - 1]] and not re.search(r"(?:over|under|before|after|born|least|worker|than|age) $", before) and not re.match(r" (?:years|months|people|day)\b", after):
                self._add("case", [ids[key]], m.span())

        spelled: dict[str, set] = {}
        for c in self.cases:
            for v in (c.get("village"), c.get("village_hi")):
                if v:
                    spelled.setdefault(v, set()).add(c["village"])
        while True:
            alike, name, at = max(((*place(v), v) for v in spelled), key=lambda x: x[0], default=(0, None, ""))[0:1] + (None, None)
            best = max((((p := place(v, 0.82))[0], v, p[1]) for v in spelled), key=lambda x: x[0], default=(0, "", None))
            if not best[2]:
                break
            self._add("village", sorted(spelled[best[1]]), tokens=best[2])
        for by in sorted({c["flag"]["by"] for c in self.cases}, key=len, reverse=True):
            alike, at = place(by, 0.84)
            if at and not (by.lower() == "yearly check" and re.search(r"miss|not", self.row)):
                self._add("marked_by", [by], tokens=at)
        people: dict[str, list] = {}
        for c in self.cases:
            for n in (c["name"], c.get("name_hi")):
                if n:
                    people.setdefault(n, []).append(c["id"])
        while True:
            best = max((((p := place(n, 0.84))[0], n, p[1]) for n in people), key=lambda x: x[0], default=(0, "", None))
            if not best[2]:
                break
            self._add("name", people[best[1]], tokens=best[2])
        lasts: dict[str, list] = {}
        firsts: dict[str, list] = {}
        for c in self.cases:
            for n in (c["name"], c.get("name_hi") or ""):
                if len(n.split()) > 1:
                    firsts.setdefault(n.split()[0].lower(), []).append(c["id"])
                    lasts.setdefault(n.split()[-1].lower(), []).append(c["id"])
        for pattern, sure in ((r"surname (?:is |= |: |ka |हो |hai |' )*([^\W\d_]\S*)", True), (r"(?:whatever|whichever|any) (?:her |his |the |their )?(surname)", None), (r"([^\W\d_]\S*) surname", True), (r"(?:all|the) (?:the )?(\S+?)s(?: family)?", False)):
            if (m := self._look(pattern)) and sure is None:
                self._use(m.span())
            elif m and (m[1] in lasts or sure) and m[1] not in QUIET:
                self._add("surname", lasts.get(m[1].strip("'"), []), m.span())
                break
        for n, w in words:
            if not self.used[n] and self.tokens[n][0] not in SAME and (here := firsts.get(w.lower()) or firsts.get(re.sub(r"'?s$", "", w.lower())) or firsts.get(re.sub(r"es$", "", w.lower()))):
                self._add("name", here, tokens=(n, n))

    @staticmethod
    def _id(text: str) -> tuple[str, int]:
        m = re.fullmatch(r"(.*?)[-\s]*0*(\d+)", text.lower())
        return (m[1], int(m[2])) if m else (text.lower(), 0)

    def _why(self) -> None:
        near = r"(?:(?!not )[^\s,.;]+ ){0,4}?"
        yearly = r"(?:yearly|years (?:wali |ki |vali |वाली |की ))"
        for kind, pattern in (("missed_check", rf"miss {near}(?:yearly )?(?:check|cert)|{yearly} ?{near}(?:check |cert |praman )?{near}(?:miss|not)(?: do| paid)?|not {near}yearly {near}(?:check|cert)|yearly check"),
                              ("certificate", rf"because (?:of |on )?{near}cert|cert (?:patra |पत्र )?(?:ke |ki |के |की )?because|(?:on|of) the because of {near}cert"),
                              ("data_match", r"(?:the )?database(?! link| \S+ link)(?: match)*|match(?: (?:match|with|by|from|some|other|another|a|the|se|ke|से|marked record))*(?: match)*"),
                              ("field_report", r"(?:marked )?(?:(?:after|on|because|of|from) )?(?:the |a |some )*field worker(?: marked| ne| ने)*|by (?:a |the )?worker|worker (?:marked|ne|ने)(?: marked)*|worker (?!\d)")):
            if m := self._look(pattern.replace("(?!\\d)", "") if kind == "field_report" and not re.search(r"worker \d", self.row) else pattern):
                self._add("why_marked", kind, m.span())
                while kind == "data_match" and (m := self._look(pattern)):       # "a computer declared them dead: matched with another database" says it twice
                    self._use(m.span())

    def _date(self, text: str) -> tuple[str, str] | None:
        """A date in the row of meanings: a day as (day, day), a month as (first, last), a year as (first, last)."""
        year = lambda y: (f"{y}-01-01", f"{y}-12-31")  # noqa: E731
        month = "|".join(MONTH)
        if m := re.search(rf"\b(\d{{1,2}})(?: (?:st|nd|rd|th))?(?: of)? ({month})(?: (\d{{4}}))?\b|\b({month}) (\d{{1,2}})(?: (?:st|nd|rd|th))?(?: ?,? (\d{{4}}))?\b(?! \d)", text):
            d, mo, y = (m[1], m[2], m[3]) if m[1] else (m[5], m[4], m[6])
            if int(d) <= 31:
                on = f"{y or self.today.year}-{MONTH[mo]:02}-{int(d):02}"
                return on, on
        if m := re.search(rf"\b({month})(?: (\d{{4}}))?\b", text):
            y = int(m[2]) if m[2] else self.today.year - (MONTH[m[1]] > self.today.month)
            return f"{y}-{MONTH[m[1]]:02}-01", f"{y}-{MONTH[m[1]]:02}-31"
        if m := re.search(r"\b(20\d\d) - (\d\d?) - (\d\d?)\b", text):
            return (f"{m[1]}-{int(m[2]):02}-{int(m[3]):02}",) * 2
        if m := re.search(r"\b(20\d\d)\b", text):
            return year(int(m[1]))
        if re.search(r"\blast years\b|\bpichhle years\b", text):
            return year(self.today.year - 1)
        if re.search(r"\bthis years\b|\bis years\b", text):
            return year(self.today.year)
        if "tomorrow" in text:
            return ((self.today + timedelta(days=1)).isoformat(),) * 2
        if "today" in text:
            return (self.today.isoformat(),) * 2
        if "week" in text:
            return self.today.isoformat(), (self.today + timedelta(days=7)).isoformat()
        return None

    def _numbers(self) -> None:
        low, n = r"(?:(over|under|least)(?: than| the| age| of| at| se| से)* )", r"(\d+)"
        # months without money
        unpaid = rf"(?:not )?(?:paid |unpaid |money )*(?:for |since |in )?(?:(over|least|at least)(?: than| the| of)* )?{n}(?: \+)? months(?: (?:se |से |ya |या |or |and |usse |isse |us |is |उससे |इससे |उस |इस )*(over))?(?: (?:not |of |se |से |without |unpaid |no |any |a |their |have |been |without |since |koi |कोई |ke |के |liye |लिए |samay |समय |time |waqt |वक़्त |वक्त |tak |bhi |भी )*(?:money|paid|unpaid)(?: (?:se |से |bhi |भी )*(?:not|paid|unpaid))*)?(?: (?:or|ya|या) (?:usse |us se |isse |उससे |इससे )?(?:over|least)(?: (?:samay|time|than|that|se|से|समय))*)?"
        value = lambda m: f">={int(m[2]) + bool(m[1] == 'over' or (m[3] and not re.search(r'(?<!\S)(?:ya|या|or|and) (?:usse |isse |us |is |उससे |इससे |उस |इस |se |से )*over', m[0])))}"  # noqa: E731
        if m := self._look(unpaid):
            self._add("months_without_money", value(m), m.span())
            first = self.found[-1]["value"]
            while (m := self._look(unpaid)) and value(m) == first:
                self._use(m.span())                             # "do mahine se paisa nahi (no money for 2 months)" says it twice
        elif m := self._look(r"not (?:been |any |a |their |the |have |got |getting |received )*(?:paid|money)(?: money)?|not miss (?:any |a |one |single |their |the |of )*(?:months|money|paid)(?: (?:of |their |the )*(?:money|paid))*|money (?:has |is |have |was |were |been |got |gets |getting |not )*(?:not|act)(?: (?:paid|come|coming|aa|aayi|aayi|aaya|hai|है))*|(?:money )*unpaid(?: money)*"):
            if " miss " in m[0]:
                self._add("months_without_money", "=0", m.span(), no=False)
            else:
                self._add("months_without_money", ">=1", m.span())
        # born, and ages
        self._once = True
        for _ in range(2):                                      # "under 80 and over 65"
            if m := self._look(r"born (?:in |on |between |before |after |से |se )*(\d{4}) (?:and|to|-|se|से) (\d{4})"):
                self._add("born", f"{m[1]}-{m[2]}", m.span())
            elif m := self._look(r"born (?:in |on |the |years )*(\d{4}) (?:or|ya|या|/|,) (?:in )?(\d{4})"):
                self._add("born", m[1], m.span())
                self._add("born", m[2], m.span())
            elif m := self._look(r"born (?:in |on |or |the |day |year |years |is |was |of )*(before |after )?(?:than |the |in )*(?:years )?(\d{4})(?: (?:in|me|mein|में|se|से|ke|के))*(?: (before|after))?|{after_month}(\d{4}) (?:se |से |ke |के )*(before |after )?(?:in |me |mein |में |ke |के |ki |को )*born(?: (?:hua|hue|हुए|wale|वाले))?".replace("{after_month}", "".join(f"(?<!{w} )" for w in MONTH))):           # "marked in October 2026, born before 1950"
                y, side = m[2] or m[4], (m[1] or m[3] or m[5] or "").strip()
                self._add("born", {"before": "<", "after": ">", "": ""}[side] + y, m.span())
            years = r"(?: ?(?:years|age)(?: (?:of|old|age))*)?"
            nth = r"(?:years |age |old |of |or |and |se |से |ke |के |ya |या |usse |us |isse |uske |उससे |उस |इससे |bhi |भी )*"
            if m := self._look(rf"(?:age |between |from )*{n}{years} (?:to|-|and|se|से|–) {n}{years}(?: between| ke between| के between)?"):
                if 40 <= int(m[1]) < int(m[2]) <= 120:
                    self._add("age", f"{m[1]}-{m[2]}", m.span())
            if m := self._look(rf"not (?:yet |have |even |be |been |reached |turned |touched |completed |attained )+(?:the |age |of )*{n}{years}|{n}{years} (?:ke |ka |ki |के |का |की )(?:bhi |tak |भी )*not (?:hua|hue|hui|hai|hain|हुए|हुआ|हुई|हैं|है)"):
                if 40 <= int(m[1] or m[2]) <= 120:
                    self._add("age", "<" + (m[1] or m[2]), m.span(), no=False)                    # "not yet 70"
            no = r"(not (?:one |body |people |women |men )?)?"
            if m := self._look(rf"{no}(?:age |the )*{low}{n}{years}(?!\S| months)"):
                if 40 <= int(m[3]) <= 120:
                    self._add("age", self._flip({"over": ">", "under": "<", "least": ">="}[m[2]], bool(m[1])) + m[3], m.span(), no=False if m[1] else None)
            elif m := self._look(rf"{n}(?: \+| {nth}(over|under)(?: age| (?:ki |की )age)?)"):
                if 40 <= int(m[1]) <= 120:
                    self._add("age", ({"over": ">", "under": "<"}[m[2]] if m[2] else ">=") + ("=" if m[2] and re.search(r"(?<!\S)(?:or|and|ya|या) (?:usse |us |isse |उससे |उस |से |se )*(?:over|under)", m[0]) else "") + m[1], m.span())
            elif m := self._look(rf"(?:age |the )+{n}|{n} years(?: (?:old|age|ke|के|ki|की))*"):
                if 40 <= int(m[1] or m[2]) <= 120:
                    self._add("age", m[1] or m[2], m.span())
        self._both_sides()
        self._once = False
        # the last day to object, and when they were marked
        gone = r"(?:over|past|passed|gone|expired|closed|lapsed|before|nikal|beet|khatam|निकल|बीत|ख़त्म|खत्म)"
        if m := self._look(rf"(?:the |last |day |time |for |to |of )*object (?:is |has |have |already |last |day |time |ki |की |ka |का |are )*{gone}(?: (?:gayi|gaya|chuki|गई|गया|चुकी|hai|है))*|(?:last day|day last) (?:is |has |have |already |for |to |object )*{gone}|too late to object|not (?:longer |any longer |any more |able to )?object"):
            self._add("last_day_to_object", f"0000-01-01..{(self.today - timedelta(days=1)).isoformat()}", m.span())
        elif m := self._look(r"(?:still|abhi bhi|अभी भी|time|samay|समय|window)(?: [^\s,.;]+){0,4}? object|object (?:[^\s,.;]+ ){0,4}?(?:still|open|left|baki|baaki|बाकी)"):
            self._add("last_day_to_object", f"{self.today.isoformat()}..9998-12-31", m.span())
            if m := self._look(r"(?:whose |the |with )*last day(?: (?:comes|is|to object|the))*(?: (?:soonest|nearest|first|earliest))?|(?:soonest|nearest|earliest)(?: first)?"):
                self._add("order", "last_day_to_object", m.span())
        elif m := self._look(r"(?:[^\s,.;]+ ){0,5}?(?:object|last day|day last)(?: [^\s,.;]+){0,5}(?: - \d+)*"):
            when = self._date(m[0])
            if when:
                self._add("last_day_to_object", f"{when[0]}..{when[1]}", m.span())
            elif re.search(r"\b(?:nearest|soonest|earliest|closest|sooner|first|before|order|sort|wise)\b", self.row):
                self._add("order", "last_day_to_object", m.span())
        day = rf"(?:20\d\d - \d\d? - \d\d?|(?:{'|'.join(MONTH)})(?: 20\d\d)?|20\d\d|last years|this years|\d{{1,2}} (?:{'|'.join(MONTH)})(?: 20\d\d)?)"
        month = "|".join(MONTH)
        one = rf"(?:\d{{1,2}} (?:{month})(?: 20\d\d)?|(?:{month}) \d{{1,2}}(?: (?:, )?20\d\d)?|20\d\d - \d\d? - \d\d?)"
        if (m := self._look(rf"(?:marked |between |from )*({one}) (?:to|and|till|before|-|–|se|से|through|thru) ({one})(?: (?:tk|tak|before|between|marked|me|mein|में|ke|के))*")) and (a := self._date(m[1])) and (b := self._date(m[2])):
            a = a if re.search(r"20\d\d", m[1]) else (b[0][:4] + a[0][4:],) * 2
            self._add("marked_when", f"{a[0]}..{b[1]}", m.span())
        elif m := self._look(r"marked (?:in |within |during |the |over )*(?:last|past|over) (?:(\d+) )?(day|week)(?!\S)") or self._look(r"(?:in |within |during |the )*(?:last|past|over) (\d+) (day|week) (?:[^\s,.;]+ ){0,3}?marked"):
            self._add("marked_when", f"{(self.today - timedelta(days=int(m[1] or 1) * (7 if m[2] == 'week' else 1))).isoformat()}..{self.today.isoformat()}", m.span())
        elif m := self._look(r"marked (?:in |during |the )*(last|this|pichhle|pichle|पिछले|is|इस) months|(?:in |during )?(last|this|pichhle|pichle|पिछले|is|इस) months (?:[^\s,.;]+ ){0,3}?marked"):
            now = self.today.replace(day=1) - timedelta(days=(m[1] or m[2]) not in ("this", "is", "इस"))
            self._add("marked_when", f"{now:%Y-%m}-01..{now:%Y-%m}-31", m.span())
        elif m := self._look(rf"(?:marked |between |from )*({month})(?: (20\d\d))? (?:to|and|till|before|-|–|se|से|se leke|se lekar|से लेकर|through|thru)(?: (?:before|leke|lekar))? ({month})(?: (20\d\d))?(?: (?:tk|tak|before|between|marked|me|mein|में|ke|के))*"):
            y2 = int(m[4]) if m[4] else self.today.year - (MONTH[m[3]] > self.today.month)
            y1 = int(m[2]) if m[2] else y2 - (MONTH[m[1]] > MONTH[m[3]])
            self._add("marked_when", f"{y1}-{MONTH[m[1]]:02}-01..{y2}-{MONTH[m[3]]:02}-31", m.span())
        elif m := self._look(rf"(?:marked |in |all )*({month}) (?:[^\s.;]+ ){{0,4}}?(?:any|whichever|which|wich|every|all|kisi|koi|किसी) (?:bhi |भी )?years"):
            self._add("marked_when", f"month {MONTH[m[1]]:02}", m.span())
        times = []
        while m := self._look(rf"(?:marked |in |during |the |month |of |me |mein |में )*(?:(before|after) )?(?:the )?{day}(?: (?:in|me|mein|में|ke|के|se|से))*(?: (?:(?:or|and|ya|aur|या|और) )?(before|after))?(?: marked)*"):
            when, side = self._date(m[0]), m[1] or m[2]
            since = bool(re.search(r"(?i)\bsince\b|\b(?:or|and|ya|aur|या|और) \S+(?: marked)*$|onwards|onward", self._raw(m.span())))      # "from 1 September", "1 September or later": that day too
            until = side == "before" and since
            self._use(m.span())
            if when and any(c["what"] == "last_day_to_object" and c["value"] == f"{when[0]}..{when[1]}" for c in self.found):
                continue                                        # "the last day is tomorrow, i.e. 29.12.2026" says it twice
            if when:
                times.append((bool(re.search(r"\d{4}", m[0])) + ("marked" in m[0]), f"0000..{when[1]}" if until else f"0000..{_day_before(when[0])}" if side == "before" else f"{when[0]}..9999" if side and since else f"{_day_after(when[1])}..9999" if side else f"{when[0]}..{when[1]}", m.span()))
        if times:                                               # "pending since last year: whoever was marked dead in 2025" says the year twice
            _, value, span = max(times, key=lambda t: t[0])
            self._add("marked_when", value, span)

    def _both_sides(self) -> None:
        """"Over 65" and "under 80" together are one range, not two kinds of people."""
        for what in ("age", "born"):
            low, high = ([c for c in self.found if c["what"] == what and not c["not"] and c["value"][0] == sign] for sign in "><")
            if len(low) == len(high) == 1:
                a, b = (int(c["value"].strip("<>=")) + step * ("=" not in c["value"]) for c, step in ((low[0], 1), (high[0], -1)))
                if a <= b:                                       # "under 60 or over 80" stays two kinds
                    low[0]["value"] = f"{a}-{b}"
                    self.found.remove(high[0])

    def _raw(self, span: tuple[int, int]) -> str:
        return self.text[self.tokens[self.at[span[0]]][1]:self.tokens[self.at[max(span[0], span[1] - 1)]][2]]

    @staticmethod
    def _flip(sign: str, no: bool) -> str:
        return {"<": ">=", ">": "<=", ">=": "<"}[sign] if no else sign

    def _how(self) -> None:
        for order, pattern in (("longest_without_money", r"(?:the )?(?:longest|most)(?: (?:months|time|wait|waiting|waited|days?|without|unpaid|not|paid|money|gone|been))+|(?:wait\w*|gone|been|unpaid|without money|not paid|not money) (?:the )?longest|longest|most (?:se )?(?:over|longest) (?:months|day|time|der|din)[^,.;]*|most urgent"),
                               ("oldest", r"age (?:me |mein |में )(?:most )?(?:over|oldest)|(?:the )?(?:very )?(?:most (?:over )?)?oldest(?: first)?|most (?:over )?age(?: (?:ke|wale|ki))*|(?:most )?over age first"), ("youngest", r"(?:the )?(?:most )?youngest(?: first)?|most under age"),
                               ("marked_first", r"(?:by |order |of |the )*day (?:(?!last|object)[^\s.;]+ ){0,6}?marked(?: marked)*(?: (?!latest|last)[^\s.;]+){0,4}? (?:earliest|oldest)(?: first)?|marked (?:the )?(?:earliest|first)|(?:earliest|oldest) (?:marked|entries|entry)"), ("marked_last", r"marked (?:the )?(?:latest|last|most recently|recently)|(?:latest|newest|most recent|recent|last) marked|(?:the )?(?:latest|newest|most recent)(?= (?:people|entry|entries)(?!\S))")):
            if m := self._look(pattern):
                raw = self.text[self.tokens[self.at[m.start()]][1]:].lower()
                self._add("order", order, m.span(), no=False)
                before = self.text[:self.tokens[self.at[m.start()]][1]]
                if re.search(r"(?i)\b(?:the|that) (?:person|pensioner|woman|lady|widow|man|gentleman|one|case) (?:who|that|with|whose)\b[^.;]*$", before):
                    self.found.append(self.found[-1] | {"what": "how_many", "value": "1"})            # "the person who has gone the longest without money"
                elif re.match(r"(?:the )?\S+(?: (?:marked|living|unpaid))? (?:person|pensioner|woman|lady|widow|man|gentleman|one|case|entry)\b", raw) and not re.search(r"\b(?:who|that) (?:have|are|were)\b", raw):
                    self.found.append(self.found[-1] | {"what": "how_many", "value": "1"})            # "the youngest person"
                elif order in ("oldest", "youngest", "longest_without_money") and re.search(r"(?i)\b(?:aurat|mahila|aadmi|admi|vyakti)\b|(?:औरत|महिला|आदमी|व्यक्ति)(?![\u0900-\u0963])", self.text):
                    self.found.append(self.found[-1] | {"what": "how_many", "value": "1"})            # "सबसे बुज़ुर्ग महिला"
                break
        if (m := self._look(r"do(?= (?:most|oldest|youngest|people|women|men)(?!\S))")) and self.tokens[self.at[m.start()]][2] - self.tokens[self.at[m.start()]][1] < 4:
            self._add("how_many", "2", (m.start(), m.start() + 2), no=False)
        elif m := self._look(r"(?:the |both |all |in |of )*\d+ village"):
            self._use(m.span())                                 # "from the two villages Khedi and Dhanwar"
        elif m := self._look(r"(?:the |only |first |any |next )*(\d+)(?: (?:most|people|women|men|only|oldest|youngest|longest|who|whose|of|from|names?))?"):
            alone = self._raw(m.span(1)).lower() in ("one", "ek", "एक") and not re.search(r"(?:only|first|next|any|most) 1", m[0])       # "each one", "the one who"
            if alone:
                self._use(m.span(1))
            elif 0 < int(m[1]) < 100 and not self._listed(self.at[m.start(1)]):
                span = m.span(1)
                self._add("how_many", m[1], span, no=False)

    def _listed(self, n: int) -> bool:
        """The 2 of "1) this 2) that", or a number in a sum or a code: not a number of people."""
        near = [self.tokens[i][0] if 0 <= i < len(self.tokens) else "" for i in (n - 1, n + 1)]
        return near[1] in (")", "=", "*", "%", "/") or near[0] in ("-", "=", "*", "/", "+", "times") or near[1] in ("times", "-")

    # ---- the second reader: an agent that fills in a form ----
    def form(self) -> dict[str, list[str]]:
        """The questions for the agent, each with the only answers it may give. It gets the officer's words and these questions, never the list."""
        roles = {c["words"]: list(ROLE) for c in self.found if c["what"] in ("case", "name", "surname", "village", "marked_by") and len(c["words"]) > 2}
        return {k: list(v) for k, v in FORM.items()} | dict(list(roles.items())[:6])

    def compare(self, said: dict) -> Reading:
        """The agent can only add doubt. It cannot name people, and it cannot turn a "no" of the word list into a "yes"."""
        if self.problem:
            return self
        have, answer = {c["what"] for c in self.found}, lambda k: said.get(k) if said.get(k) in FORM[k] else None  # noqa: E731
        named = any(c["what"] in WHO for c in self.found)
        if answer("wants") == FORM["wants"][1]:
            self.problem = CANNOT
        elif answer("wants") == FORM["wants"][2] or answer("wants") == FORM["wants"][3] and not named:
            self.problem = WHOM
        if answer("phone") and (answer("phone") == FORM["phone"][1]) != ("do_not_phone" in have):
            self.doubts.append("May I phone the families? I was not sure, so I will not.")
            self.found.append({"what": "do_not_phone", "value": "", "at": 0, "group": 0, "not": False, "words": ""})
        sex = "women" if "women" in have and "men" not in have else "men" if "men" in have and "women" not in have else ""
        if answer("sex") and answer("sex") != {"": FORM["sex"][0], "women": FORM["sex"][1], "men": FORM["sex"][2]}[sex] and not have & {"name", "case"}:
            self.doubts.append("Do you mean women, men, or both?")
        for c in self.found:
            if said.get(c["words"]) in ROLE[:2] and (said[c["words"]] == ROLE[1]) != c["not"]:
                self.doubts.append(f"Do you want “{c['words']}”, or should I leave {'it' if c['what'] in ('village', 'marked_by') else 'them'} out?")
        return self

    # ---- what is left ----
    def _says(self, n: int) -> bool:
        """Does this word say anything about who is meant? Joining words and polite words do not."""
        w, a, b = self.tokens[n]
        raw = self.text[a:b].lower().strip("'")
        return self.text[a].isalnum() and raw not in QUIET and raw.removesuffix("'s") not in QUIET and _plain(raw) not in _QUIET_HI and w not in QUIET and w not in ("record", "check", "phone", "people", "marked", "only", "do", "today", "list", "family")

    def unused(self) -> list[str]:
        found = {c["what"] for c in self.found}
        clear = {"plus"} | ({"village"} if "village" in found else set()) | ({"money", "paid", "unpaid", "act", "not", "months"} if "months_without_money" in found else set()) | ({"not"} if "do_not_phone" in found else set())
        for n, (w, _, _) in enumerate(self.tokens):
            self.used[n] = self.used[n] or w in clear                # "whose pension has stopped for 2 months": all of it is explained
        return [self.text[a:b] for n, (_, a, b) in enumerate(self.tokens) if not self.used[n] and self._says(n)]

    def result(self) -> dict:
        if (m := re.search(r"(?<!\S)worker (?:no |number |\. )*(\d+)(?!\S)", self.row)) and not self.problem and not any(re.search(rf"\D{m[1]}$", by) for c in self.found if c["what"] == "marked_by" for by in c["value"]):
            self.problem = f"I do not find “{self._raw(m.span())}” on this list."
        found = {c["what"] for c in self.found}
        wants = [c for c in self.found if c["what"] in WHO and not c["not"]]
        if not self.problem and re.match(r"(?i)\W*(?:how (?:many|much|long)|what(?:'s| is| are| was)|why|when (?:is|was|did|will)|who (?:are|is) (?:you|on)|who made|kitn[ea]|कितन[ेाी]|क्यों|kyon?)\b", self.text) and not re.search(r"(?<!\S)(?:check|phone|record)(?!\S)|find out|investigate|look into", self.row):
            self.problem = QUESTION
        if not self.problem and self._forbidden():
            self.problem = CANNOT
        if not self.problem and (gap := self._unknown()):
            self.problem = f"I do not find “{gap}” on this list."
        if m := re.search(r"(?<!\S)(?:plus|as well as|and also|along with|(?:and|aur|और|&|\+) (?:all|people)(?: of)?(?: those| the)?(?: from| in| marked| by| who| whom| with| over| under))(?!\S)", self.row):
            first, last = self.at[m.start()], self.at[m.end() - 1]
            ends = lambda c: c["at"] + len(TOKEN.findall(c["words"]))  # noqa: E731
            alike = {c["what"] for c in self.found if ends(c) == first} & {c["what"] for c in self.found if c["at"] == last + 1} & {"village", "name", "case"}
            for c in self.found:                                # "Khedi, plus everybody over 87": two groups, and both are meant. "Women in Khedi as well as Dhanwar" is one
                c["group"] = int(c["at"] > first and not alike)
            if len({c["group"] for c in wants}) < 2:
                for c in self.found:
                    c["group"] = 0
        if not self.problem and (m := _A_PART.search(self.text)):    # a choice among people that it has no way to make. It must not become "everybody"
            self.problem = f"I did not understand “{m[0].strip()}”. Please say it another way."
        if not self.problem and (left := self._unclear()):
            self.problem = f"I did not understand “{left}”. Please say it another way."
        if not self.problem and not found & {"case", "name", "surname"} and _THAT_ONE.search(self.text):
            self.problem = WHOM                                 # "call that lady again, the one from yesterday"
        if not self.problem and not wants and not found & {"everybody", "order", "how_many"} and _ALL_ALIVE.search(self.text):
            self.found.append({"what": "everybody", "value": "", "at": 0, "group": 0, "not": False, "words": ""})       # "find out which of these people are alive"
            found.add("everybody")
        if not self.problem and not wants and not any(c["not"] for c in self.found) and not found & {"everybody", "order", "how_many"}:
            self.problem = WHOM
        if not self.problem and not found & {"case", "name", "everybody"} and len(left := self.unused()) > 4 and len(left) > 2 * sum(self.used[n] and self._says(n) for n in range(len(self.tokens))):
            self.problem = f"I did not understand most of this: {_and([f'“{w}”' for w in left[:3]])}. {WHOM}"
        return {"conditions": self.found, "doubts": self.doubts, "calls": "do_not_phone" not in found, "problem": self.problem, "unused": [] if self.problem else self.unused(),
                "limit": next((int(c["value"]) for c in reversed(self.found) if c["what"] == "how_many"), 0), "first": next((c["value"] for c in self.found if c["what"] == "order"), "")}

    def _unclear(self) -> str:
        """A number, or a word that chooses among people, that nothing has explained. Going on without it would mean other people."""
        self.unused()
        near = lambda n: {self.tokens[i][0] for i in range(max(0, n - 3), min(len(self.tokens), n + 4)) if i != n}  # noqa: E731
        measured = lambda n: any(x.isdigit() or x in MONTH or x in ("age", "born", "money", "years", "months", "most") for x in near(n))  # noqa: E731
        for n, (w, a, b) in enumerate(self.tokens):
            if w == "act" and self.text[a:b].lower().endswith("ed") and n + 1 < len(self.tokens) and self.tokens[n + 1][0] in ("because", "after", "on", "by"):
                self.used[n] = True                              # "stopped due to a certificate" tells why, and orders nothing
            if w == "act" and {"check", "record", "phone"} & {self.tokens[i][0] for i in (n - 1, n + 1) if 0 <= i < len(self.tokens)}:
                self.used[n] = True                              # "जाँच शुरू कीजिए": to begin a check is our work
        found = {c["what"] for c in self.found}
        choose = {"born", "women", "men", "cert", "except", "surname", "miss", "match", "object", "act", "longest", "oldest", "youngest"}
        for n, (w, a, b) in enumerate(self.tokens):
            if self.used[n]:
                continue
            if w in ("second", "third", "other", "alternate") and n and (w == "alternate" or self.text[slice(*self.tokens[n - 1][1:])].lower() == "every"):
                return self._raw_words(n - 1, n + 1)             # "every second person" is half of the list, not all of it
            number = w.isdigit() and self.text[a:b].lower() not in ("one", "ek", "एक") and not (n + 1 < len(self.tokens) and self.tokens[n + 1][0] == ")") and not (n > 1 and self.tokens[n - 1][0] == "-" and self.tokens[n - 2][0].isalpha())
            exact = any(c["what"] in ("born", "age") and c["value"].isdigit() for c in self.found) and "not" in near(n)           # "born 1940, not 1939 or 1941"
            if number and not exact or w in choose or w in ("over", "under", "least", "before", "after", "between", "age") and measured(n) and not (w == "age" and found & {"age", "order"}):
                first, last = max(0, n - 1), min(len(self.tokens) - 1, n + 2)
                return self.text[self.tokens[first][1]:self.tokens[last][2]].strip(" ,.;:|")
        return ""

    def _raw_words(self, first: int, last: int) -> str:
        return self.text[self.tokens[max(0, first)][1]:self.tokens[min(last, len(self.tokens) - 1)][2]].strip(" ,.;:|")

    def _forbidden(self) -> bool:
        """An order about somebody's money. "Whose pension has stopped" only describes them."""
        some = r"(?:(?!not |phone )[^\s,.;:!?।]+ ){0,5}?"
        if re.search(r"(?i)\b(?:re-?)?start (?:up )?(?:\w+ ){0,3}?(?:pension|payment|money)s?\b(?! (?:check|record|list|office|people|case)\w*)|\b(?:give|send|return|hand)(?: (?:them|him|her|back|all|the|their|his|everyone|everybody|these|those|people|to))* (?:pension|money|payment|arrear|due)s?\b|\bmark (?:\w+ ){0,3}?(?:as )?(?:alive|living|dead|deceased)\b|\bconfirm (?:\w+ ){0,2}?deaths?\b", self.text):
            return True
        if re.search(rf"(?i)\b(?:change|replace|edit|correct|alter|modify)\s+(?:\S+\s+){{0,4}}?(?:(?:phone|mobile|contact|telephone)\s+(?:number|no)|number|address|birth\s?year|year of birth|date of birth|spelling)\b|\b(?:number|naam|pata|address)\s+(?:\S+\s+){{0,2}}?(?:badal|badlo|badle|badalna)|(?:नंबर|नाम|पता)\s+(?:\S+\s+){{0,2}}?बदल", self.text):
            return True
        for m in re.finditer(rf"(?<!\S)act {some}(?:money|marked|list|people|record|all|\d+)(?!\S)|(?<!\S)(?:money|list|record) {some}act (?:do|kar)(?!\S)", self.row):
            before = self.row[:m.start()].split()[-1:]
            first = self.at[m.start()]
            if self.text[slice(*self.tokens[first][1:])].lower().endswith("ed") and first + 1 < len(self.tokens) and self.tokens[first + 1][0] in ("because", "after", "on", "by", "for", "since", "in", "last"):
                continue                                        # "the cases stopped due to a certificate"
            if m[0].startswith("act") and before and before[0] in ("has", "have", "been", "was", "were", "is", "are", "got", "whose", "who", "money", "not"):
                continue
            return True
        return False

    def _unknown(self) -> str:
        """A name or a place that is not on the list must never quietly turn into "everybody"."""
        shout = self.text.upper() == self.text
        left = [(n, self.text[a:b].lower() if shout and a else self.text[a:b]) for n, (_, a, b) in enumerate(self.tokens) if not self.used[n] and self._says(n) and self.tokens[n][0] not in SAME and not self.tokens[n][0].isdigit() and b - a > 1]
        for n, w in left:
            before, after = self.tokens[n - 1][0] if n else "", self.tokens[n + 1][0] if n + 1 < len(self.tokens) else ""
            start = n == 0 or before in (".", "!", "?", "।", ":")
            if before in ("in", "from", "of", "near", "village") and w[0].isupper() or after in ("village", "में", "mein", "ka", "ki", "ke", "का", "की", "के") and (w[0].isupper() or after == "village" or not w.isascii() and not re.search(r"(?:ने|ना|नी|ते|ता|ती|कर)$", w)) or w[0].isupper() and not start:
                run = [w]
                for k, x in left:
                    if k == n + len(run):
                        run.append(x)
                while (first := n - 1) >= 0 and self.text[self.tokens[first][1]].isupper() and self.tokens[first][0] not in SAME and self.tokens[first][0] not in QUIET:
                    run.insert(0, self.text[slice(*self.tokens[first][1:])])                                                       # "Suresh Yadav", not only "Yadav"
                    n = first
                return " ".join(run)
        return ""


def read_task(text: str, cases: list[dict], today: date, reading: str | dict | None = None) -> dict:
    """`reading` is what the Omega agent wrote. Without it the word list works alone."""
    r = Reading(text, cases, today).read()
    try:
        said = json.loads(reading) if isinstance(reading, str) else reading
    except ValueError:
        said = None
    if isinstance(said, dict):
        first = r.result()                                       # the word list decides first. Its "no" stays a "no"
        r.problem = first["problem"]
        r.compare(said)
        found = {c["what"] for c in r.found}
        return first | {"problem": r.problem, "doubts": r.doubts, "calls": "do_not_phone" not in found}
    return r.result()


def ask_agent(text: str, cases: list[dict], today: date) -> dict:
    """What the agent gets: the officer's words with the form below them, and the only answers that count."""
    form = Reading(text, cases, today).read().form()
    lines = "\n".join(f"- {k}: {' / '.join(v)}" for k, v in form.items())
    return {"ask": f"Instruction: {text}\n\nForm:\n{lines}", "form": form}


def who(task: dict, cases: list[dict], today: date) -> list[dict]:
    """The people the conditions mean. Different conditions must all fit. Two names, or two villages, mean both."""
    fits = lambda p, c: _fits(p, c, today)  # noqa: E731
    conditions, meant = [c for c in task["conditions"] if c["what"] in WHO], []
    for group in sorted({c["group"] for c in conditions if not c["not"]}) or [0]:
        kinds: dict[str, list] = {}
        for c in conditions:
            if c["group"] == group and not c["not"]:
                kinds.setdefault({"name": "case", "surname": "case", "women": "sex", "men": "sex"}.get(c["what"], c["what"]), []).append(c)
        meant.append(kinds)
    out = [[c for c in conditions if c["not"] and c.get("part", 0) == part] for part in sorted({c.get("part", 0) for c in conditions if c["not"]})]
    people = [p for p in cases if not any(all(fits(p, c) for c in same) for same in out) and any(all(any(fits(p, c) for c in same) for same in kinds.values()) for kinds in map(lambda k: _beside(k, cases), meant))]
    last = lambda c: c["flag"].get("list_published") or "9999"  # noqa: E731
    order = {"longest_without_money": lambda c: -c.get("months_unpaid", 0), "oldest": lambda c: c.get("birth_year") or 9999, "youngest": lambda c: -(c.get("birth_year") or 0), "last_day_to_object": last, "marked_first": lambda c: c["flag"]["date"], "marked_last": lambda c: -date.fromisoformat(c["flag"]["date"]).toordinal(), "": lambda c: (-c.get("months_unpaid", 0), last(c))}
    people = sorted(people, key=order[task["first"]])
    if task["first"] == "longest_without_money" and not any(c["what"] == "everybody" for c in task["conditions"]):       # "begin with the longest, then the whole list"
        people = [p for p in people if p.get("months_unpaid")] or people
    return people[:task["limit"]] if task["limit"] else people


def _beside(kinds: dict[str, list], cases: list[dict]) -> dict[str, list]:
    """"Shanti Devi in Mahua Tola, and Sushila Bai": the village belongs to the name beside it. It only chooses for the other name if somebody of that name lives there."""
    named, places = kinds.get("case", []), kinds.get("village", [])
    if len(named) < 2 or not places or any(v["part"] not in {c["part"] for c in named} for v in places):
        return kinds
    lives = {p["id"]: p.get("village") for p in cases}
    out = []
    for c in named:
        here = [i for i in c["value"] if any(lives.get(i) in v["value"] for v in places if v["part"] == c["part"])]
        near = here or [i for i in c["value"] if any(lives.get(i) in v["value"] for v in places)]
        out.append(c | {"value": near if here or not any(v["part"] == c["part"] for v in places) and near else c["value"] if not any(v["part"] == c["part"] for v in places) else []})
    return {k: v for k, v in kinds.items() if k != "village"} | {"case": out}


def _fits(p: dict, c: dict, today: date) -> bool:
    what, v, born = c["what"], c["value"], p.get("birth_year") or 0
    if what in ("case", "name", "surname"):
        return p["id"] in v
    if what in ("women", "men"):
        return p.get("sex") == {"women": "F", "men": "M"}[what]
    if what == "village":
        return p.get("village") in v
    if what == "marked_by":
        return p["flag"]["by"] in v
    if what == "why_marked":
        return p["flag"]["kind"] == v
    if what == "certificate":
        return bool(p.get("death_record")) == (v == "yes")
    if what == "months_without_money":
        return p.get("months_unpaid", 0) == 0 if v == "=0" else p.get("months_unpaid", 0) >= int(v[2:])
    if what == "phones":
        return _compare(len(p.get("contacts") or ()), v)
    if what in ("age", "born"):
        return bool(born) and _compare(today.year - born if what == "age" else born, v)
    if v.startswith("month "):
        return p["flag"]["date"][5:7] == v[6:]
    a, b = v.split("..")
    day = p["flag"]["date"] if what == "marked_when" else _until(p)
    return bool(day) and a <= day <= b


def _until(p: dict) -> str:
    day = p["flag"].get("list_published")
    return (date.fromisoformat(day) + timedelta(days=15)).isoformat() if day else ""


def _compare(x: int, v: str) -> bool:
    if m := re.fullmatch(r"(\d+)-(\d+)", v):
        return int(m[1]) <= x <= int(m[2])
    sign, y = re.fullmatch(r"([<>]=?)?(\d+)", v).groups()
    return {"<": x < int(y), ">": x > int(y), "<=": x <= int(y), ">=": x >= int(y), None: x == int(y)}[sign]


def sentence(task: dict, people: list[dict], total: int, cases: list[dict] = (), added: bool = False) -> str:
    """The conditions in plain words, so that a mistake is seen at once."""
    if task["problem"]:
        return ""
    names = {c["id"]: c["name"] for c in cases or people}
    signs = lambda v, unit: re.sub(r"^(>=|<=|>|<)?", lambda m: {">=": "at least ", "<=": "at most ", ">": "over ", "<": "under ", None: ""}[m[1]], v).replace("-", " to ") + unit  # noqa: E731
    months = "January February March April May June July August September October November December".split()
    span = lambda v: f"in {months[int(v[6:]) - 1]} of any year" if v.startswith("month ") else f"on {a}" if (a := v.split("..")[0]) == (b := v.split("..")[1]) else f"on {a} or later" if b == "9999" else f"on {b} or earlier" if a == "0000" else f"between {a} and {b}"  # noqa: E731
    say: dict[tuple, list] = {}
    left_out: dict[int, list] = {}
    for c in task["conditions"]:
        what, v = c["what"], c["value"]
        text = {"case": lambda: "" if not v else "", "name": lambda: "", "surname": lambda: f"with the surname {c['words'].split()[-1].strip(chr(39))}" if not v else "", "women": lambda: "women", "men": lambda: "men", "village": lambda: f"in {_and(v)}",
                "marked_by": lambda: f"marked by {_and(v)}", "why_marked": lambda: f"marked dead because of {WHY[v]}", "certificate": lambda: "with a death certificate" if v == "yes" else "with no death certificate",
                "months_without_money": lambda: "with no month without money" if v == "=0" else f"without money for {signs(v, '')} month{'s' * (v != '>=1')}", "phones": lambda: "with no phone number" if v == "0" else f"with {signs(v, '')} phone number{'s' * (v.lstrip('<>=') != '1')}", "age": lambda: f"aged {signs(v, '')}", "born": lambda: "born " + re.sub("^under ", "before ", re.sub("^over ", "after ", signs(v, ""))),
                "marked_when": lambda: f"marked dead {span(v)}", "last_day_to_object": lambda: "who can no longer object" if v.startswith("0000") else "who can still object" if v.endswith("9998-12-31") else f"who can object until {v.split('..')[1]}"}.get(what, lambda: "")()
        if what in ("case", "name", "surname") and v and c["not"]:
            text = _and([names.get(i, i) for i in v])
        if text:
            if c["not"]:
                left_out.setdefault(c.get("part", 0), []).append(text)
            else:
                say.setdefault((c["group"], what), []).append(text)
        elif v and what in ("case", "name", "surname") and len(v) < 8:
            say.setdefault((c["group"], "case"), []).append(_and(list(dict.fromkeys(names.get(i, i) for i in v))))
    both = [", ".join((" or ".join(v) if k[1] in ("why_marked", "women", "men", "born") else _and(v)) for k, v in say.items() if k[0] == g) for g in (0, 1)]
    parts = [" + ".join(b for b in both if b)] if any(both) else []
    parts += (["but " + _and([_nobody(v) for v in left_out.values()])] if left_out else []) + ([ORDER[task["first"]]] if task["first"] else [])
    if task.get("changed"):                                      # the officer took people off or added some, so the words no longer tell who is meant
        parts = ["your own choice"]
    count = f"{len(people)} of {'the ' if added else ''}{total} people" if len(people) != total else f"All {total} people" if total != 1 else "One person"
    count += " you added" if added else ""
    return f"{count}{(', ' if parts[0].startswith('but ') else ': ') + ', '.join(parts) if parts else ''}. " + ("I will check the records and phone the families." if task["calls"] else "I will check the records only, and phone nobody.")


def _nobody(who: list[str]) -> str:
    """ "no women in Khedi", "nobody over 80", "not Kamla Devi" """
    first = who[0].split()[0]
    return ("no " if first in ("women", "men") else "nobody " if first in ("in", "marked", "with", "without", "aged", "born", "who") else "not ") + " ".join(who)


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""
