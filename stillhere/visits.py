"""The list an officer prints and takes to the villages: who to meet, when, and what to tick.

Paper gets seen. So it never says why somebody is on the list, what a caller said about the family, or who may be in danger. It only
says "read the file before you go", and the reasons stay in the app.
"""

import re
from html import escape

FIRST = {"needs_help", "harm", "threat", "private", "hungry", "asked_for_money", "pressure", "missing", "do_not_disturb", "harm_caller"}      # something the visitor must know before knocking
RELATION = {"husband": "पति", "father": "पिता", "wife": "पत्नी", "mother": "माता"}
TICK = [("इनसे मिला, चेहरा और पहचान पत्र मिलाया", "Met them, and compared the face with an identity card"), ("घर पर नहीं मिले, फिर जाना है", "Not at home. Go again"),
        ("यहाँ नहीं रहते, नया पता:", "Does not live here. New address:"), ("परिवार के अनुसार देहांत हो गया। प्रमाण पत्र नंबर:", "The family says they have died. Certificate number:")]


def best_time(evidence: list[dict]) -> str:
    """The family's own words about when to come, from the last call that has any."""
    said = [re.search("“(.+)”", e["text"]) for e in evidence if e["kind"] == "visit_time" and not e.get("set_aside") and e["text"].startswith("Asked when")]
    return next((m[1] for m in reversed(said) if m), "")


def visit_list(people: list[dict], today: str) -> str:
    """`people` are whole case files. Those who cannot wait come first, then village by village."""
    e = lambda x: escape(str(x or ""))  # noqa: E731
    day = lambda x: "-".join(reversed(x[:10].split("-")))  # noqa: E731

    def one(c, where=False):
        when, careful = best_time(c["evidence"]), any(x["kind"] in FIRST and not x.get("set_aside") for x in c["evidence"])
        born = f" · जन्म {c['birth_year']} · born {c['birth_year']}" if c.get("birth_year") else ""
        return f"""<article><h3>{e(c.get('name_hi') or c['name'])} · {e(c['name'])}</h3>
<p>{e(RELATION.get(c.get('relation'), ''))} · {e(c.get('relation'))}: {e(c.get('relation_name_hi') or c.get('relation_name') or '____________')}{f" · {e(c['relation_name'])}" if c.get('relation_name_hi') else ''}{born} · केस · case {e(c['id'])}</p>
{f"<p>गाँव · Village: <b>{e(c.get('village_hi') or '')} {e(c.get('village'))}</b></p>" if where else ''}{f"<p>घर पर कब मिलेंगे, परिवार के शब्दों में · When to come, in the family's words: <b>“{e(when)}”</b></p>" if when else ''}{'<p class="careful">जाने से पहले केस फ़ाइल पढ़ें। दूसरों के सामने इस पर बात न करें। · Read the case file before you go. Do not talk about it in front of others.</p>' if careful else ''}
<ul>{''.join(f'<li>{hi}<br><span>{en}</span></li>' for hi, en in TICK)}</ul><p class="sign">तारीख · Date ______________ अधिकारी · Officer ____________________</p></article>"""

    now = [c for c in people if c["advice"] == "urgent"]
    rest = sorted((c for c in people if c["advice"] != "urgent"), key=lambda c: (c.get("village") or "~", c["name"]))
    villages = dict.fromkeys(c.get("village") or "" for c in rest)
    parts = [f"<h2>आज ही जाएँ · Go today</h2>{''.join(one(c, True) for c in now)}"] if now else []
    for v in villages:
        here = [c for c in rest if (c.get("village") or "") == v]
        parts.append(f"<h2>{e(here[0].get('village_hi') or '')} {e(v) or 'गाँव दर्ज नहीं · Village not recorded'} <small>({len(here)})</small></h2>{''.join(map(one, here))}")
    return f"""<!doctype html><html lang="hi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Visit list, {day(today)}</title>
<style>@font-face{{font-family:Hind;src:url(/static/fonts/Hind-Regular.ttf)}}@font-face{{font-family:Hind;font-weight:600;src:url(/static/fonts/Hind-SemiBold.ttf)}}
body{{font:16px/1.5 Hind,"Nirmala UI",sans-serif;color:#17212b;max-width:760px;margin:32px auto;padding:0 24px}}h1{{font-size:24px;margin:20px 0 4px}}h2{{font-size:19px;margin:28px 0 0;border-bottom:2px solid #17212b}}h2 small{{font-weight:400}}h3{{font-size:18px;margin:0}}p{{margin:4px 0}}article{{border-bottom:1px solid #c9d0cc;padding:14px 0;break-inside:avoid}}ul{{list-style:none;padding:0;margin:8px 0;display:grid;grid-template-columns:1fr 1fr;gap:8px 24px}}li{{position:relative;padding-left:26px;line-height:1.3}}li:before{{content:"";position:absolute;left:0;top:2px;width:14px;height:14px;border:1.5px solid #17212b}}li span{{color:#566370;font-size:14px}}.careful{{font-weight:600}}.sign{{margin-top:14px}}.no{{color:#566370}}button{{font:600 16px Hind,sans-serif;padding:10px 18px;border:0;border-radius:6px;background:#17486b;color:#fff;cursor:pointer}}@media(max-width:560px){{ul{{grid-template-columns:1fr}}}}@media print{{button{{display:none}}body{{margin:0;max-width:none}}}}</style>
<button onclick="print()">Print this list</button>
<h1>घर जाकर मिलने की सूची · Visit list</h1><p>{day(today)} · {len(people)} {'person' if len(people) == 1 else 'people'}</p>
<p class="no">कारण इस काग़ज़ पर नहीं लिखे हैं, क्योंकि काग़ज़ कोई भी देख सकता है। वे केस फ़ाइल में हैं। · The reasons are not on this paper, because anybody may see it. They are in the case files.</p>
{''.join(parts) or '<p>अभी किसी के घर नहीं जाना है। · Nobody needs a visit at the moment.</p>'}</html>"""
