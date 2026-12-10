// Albo pretorio page. Data lives apart from the page: data/<set>.json (written by the scrape workflow) and
// data/<set>.meta.json; the page only reads them, so it can change without a scrape and vice versa.
(async()=>{
  let SETS;
  try{SETS=await fetch("sets.json").then(r=>r.json())}
  catch(e){document.getElementById("sub").textContent="Pagina non caricata ("+e.message+"). Aprendo il file in locale serve un server web, ad es. tools/serve.sh.";return}
  const set=SETS[new URLSearchParams(location.search).get("set")]?new URLSearchParams(location.search).get("set"):Object.keys(SETS)[0];
  const cfg=SETS[set];
  document.title=cfg.title;
  document.getElementById("title").textContent=cfg.title;
  document.getElementById("foot").innerHTML=cfg.footer;
  document.getElementById("sets").innerHTML=Object.keys(SETS).map(k=>`<a href="?set=${k}" class="${k===set?'on':''}">${SETS[k].short}</a>`).join("");
  let DATA,META={};
  try{
    const [r,m]=await Promise.all([fetch(`data/${set}.json`),fetch(`data/${set}.meta.json`).catch(()=>null)]);
    if(!r.ok)throw new Error("HTTP "+r.status);
    DATA=await r.json();
    if(m&&m.ok)META=await m.json();
  }catch(e){
    document.getElementById("sub").textContent="Dati non caricati ("+e.message+"). Aprendo il file in locale serve un server web, ad es. tools/serve.sh.";
    return;
  }
  const d=s=>{const[a,b,c]=s.split("/");return new Date(+c,+b-1,+a)};
  const today=new Date();today.setHours(0,0,0,0);
  DATA.forEach(r=>{r._i=d(r.inizio);r._f=d(r.fine);r.open=r._f>=today});
  let sel=new Set();
  const $=id=>document.getElementById(id);
  document.getElementById("sub").textContent=`${DATA.length} pubblicazioni del 2026 · ${new Set(DATA.map(r=>r.comune)).size} comuni`+(META.generated?` · dati aggiornati al ${META.generated}`:"");
  const comuni=[...new Set(DATA.map(r=>r.comune))].sort();
  const esc=s=>s.replace(/[&<>"]/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[m]));
  function base(){const q=$("q").value.toLowerCase(),st=$("stato").value;
    return DATA.filter(r=>(!st||(st==="open")===r.open)&&(!q||r.oggetto.toLowerCase().includes(q)))}
  function render(){
    chips();hist();
    let rows=base().filter(r=>!sel.size||sel.has(r.comune));
    rows.sort($("sort").value==="end"?(a,b)=>(b.open-a.open)||a._f-b._f:(a,b)=>b._i-a._i||b.numero-a.numero);
    $("count").textContent=rows.length+" risultati";
    $("grid").innerHTML=rows.slice(0,300).map(r=>`<article class="card">
     <div class="top"><span class="comune">${esc(r.comune)}</span><span class="badge ${r.open?'open':'closed'}">${r.open?'in corso':'scaduta'}</span></div>
     <div class="tipo">${esc(r.tipo||'')}</div>
     <p class="ogg">${esc(r.oggetto)}</p><button class="more">leggi tutto</button>
     <div class="meta"><span>n. ${esc(r.numero)} · ${esc(r.inizio)} → ${esc(r.fine)}</span><a href="${r.url}" target="_blank" rel="noopener">dettaglio ↗</a></div></article>`).join("")||"<p>Nessun risultato.</p>";
    document.querySelectorAll(".card").forEach(c=>{const p=c.querySelector(".ogg"),b=c.querySelector(".more");
      if(p.scrollHeight<=p.clientHeight+1)b.remove();else b.onclick=()=>{p.classList.toggle("full");b.textContent=p.classList.contains("full")?"meno":"leggi tutto"}});
  }
  ["q","stato","sort"].forEach(i=>$(i).addEventListener("input",()=>{render()}));

  // weekly histogram per comune (Monday-based week index of start date), shared y-scale
  const wk=dt=>{const y0=new Date(2026,0,1);return Math.floor((dt-y0)/604800000)};
  const NW=Math.max(...DATA.map(r=>wk(r._i)))+1;
  function hist(){
    const rows=base(),bins={},tots={};comuni.forEach(c=>{bins[c]=Array(NW).fill(0);tots[c]=0});
    rows.forEach(r=>{const w=wk(r._i);if(w>=0&&w<NW){bins[r.comune][w]++;tots[r.comune]++}});
    const YMAX=Math.max(1,...comuni.flatMap(c=>bins[c]));
    $("hist").innerHTML=comuni.filter(c=>sel.size?sel.has(c):tots[c]>0).map(c=>{   // a selected comune shows only its own tile
      const b=bins[c],tot=tots[c],w=100/NW;
      const bars=b.map((v,i)=>{const h=v?Math.max(1.5,v/YMAX*50):1;return `<rect class="${v?'':'z'}" x="${(i*w).toFixed(2)}" y="${(52-h).toFixed(2)}" width="${(w*0.82).toFixed(2)}" height="${h.toFixed(2)}"><title>${c} · settimana dal ${new Date(2026,0,1+i*7).toLocaleDateString('it-IT')}: ${v}</title></rect>`}).join("");
      return `<button class="tile ${sel.has(c)?'on':''}" data-c="${c}"><div class="h"><span class="n">${c}</span><span class="t">${tot} pubbl.</span></div>
        <svg viewBox="0 0 100 54" preserveAspectRatio="none">${bars}</svg>
        <div class="ax"><span>gen</span><span>picco ${Math.max(...b)}/sett.</span><span>dic</span></div></button>`}).join("");
  }
  // comune pills inside a collapsible <details>: they list the comuni that still match the search / status filter with
  // their counts; the summary keeps the selection visible while collapsed
  function chips(){const B=base();
    $("chips").innerHTML=comuni.filter(c=>sel.has(c)||B.some(r=>r.comune===c)).map(c=>`<button class="chip ${sel.has(c)?'on':''}" data-c="${esc(c)}">${esc(c)}<small>${B.filter(r=>r.comune===c).length}</small></button>`).join("");
    $("pillsum").textContent=sel.size?`${sel.size} ${sel.size===1?"selezionato":"selezionati"}`:"nessuno selezionato = tutti"}
  $("chips").onclick=e=>{const b=e.target.closest(".chip");if(b)toggle(b.dataset.c)};
  // click adds a comune to the selection, click on a selected one removes it; empty selection = show all
  function toggle(c){sel.has(c)?sel.delete(c):sel.add(c);render()}
  $("hist").onclick=e=>{const b=e.target.closest(".tile");if(b)toggle(b.dataset.c)};
  render();
})();
