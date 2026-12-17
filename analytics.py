import csv, json, random
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter, defaultdict

DATA=Path(__file__).parent/"data"
DATA.mkdir(exist_ok=True)
SUBJECTS=["Математика","Программирование","Английский язык","Физика","История","Базы данных","Алгоритмы","Веб-разработка","Химия","Экономика"]
STATUSES=["Завершено","Отменено","Подтверждено","Ожидает подтверждения"]

def generate_events(count=10000):
    path=DATA/"events_raw.csv"
    start=datetime.now()-timedelta(days=180)
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=["event_id","event_date","event_type","subject","status","rating","duration_minutes","user_key"])
        w.writeheader()
        for i in range(count):
            d=start+timedelta(minutes=random.randint(0,180*24*60))
            status=random.choices(STATUSES,[.62,.12,.16,.10])[0]
            typ=random.choice(["booking","lesson_completed","review_submitted","status_changed"])
            rating=random.randint(1,5) if typ=="review_submitted" else ""
            w.writerow({"event_id":i+1,"event_date":d.isoformat(),"event_type":typ,"subject":random.choice(SUBJECTS),"status":status,"rating":rating,"duration_minutes":random.choice([30,45,60,90]),"user_key":f"anon_{random.randint(1,100)}"})
    return count

def run_etl():
    source=DATA/"events_raw.csv"
    if not source.exists(): generate_events(10000)
    seen=set(); rows=[]; errors=0
    with source.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                key=row["event_id"]
                if key in seen: continue
                seen.add(key)
                dt=datetime.fromisoformat(row["event_date"])
                if row["subject"] not in SUBJECTS: continue
                rating=int(row["rating"]) if row["rating"] else None
                if rating is not None and rating not in range(1,6): rating=None
                rows.append({"event_id":key,"event_date":dt.date().isoformat(),"event_type":row["event_type"],"subject":row["subject"],"status":row["status"],"rating":rating,"duration_minutes":int(row["duration_minutes"])})
            except Exception: errors+=1
    # Parquet when pyarrow is installed; CSV fallback keeps the demo runnable without it.
    try:
        import pandas as pd
        df=pd.DataFrame(rows)
        df.to_parquet(DATA/"analytics.parquet",index=False)
        output="analytics.parquet"
    except Exception:
        with (DATA/"analytics.csv").open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0].keys()) if rows else ["event_id"])
            w.writeheader(); w.writerows(rows)
        output="analytics.csv"
    report={"processed":len(rows),"source":len(seen)+errors,"errors":errors,"output":output,"processed_at":datetime.now().isoformat()}
    (DATA/"etl_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return report

def get_analytics(period="30",subject=""):
    path=DATA/"events_raw.csv"
    if not path.exists(): generate_events(10000)
    cutoff=datetime.now()-timedelta(days=int(period) if period.isdigit() else 30)
    rows=[]
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                dt=datetime.fromisoformat(r["event_date"])
                if dt>=cutoff and (not subject or r["subject"]==subject): rows.append(r)
            except: pass
    statuses=Counter(r["status"] for r in rows)
    subjects=Counter(r["subject"] for r in rows)
    ratings=[int(r["rating"]) for r in rows if r["rating"]]
    days=Counter(datetime.fromisoformat(r["event_date"]).date().isoformat() for r in rows)
    return {"total":len(rows),"completed":statuses["Завершено"],"cancelled":statuses["Отменено"],
      "completion_rate":round(statuses["Завершено"]*100/max(1,len(rows)),1),
      "avg_rating":round(sum(ratings)/len(ratings),2) if ratings else 0,
      "subjects":subjects.most_common(8),"days":sorted(days.items()),"statuses":statuses,
      "has_raw":path.exists(),"etl_report":json.loads((DATA/"etl_report.json").read_text()) if (DATA/"etl_report.json").exists() else None}
