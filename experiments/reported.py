"""Experiment 5: real mistakes from the news, put through our record checks.

Each entry uses only what the report says. People are not named here, although some reports name them. Where a check needs
a name, a placeholder is used. This shows which check would have raised a doubt. It does not prove what would have happened.

    python experiments/reported.py
"""

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stillhere import memory  # noqa: E402
from stillhere.agent import Investigator  # noqa: E402
from stillhere.store import Store  # noqa: E402

A, B = "Ramkali Devi", "Shanti Bai"          # placeholders, not the people in the reports
REPORTS = [
    dict(id="sitamarhi", place="Sitamarhi, Bihar", date="2026-12-18", outlet="Prabhat Khabar", url="https://www.prabhatkhabar.com/state/bihar/sitamarhi/living-person-declared-dead-pension-stopped",
         who="A man who runs a tea stall", what="A verification check recorded him as dead. He learned why only when he asked at a service centre.", unpaid="6 months", kind="field_report"),
    dict(id="jamui", place="Jamui, Bihar", date="2026-12-16", outlet="Patna Press", url="https://patnapress.com/jamui-barhat-sitaram-sah-declared-dead-government-records-old-age-pension/",
         who="An 80-year-old man who cannot walk on his own", what="A field worker wrongly marked him dead in the yearly check. He was helped to the block office again and again and sent home.", unpaid="9 months", kind="field_report"),
    dict(id="farrukhabad", place="Farrukhabad, Uttar Pradesh", date="2026-12-12", outlet="Amar Ujala", url="https://www.amarujala.com/uttar-pradesh/farrukhabad/farrukhabad-news-farrukhabad-news-c-222-1-sknp1016-153124-2026-12-12",
         who="An 80-year-old man", what="A worker reported him dead in the yearly check. He says he rang the helpline about eight times. The complaint was closed; the pension had not restarted.", unpaid="Not stated", kind="field_report"),
    dict(id="sant-kabir-nagar", place="Sant Kabir Nagar, Uttar Pradesh", date="2026-11-30", outlet="Amar Ujala", url="https://www.amarujala.com/uttar-pradesh/sant-kabir-nagar/elderly-individuals-declared-dead-in-official-records-are-making-the-rounds-to-get-their-pensions-restored-khalilabad-news-c-205-1-deo1003-173344-2026-11-30",
         who="Four older people of one district", what="Checks of the records put them down as dead. They went to the bank, the block and the district office. One says the record was never put right.", unpaid="2 to 5 years", kind="field_report"),
    dict(id="sitapur", place="Sitapur, Uttar Pradesh", date="2026-11-05", outlet="Amar Ujala", url="https://www.amarujala.com/uttar-pradesh/sitapur/pension-stopped-by-falsely-declaring-a-living-person-dead-sitapur-news-c-102-1-slko1052-167075-2026-11-05",
         who="A 70-year-old man", what="Block staff recorded him as dead. He has been trying to prove he is alive ever since.", unpaid="About 18 months", kind="field_report"),
    dict(id="ballia", place="Ballia, Uttar Pradesh", date="2026-08-22", outlet="Amar Ujala", url="https://www.amarujala.com/uttar-pradesh/varanasi/alive-person-declared-dead-old-age-pension-stopped-fir-lodged-against-bdo-and-panchayat-secretary-2026-08-21",
         who="An 80-year-old man", what="He alleges he was marked dead on purpose, after a village election. He showed a hospital slip and a bank withdrawal from after the date. A court ordered a police case.", unpaid="More than 2 years", kind="field_report",
         claimed="2024-06-22", activity=[{"date": "2025-03-28", "what": "Withdrew ₹1,300 at the bank", "in_person": True}, {"date": "2025-04-11", "what": "Was treated at the district hospital", "in_person": True}]),
    dict(id="haveri", place="Haveri, Karnataka", date="2026-06-18", outlet="ETV Bharat", url="https://www.etvbharat.com/en/state/karnataka-woman-declared-dead-by-mistake-loses-pension-aadhaar-and-ration-benefits-enn26061807364",
         who="A woman who had just lost her mother", what="She applied for her mother's death certificate. The office printed one in her own name. Her pension, ration card and Aadhaar were cancelled.", unpaid="Not stated", kind="certificate", record=dict(name=A)),
    dict(id="muzaffarpur", place="Muzaffarpur, Bihar", date="2026-06-08", outlet="Prabhat Khabar", url="https://www.prabhatkhabar.com/state/bihar/muzaffarpur/living-woman-declared-dead-old-age-pension-stopped-human-rights-commission-muzaffarpur",
         who="A 75-year-old widow", what="The department recorded her as dead. The case went to the human rights commissions.", unpaid="Several months", kind="data_match"),
    dict(id="jhansi", place="Jhansi, Uttar Pradesh", date="2026-04-24", outlet="Amar Ujala", url="https://www.amarujala.com/uttar-pradesh/jhansi/sir-i-am-alive-declared-dead-on-paper-my-old-age-pension-has-been-stopped-for-two-years-jhansi-news-c-11-jhs1019-782216-2026-04-24",
         who="An older woman", what="The records list her as dead. She says she handed in papers and proof again and again and got no answer. At a public hearing the District Magistrate ordered an inquiry.", unpaid="About 2 years", kind="data_match"),
    dict(id="kendrapara", place="Kendrapara, Odisha", date="2026-03-10", outlet="ETV Bharat", url="https://www.etvbharat.com/en/state/etv-bharat-impact-man-declared-dead-in-aadhaar-records-finally-gets-pension-enn26031003500",
         who="A 68-year-old man", what="His Aadhaar was wrongly switched off as “deceased”. His pension and rice came back about 20 days later, after journalists asked.", unpaid="About 20 days", kind="data_match"),
    dict(id="alabama", place="Alabama, United States", date="2026-08-11", outlet="WSFA / Gray News", url="https://www.live5news.com/2026/08/11/man-mistakenly-declared-dead-by-irs/",
         who="A retired man", what="Two digits of a number were probably swapped. He was told nobody had compared the name and address.", unpaid="Not stated", kind="data_match", record=dict(name=B)),
    dict(id="bhilwara", place="Bhilwara, Rajasthan", date="2025", outlet="The Wire", url="https://m.thewire.in/article/rights/companies-gain-elders-lose-in-rajasthans-turn-to-cradle-to-grave-digital-governance/amp",
         who="An 81-year-old woman who is visually impaired", what="Her ₹750 a month stopped in 2022. Nobody told the family why. An activist found the reason on his phone: “Death”.", unpaid="2½ years", kind="data_match"),
    dict(id="haryana", place="Chhichhrana, Haryana", date="2024-01-25", outlet="Al Jazeera", url="https://www.aljazeera.com/economy/2024/1/25/in-india-an-algorithm-declares-them-dead-they-have-to-prove-theyre",
         who="A married couple, both 60", what="A state database listed both as dead. They signed a sworn statement that they were alive. One database was corrected; another was not.", unpaid="About 6 months", kind="data_match"),
]
HARYANA = dict(share=70, stopped=63353, eligible=44050, text="63,353 old-age pensions were stopped using Haryana's family database, for all reasons. In August 2023 the Chief Minister said 44,050 of those people were later found eligible.", outlet="Al Jazeera", url=REPORTS[-1]["url"])
NUMBERS = [
    dict(big="3.29 lakh", text="old-age and widow pensions were stopped in Haryana in three years because the records said “dead”: 277,115 and 52,479. Several thousand of these people were living.", outlet="Al Jazeera, citing the state assembly", url=REPORTS[-1]["url"]),
    dict(big="Over 1 lakh", text="of the 2.97 lakh pensioners Rajasthan had declared dead were marked wrongly, by a newspaper's own estimate in 2016. In the villages its reporters visited, more than half of the people on the lists were living.", outlet="Scroll, citing Dainik Bhaskar", url="https://scroll.in/article/813132/rajasthans-living-dead-thousands-of-pensioners-without-aadhaar-or-bank-accounts-struck-off-lists"),
    dict(big="287", text="pensioners in one district, Farrukhabad in Uttar Pradesh, had been declared dead or not eligible in five years, and were being checked again in November 2026. The newspaper blames careless yearly checks, some of them done from an office chair.", outlet="Amar Ujala", url="https://www.amarujala.com/uttar-pradesh/farrukhabad/287-people-previously-declared-dead-or-ineligible-will-now-resume-receiving-old-age-pensions-farrukhabad-news-c-222-1-frk1001-151405-2026-11-08"),
    dict(big="12,504", text="living people were recorded as dead by US Social Security in 2025. That is about 1 in every 450 death records.", outlet="Kiplinger, citing the official audit", url="https://www.kiplinger.com/retirement/social-security/when-social-security-thinks-youre-dead"),
]


def main():
    now = datetime(2026, 12, 22, 10)
    for r in REPORTS:
        rec = r.pop("record", None)
        case = {"id": r["id"], "name": A, "sex": "", "village": "", "contacts": [{"id": "x", "who": "son", "name": "", "number": "0"}], "household": [], "activity": r.pop("activity", []),
                "flag": {"kind": r["kind"], "by": r["id"], "date": "", "claimed_date": r.pop("claimed", None)}, "death_record": rec and {"date": "", **rec}}
        agent = Investigator(Store(), memory.Memory(memory.InProcess()))
        agent.store.add_case(case, now)
        plan = agent.check_records(r["id"], now)
        ev = agent.store.evidence(r["id"])
        r["checks"] = [{"supports": e["supports"], "kind": e["kind"]} for e in ev]
        r["doubt_from_records"] = any(e["supports"] in ("doubt", "living") for e in ev)
        r["next"] = "phone the family" if plan.action == "call" else plan.advice
    out = {"haryana": HARYANA, "numbers": NUMBERS, "reports": REPORTS, "caught_by_records": sum(r["doubt_from_records"] for r in REPORTS), "needed_the_phone_call": [r["id"] for r in REPORTS if not r["doubt_from_records"]]}
    file = ROOT / "data/reported.json"
    kept = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    out |= {k: v for k, v in kept.items() if k not in out}       # the auditors' findings and the 15-day rule are written by hand in that file
    file.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in REPORTS:
        print(r["id"], r["doubt_from_records"], [c["kind"] for c in r["checks"]], r["next"])


if __name__ == "__main__":
    main()
