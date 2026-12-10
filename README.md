# albo-pretorio

Daily scrape of the albo pretorio of the sisma-2016 cratere and of the province of Ascoli Piceno, and a page to browse it.
Live: https://gjrichter.github.io/albo-pretorio/

Data and page are separate, so each can change without the other:

| Folder | What | Changed by |
|---|---|---|
| `scrape/<project>/` | scrapers (`scrape.py`, headless `scrape_egov.js` / `scrape_urbi.js`) and the comuni list | you, when a platform changes |
| `data/` | `<project>.json` (merged history, by `(procom, id)`) and `<project>.meta.json` | only the `scrape-albo` workflow |
| `web/` | the page: `index.html`, `app.js`, `style.css`, `sets.json` (titles/footers per project) | you |

- `scrape-albo` (daily, or manual): scrape, merge into `data/`, commit. It does not touch the page.
- `deploy-pages`: assembles `web/` + `data/` into the site and publishes it. Runs after every scrape and whenever `web/` changes.
- The page reads `data/<set>.json` and `data/<set>.meta.json`; the dataset is chosen with `?set=cratere` or `?set=ascoli`
  (`/cratere/` and `/ascoli/` redirect there).
- Local view: `tools/serve.sh` (the page needs http, not `file://`). Local scrape: run `python3 scrape.py` inside
  `scrape/<project>/` with `ALBO_DATA=../../data/<project>.json`.
