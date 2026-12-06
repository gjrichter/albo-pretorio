# Rebuild index.html from albo_2026.json (run scrape.py first to refresh the data)
import json, datetime
data = json.load(open("albo_2026.json"))
meta = {"generated": datetime.date.today().strftime("%d/%m/%Y")}
t = open("template.html").read()
t = t.replace("/*DATA*/[]/*END*/", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
t = t.replace("/*META*/{}/*END*/", json.dumps(meta))
open("index.html", "w").write(t)
print("index.html:", len(data), "entries")
