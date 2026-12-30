"""A one-page letter the family can carry to the office, in Hindi and English. It says what was found, not what is decided."""

from html import escape

FOUND = {"no_proof": ("No death certificate was found behind this mark.", "इस एंट्री के पीछे कोई मृत्यु प्रमाण पत्र नहीं मिला।"),
         "record_other": ("The death record appears to be another person's.", "मृत्यु का रिकॉर्ड किसी दूसरे व्यक्ति का लगता है।"),
         "record_unsure": ("The death record does not clearly match this person.", "मृत्यु का रिकॉर्ड इस व्यक्ति से साफ़ मेल नहीं खाता।"),
         "household_match": ("The death record fits another member of the same household.", "मृत्यु का रिकॉर्ड इसी परिवार के किसी दूसरे सदस्य से मेल खाता है।"),
         "activity": ("Something was done in person after the reported date of death.", "बताई गई मृत्यु की तारीख के बाद व्यक्ति ने खुद उपस्थित होकर काम किया है।"),
         "said_alive": ("The family told us on the phone that this person is living.", "परिवार ने फ़ोन पर बताया कि ये जीवित हैं।"),
         "explains_mark": ("The family says the death on record is another person's, and the record fits that person.", "परिवार ने बताया कि मृत्यु किसी और की हुई है, और रिकॉर्ड उसी व्यक्ति से मेल खाता है।"),
         "spoke_to_them": ("We spoke on the phone to a person who gave the right answers for this pensioner.", "हमने फ़ोन पर उनसे बात की और उनके जवाब सही थे।")}


DECIDED = {"found_living": ("The officer has recorded: found living.", "अधिकारी ने दर्ज किया है: ये जीवित पाए गए।"), "keep": ("The officer has recorded: do not stop this pension.", "अधिकारी ने दर्ज किया है: यह पेंशन न रोकी जाए।"),
           "visit": ("The officer has asked for a visit to the house.", "अधिकारी ने घर जाकर जाँच करने को कहा है।"), "close": ("The officer has recorded this person as deceased.", "अधिकारी ने इन्हें दिवंगत दर्ज किया है।")}


def letter(c: dict) -> str:
    kinds = {e["kind"] for e in c["evidence"] if not e.get("set_aside")}
    items = [v for k, v in FOUND.items() if k in kinds]
    last = (c.get("decisions") or [None])[-1]
    if last:
        day = "-".join(reversed(last["at"][:10].split("-")))
        items.append(tuple(f"{x} ({day})" for x in DECIDED[last["decision"]]))
    e = lambda x: escape(str(x or ""))  # noqa: E731
    li = lambda i: "".join(f"<li>{e(x[i])}</li>" for x in items) or (["<li>The check has not finished yet.</li>", "<li>जाँच अभी पूरी नहीं हुई है।</li>"] if c["status"] in ("new", "open", "waiting") else ["<li>The check has finished. It found nothing that shows whether this person is living.</li>", "<li>जाँच पूरी हो गई है। इसमें ऐसा कुछ नहीं मिला जिससे पता चले कि ये जीवित हैं या नहीं।</li>"])[i]  # noqa: E731
    return f"""<!doctype html><html lang="hi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Letter for case {e(c['id'])}</title>
<style>@font-face{{font-family:Hind;src:url(/static/fonts/Hind-Regular.ttf)}}@font-face{{font-family:Hind;font-weight:600;src:url(/static/fonts/Hind-SemiBold.ttf)}}
body{{font:17px/1.55 Hind,"Nirmala UI",sans-serif;color:#17212b;max-width:720px;margin:32px auto;padding:0 24px}}h1{{font-size:24px;margin:0}}h2{{font-size:18px;margin:24px 0 4px}}table{{border-collapse:collapse;margin:16px 0}}td{{padding:4px 20px 4px 0;vertical-align:top}}td:first-child{{color:#566370}}ul{{margin:4px 0 0;padding-left:22px}}.no{{border-top:1px solid #c9d0cc;margin-top:28px;padding-top:12px;color:#566370}}button{{font:600 16px Hind,sans-serif;padding:10px 18px;border:0;border-radius:6px;background:#17486b;color:#fff;cursor:pointer}}@media print{{button{{display:none}}body{{margin:0}}}}</style>
<button onclick="print()">Print this letter</button>
<h1 style="margin-top:20px">पेंशन जाँच का पत्र · Letter about a pension check</h1>
<table><tr><td>नाम · Name</td><td><b>{e(c.get('name_hi') or c['name'])}</b> · {e(c['name'])}</td></tr><tr><td>केस नंबर · Case number</td><td>{e(c['id'])}</td></tr><tr><td>गाँव · Village</td><td>{e(c.get('village'))}</td></tr><tr><td>तारीख · Date</td><td>{e('-'.join(reversed(c['now'][:10].split('-'))))}</td></tr></table>
<p>सरकारी रिकॉर्ड में इन्हें मृत दर्ज किया गया है। हमारी जाँच में यह मिला:</p><ul>{li(1)}</ul>
<p>कृपया यह पत्र, आधार कार्ड और बैंक पासबुक लेकर पेंशन कार्यालय जाएँ, या अधिकारी के घर आने पर दिखाएँ।</p>
<h2>In English</h2><p>Government records mark this person as dead. Our check found:</p><ul>{li(0)}</ul>
<p>Please take this letter, the Aadhaar card and the bank passbook to the pension office, or show them when an officer visits.</p>
<p class="no">यह पत्र जीवित होने का प्रमाण पत्र नहीं है। फ़ैसला अधिकारी करेंगे। इसके लिए किसी को पैसे न दें।<br>This letter is not a life certificate. An officer decides. Do not pay anyone for this.</p></html>"""
