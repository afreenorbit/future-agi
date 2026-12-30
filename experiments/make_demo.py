"""Eight made-up cases for the demo. Each one copies the KIND of mistake a real report describes; nobody here is real."""

import json
from pathlib import Path

C = lambda i, who, name, hi, persona, lang="hi", **k: {"id": i, "who": who, "name": name, "name_hi": hi, "number": "00000" + i.replace("-", "").rjust(5, "0")[-5:], "lang": lang, "persona": persona, **k}  # noqa: E731
CASES = [
    dict(id="101", name="Kamla Devi", name_hi="कमला देवी", sex="F", relation="husband", relation_name="Ram Prasad", relation_name_hi="राम प्रसाद", birth_year=1946, village="Rampur Kalan", months_unpaid=0,
         flag=dict(kind="field_report", by="Worker 7", date="2026-12-10", claimed_date="2026-11-20", note="Not found at home. Neighbour said she is no more."), death_record=None, household=[], activity=[],
         contacts=[C("1011", "daughter-in-law", "Sunita", "सुनीता", "alive"), C("1012", "neighbour", "Mahesh", "महेश", "dead", reported_death=True)], truth=dict(living=True, died="2026-11-20", mixup=False)),
    dict(id="102", name="Parvati Bai", name_hi="पार्वती बाई", sex="F", relation="husband", relation_name="Nathu Lal", relation_name_hi="नाथू लाल", birth_year=1958, village="Bhojpura", months_unpaid=2,
         flag=dict(kind="certificate", by="Block office", date="2026-10-28", claimed_date="2026-10-02"), death_record=dict(reg_no="D-4471", name="Parvati Bai", relation_name="Kishan Das", birth_year=1935, village="Bhojpura", sex="F", date="2026-10-02"),
         household=[dict(name="Gulab Bai", name_hi="गुलाब बाई", relation="mother", birth_year=1935, sex="F", relation_name="Kishan Das")], activity=[],
         contacts=[C("1021", "self", "Parvati Bai", "पार्वती बाई", "alive"), C("1022", "son", "Dinesh", "दिनेश", "alive")], truth=dict(living=True, died="2026-10-02", mixup=True)),
    dict(id="103", name="Ramesh Singh", name_hi="रमेश सिंह", sex="M", relation="father", relation_name="Bhagwan Singh", relation_name_hi="भगवान सिंह", birth_year=1951, village="Naya Gaon", months_unpaid=1,
         flag=dict(kind="data_match", by="Database link", date="2026-11-15", claimed_date="2026-09-03"), death_record=dict(reg_no="D-3902", name="Rameshwar Singh", relation_name="Lakhan Singh", birth_year=1938, village="Naya Gaon", sex="M", date="2026-09-03"),
         household=[], activity=[dict(date="2026-11-06", what="Collected ration with a fingerprint", in_person=True)], contacts=[C("1031", "self", "Ramesh Singh", "रमेश सिंह", "alive")], truth=dict(living=True, died="2026-09-03", mixup=True)),
    dict(id="104", name="Hariram Das", name_hi="हरिराम दास", sex="M", relation="father", relation_name="Mohan Das", relation_name_hi="मोहन दास", birth_year=1940, village="Sundarpur", months_unpaid=0,
         flag=dict(kind="certificate", by="Block office", date="2026-12-05", claimed_date="2026-11-11"), death_record=dict(reg_no="D-5120", name="Hari Ram Das", relation_name="Mohan Das", birth_year=1941, village="Sundarpur", sex="M", date="2026-11-11"),
         household=[], activity=[], contacts=[C("1041", "son", "Prakash", "प्रकाश", "dead"), C("1042", "daughter", "Usha", "उषा", "dead")], truth=dict(living=False, died="2026-11-11", mixup=False)),
    dict(id="105", name="Babulal Prasad", name_hi="बाबूलाल प्रसाद", sex="M", relation="father", relation_name="Girdhari Prasad", relation_name_hi="गिरधारी प्रसाद", birth_year=1945, village="Rampur Kalan", months_unpaid=5,
         flag=dict(kind="field_report", by="Worker 7", date="2026-07-18", claimed_date="2026-06-30"), death_record=None, household=[], activity=[dict(date="2026-08-14", what="Withdrew money at the bank with a fingerprint", in_person=True)],
         contacts=[C("1051", "daughter", "Rekha", "रेखा", "alive")], truth=dict(living=True, died="2026-06-30", mixup=False)),
    dict(id="106", name="Savitri Devi", name_hi="सावित्री देवी", sex="F", relation="husband", relation_name="Dayaram Lal", relation_name_hi="दयाराम लाल", birth_year=1943, village="Khedi", months_unpaid=0,
         flag=dict(kind="missed_check", by="Yearly check", date="2026-12-01", claimed_date=None), death_record=None, household=[], activity=[],
         contacts=[C("1061", "self", "Savitri Devi", "सावित्री देवी", "wrong"), C("1062", "son", "Mukesh", "मुकेश", "silent")], truth=dict(living=True, died="2026-11-01", mixup=False)),
    dict(id="107", name="Phoolmati Devi", name_hi="फूलमती देवी", sex="F", relation="husband", relation_name="Sohan Ram", relation_name_hi="सोहन राम", birth_year=1938, village="Piprauli", months_unpaid=0,
         flag=dict(kind="field_report", by="Worker 3", date="2026-12-08", claimed_date="2026-10-15"), death_record=None, household=[], activity=[],
         contacts=[C("1071", "daughter", "Meena", "मीना", "dead"), C("1072", "brother", "Ganesh", "गणेश", "dead")], truth=dict(living=False, died="2026-10-15", mixup=False)),
    dict(id="108", name="Shivcharan Lal", name_hi="शिवचरण लाल", sex="M", relation="father", relation_name="Jagdish Lal", relation_name_hi="जगदीश लाल", birth_year=1949, village="Mahua Tola", months_unpaid=3,
         flag=dict(kind="missed_check", by="Yearly check", date="2026-09-30", claimed_date=None), death_record=None, household=[], activity=[],
         contacts=[C("1081", "son", "Vijay", "विजय", "later")], truth=dict(living=True, died="2026-09-01", mixup=False)),
]
# Made-up history, so the demo can show what the agent learns about a source of death marks.
HISTORY = [("Worker 7", "91", "living"), ("Worker 7", "92", "living"), ("Worker 7", "93", "dead"), ("Worker 7", "94", "living"), ("Worker 3", "95", "dead"), ("Worker 3", "96", "dead")]

if __name__ == "__main__":
    for c in CASES:
        c["amount"] = 1000
    path = Path(__file__).resolve().parents[1] / "data/demo_cases.json"
    path.write_text(json.dumps({"note": "Made-up people. No real pensioner, number or village.", "cases": CASES, "history": HISTORY}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(CASES), "demo cases")
