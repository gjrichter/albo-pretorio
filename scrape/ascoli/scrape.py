import re, json, sys, html, os, time, urllib.request, urllib.parse
UA={"User-Agent":"Mozilla/5.0"}
COMUNI={"Accumoli":"057001","Amatrice":"057002","Camerino":"043007","Castelsantangelo sul Nera":"043010",
        "Visso":"043057","Arquata del Tronto":"044006","Norcia":"054035"}
DELAY=float(os.environ.get("ALBO_DELAY","0"))      # seconds before every request of a worker; the workflow sets it (halleyweb.com resets
OUT=os.environ.get("ALBO_DATA","albo_2026.json")      # merged history (the workflow points it at ../../data/<project>.json)
WORKERS=int(os.environ.get("ALBO_WORKERS","4"))    # connections when it is hit too hard from the runner's IP). Local runs keep 0 / 4.
def get(url):
    if DELAY: time.sleep(DELAY)
    return urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=40).read().decode("latin1")
def clean(s): return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",s))).strip()
def parse(h,code):
    out=[]
    for tr in re.findall(r"<tr>(.*?)</tr>",h,re.S):
        m=re.search(r'mc_p_dettaglio\.php\?id_pubbl=(\d+)',tr)
        if not m: continue
        td=re.search(r'<td class="hidden-xs"[^>]*>(.*?)</td>',tr,re.S)
        def f(label):
            r=re.search(r"<strong>"+label+r"</strong>\s*(?:<br>)?\s*<div[^>]*>(.*?)</div>",tr,re.S)
            return clean(r.group(1)) if r else ""
        obj=re.search(r'class="albo-colore">(.*?)</div>',tr,re.S)
        out.append(dict(id=m.group(1),numero=f("Numero pubblicazione"),mittente=f("Mittente"),tipo=f("Tipo"),
            oggetto=clean(obj.group(1)) if obj else "",data_atto=f("Data atto"),inizio=f("Data inizio"),fine=f("Data fine"),
            url=f"https://www.halleyweb.com/c{code}/mc/mc_p_dettaglio.php?id_pubbl={m.group(1)}"))
    return out
def scrape(name,code,year,maxpages=40):
    seen={};pag=0
    while pag<maxpages:
        q=urllib.parse.urlencode({"anno-pubblicazione":year,"noHeaderFooter":1,"pag":pag})
        rows=parse(get(f"https://www.halleyweb.com/c{code}/mc/mc_p_ricerca.php?{q}"),code)
        new=[r for r in rows if r["id"] not in seen]
        if not new: break
        for r in new: seen[r["id"]]=r
        pag+=1
    return list(seen.values()),pag
import datetime
def scrape_tinn(ente, year=2026):
    """tinnvision cloud albo: only the XML export is machine-readable. Archive depth differs per comune
    (some go back to 2025 or earlier), so counts are not guaranteed to cover the whole year."""
    today=datetime.date.today().isoformat()
    xml=urllib.request.urlopen(urllib.request.Request(
        f"https://albo.tinnvision.cloud/export/xml?wich=all&da={year}-01-01&a={today}&ente={ente}",headers=UA),timeout=120).read()
    # the export is not well-formed XML (raw '&', control chars), so parse it with regexes instead of ElementTree
    txt=xml.decode("utf-8","replace"); out=[]
    for blk in re.findall(r"<pubblicazione>(.*?)</pubblicazione>",txt,re.S):
        def g(k):
            m=re.search(r"<"+k+r">(.*?)</"+k+">",blk,re.S)
            return html.unescape(m.group(1)).strip() if m else ""
        per=g("periodo-pubblicazione").split(" - ")
        if not per[0].strip().endswith("/"+str(year)): continue  # page is a 2026 view (Halley rows are filtered by year too)
        out.append(dict(id=ente+"/"+g("progressivo"),numero=g("progressivo"),mittente=g("provenienza"),tipo=g("tipologia"),
            oggetto=clean(g("oggetto")),data_atto=g("data-atto"),inizio=per[0].strip(),fine=(per[1].strip() if len(per)>1 else per[0].strip()),
            url=f"https://albo.tinnvision.cloud/?ente={ente}"))
    return out

import http.cookiejar
HS_PFX="ctl00$ctl00$area_main$ContentPlaceHolderContenuto$albo_pretorio_container$"
def scrape_hypersic(base, year=2026):
    """Maggioli/HyperSIC albo (ASP.NET WebForms). Replays the search-form postback with a date range.
    The postback target is the *id* form (underscores), not the name form (dollars) - the latter silently returns the default list.
    These albi only show currently-posted notices (a few weeks), so coverage is shallow."""
    cj=http.cookiejar.CookieJar(); op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    url=base+"/portale/albopretorio/albopretorioconsultazione.aspx"
    h=op.open(urllib.request.Request(url,headers=UA),timeout=60).read().decode("utf8","ignore")
    f={}
    for m in re.finditer(r"<input\b[^>]*>",h):
        tg=m.group(0); n=re.search(r'name="([^"]+)"',tg)
        if 'type="hidden"' in tg and n and "hidden_row_" not in n.group(1):
            v=re.search(r'value="([^"]*)"',tg); f[html.unescape(n.group(1))]=html.unescape(v.group(1)) if v else ""
    f[HS_PFX+"tab_ricerca$tab_ricerca_form_fs2_attioriginali$tab_ricerca_form_fs2_attioriginali_datada_hidden"]="01/01/%d"%year
    f[HS_PFX+"tab_ricerca$tab_ricerca_form_fs2_attioriginali$tab_ricerca_form_fs2_attioriginali_dataa_hidden"]=datetime.date.today().strftime("%d/%m/%Y")
    f["__EVENTTARGET"]=HS_PFX.replace("$","_")+"tab_ricerca_tab_ricerca_form"; f["__EVENTARGUMENT"]="submission"
    r=op.open(urllib.request.Request(url,data=urllib.parse.urlencode(f).encode(),headers=UA),timeout=90).read().decode("utf8","ignore")
    out=[]
    for tr in re.findall(r'<tr class="">(.*?)</tr>',r,re.S):
        td=[clean(x) for x in re.findall(r"<td class>(.*?)</td>",tr,re.S)]
        if len(td)<9 or not td[7].endswith("/"+str(year)): continue
        out.append(dict(id=base.rsplit("/",1)[-1]+"/"+td[0],numero=td[0],mittente=td[6],tipo=td[5],oggetto=td[4],
            data_atto=td[1],inizio=td[7],fine=td[8],url=base+"/portale/albopretorio/albopretorioconsultazione.aspx?P=400"))
    return out

def scrape_soluzionipa(base, year=2026, maxpages=200):
    """soluzionipa 'openweb' albo: server-rendered table, GET pagination; each page links to the next with a fresh CSRF token."""
    url=base+"/openweb/albo/albo_pretorio.php"; out=[]; seen=set()
    op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))  # the site redirects through a session cookie
    for _ in range(maxpages):
        h=op.open(urllib.request.Request(url,headers=UA),timeout=60).read().decode("utf8","replace")
        rows=re.findall(r'<tr class="paginated_element">(.*?)</tr>',h,re.S)
        new=0
        for tr in rows:
            td=re.findall(r"<td>(.*?)</td>",tr,re.S)
            m=re.search(r"href='([^']*albo_dettagli\.php\?id=(\d+))'",td[0]) if td else None
            if not m or m.group(2) in seen or len(td)<5: continue
            seen.add(m.group(2)); new+=1
            at=clean(td[2]); mm=re.search(r"del (\d\d/\d\d/\d{4})",at)
            tipo=re.sub(r"\s*nr\..*$","",at)
            out.append(dict(id=base.split("//")[1].split(".")[0]+"/"+m.group(2),numero=clean(td[0]),mittente="",tipo=tipo,oggetto=clean(td[1]),
                data_atto=mm.group(1) if mm else "",inizio=clean(td[3]),fine=clean(td[4]),url=base+m.group(1)))
        nxt=re.search(r"href='([^']*)'[^>]*>&gt;</a>",h)
        if not nxt or new==0: break
        url=base+html.unescape(nxt.group(1))
    return [r for r in out if r["inizio"].endswith("/"+str(year))]

def scrape_halley_grid(code, year=2026):
    """Halley 'mc_gridev_messi' albo (dhtmlx grid): the grid is fed by an XML endpoint that lists the currently posted publications."""
    xml=urllib.request.urlopen(urllib.request.Request(f"https://www.halleyweb.com/c{code}/mc/mc_gridev_messi_datigrid.php?x=",headers=UA),timeout=60).read().decode("latin1")
    out=[]
    for rid,row in re.findall(r"<row id='(\d+)'>(.*?)</row>",xml,re.S):
        cells=[clean(x) for x in re.findall(r"<cell><!\[CDATA\[(.*?)\]\]></cell>",row,re.S)]
        if len(cells)<7 or not cells[5].endswith("/"+str(year)): continue
        out.append(dict(id=f"c{code}/{rid}",numero=cells[1],mittente=cells[2],tipo=cells[4],oggetto=cells[3],data_atto="",inizio=cells[5],fine=cells[6],
            url=f"https://www.halleyweb.com/c{code}/mc/mc_gridev_messi.php?x="))
    return out

def scrape_wp_table(url, year=2026):
    """Albo table on the comune's own WordPress site (Bolognola): N.Registro | Tipologia | Titolo | Stato | Dal | Al."""
    h=urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=60).read().decode("utf8","replace")
    out=[]
    for tr in re.findall(r"<tr>(.*?)</tr>",h,re.S):
        td=re.findall(r"<td[^>]*>(.*?)</td>",tr,re.S)
        if len(td)<6 or not clean(td[4]).endswith("/"+str(year)): continue
        link=re.search(r'href="([^"]+)"',td[2])
        out.append(dict(id="wp/"+clean(td[0]),numero=clean(td[0]),mittente="",tipo=clean(td[1]),oggetto=clean(td[2]),data_atto="",
            inizio=clean(td[4]),fine=clean(td[5]),url=html.unescape(link.group(1)) if link else url))
    return out

if __name__=="__main__":
    import concurrent.futures as cf
    cs=json.load(open("comuni.json"))
    def run(c, attempts=4):
        for k in range(attempts):                      # transient errors (502, SSL timeouts) are common: retry before giving up
            r=run_once(c)
            if r[2] is None: return r
            time.sleep((15 if DELAY else 3)*(k+1))   # longer back-off when throttled: a reset usually means 'slow down'
        return r
    def run_once(c):
        try:
            if c.get("halley_grid_code"): rows=scrape_halley_grid(c["halley_grid_code"])
            elif c.get("wp_table_url"): rows=scrape_wp_table(c["wp_table_url"])
            elif c.get("soluzionipa_base"): rows=scrape_soluzionipa(c["soluzionipa_base"])
            elif c.get("hypersic_base"): rows=scrape_hypersic(c["hypersic_base"])
            elif c.get("tinnvision_ente"): rows=scrape_tinn(c["tinnvision_ente"])
            else: rows,pages=scrape(c["nome"],c.get("halley_code") or c["procom"],2026)  # halley_code: Fermo comuni still use the old AP province prefix 044
            for r in rows: r.update(comune=c["nome"],prov=c["prov"],cratere=c["cratere"],procom=c["procom"])
            return c,rows,None
        except Exception as e:
            return c,[],str(e)[:60]
    allrows=[];report=[]
    # only comuni whose albo is on Halley (platform found by the probe); others need other parsers
    todo=[c for c in cs if c.get("halley") or c.get("tinnvision_ente") or c.get("hypersic_base") or c.get("soluzionipa_base") or c.get("halley_grid_code") or c.get("wp_table_url") or "halley" not in c]  # urbi/egov comuni come from the headless scripts]
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        for c,rows,err in ex.map(run,todo):
            allrows+=rows; report.append((c["nome"],len(rows),err or ""))
    import os  # rows from Halley-cloud comuni are scraped by scrape_egov.js (headless browser); merge them in if present
    if os.path.exists("albo_egov.json"): allrows+=json.load(open("albo_egov.json"))
    if os.path.exists("albo_urbi.json"):
        # Urbi prefixes the subject with its category tree ("Atti in pubblicazione/DETERMINAZIONI/..." or "CATALOGO DOCUMENTI/DETERMINAZIONI ..."): drop it
        CAT=re.compile(r"^(?:[^/]{1,40}/){1,2}")
        TYPES=("DELIBERE DI CONSIGLIO","DELIBERE DI GIUNTA","DETERMINAZIONI","PUBBLICAZIONI DI MATRIMONIO","ORDINANZA INGIUNZIONE","ORDINANZA DIRIGENZIALE","ORDINANZA","DECRETI","AVVISO DI SELEZIONE","AVVISO","BANDO DI CONCORSO","BANDO DI GARA")
        for r in json.load(open("albo_urbi.json")):
            o=CAT.sub("",r["oggetto"]).strip()
            for ty in sorted(TYPES,key=len,reverse=True):
                if o.upper().startswith(ty+" ") and len(o)>len(ty)+1: o=o[len(ty)+1:].strip(); break
            r["oggetto"]=o; allrows.append(r)
    # merge by (procom, id) into the rows already in albo_2026.json: a notice stays once seen (many albi only expose
    # recent notices, so the stored history grows run by run) and a comune that failed today keeps its old rows.
    # `--fresh` skips the merge and rebuilds the file from this run alone.
    import sys
    key=lambda r:(r["procom"],r["id"])
    prev=json.load(open(OUT,encoding="utf-8")) if "--fresh" not in sys.argv and os.path.exists(OUT) else []
    merged={key(r):r for r in prev}
    added=updated=0
    for r in allrows:
        k=key(r)
        if k not in merged: added+=1
        elif merged[k]!=r: updated+=1
        merged[k]=r                                    # the fresh copy wins; dict keeps the old position
    out=list(merged.values())
    tmp=OUT+".tmp"                           # write-then-rename: an interrupted run can't leave a half file
    json.dump(out,open(tmp,"w",encoding="utf-8"),ensure_ascii=False,indent=1)
    os.replace(tmp,OUT)
    import datetime        # small meta file next to the data: the page shows "updated on …" from it
    meta={"generated":datetime.date.today().strftime("%d/%m/%Y"),"rows":len(out),"comuni":len({r["comune"] for r in out}),
          "failed":[n for n,k,e in report if e or k==0]}
    json.dump(meta,open(OUT[:-5]+".meta.json","w",encoding="utf-8"),ensure_ascii=False)
    print(len(out),"rows total:",added,"new,",updated,"updated,",len(out)-len({key(r) for r in allrows}),"kept from earlier runs;",
          len({r["comune"] for r in out}),"comuni")
    oldn={}
    for r in prev: oldn[r["comune"]]=oldn.get(r["comune"],0)+1
    for name,n,err in report:
        if err: print("FAILED today:",name,err,"- kept",oldn.get(name,0),"earlier rows")
        elif n==0: print("0 rows today:",name,"- kept",oldn.get(name,0),"earlier rows")
