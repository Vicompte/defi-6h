# 6am Challenge (Défi 6h00)

A small public page that tracks a personal challenge: **be training at 6:00 am, five mornings a week, for a whole month**. Every morning is logged, made or missed, and the page shows the score, the streaks, a calendar and a log. Updating it is one command.

![The page in French, with sample data](docs/screenshot-fr.png)

## Features

- **Bilingual FR/EN**: `?lang=fr|en`, otherwise the choice saved in `localStorage`, otherwise the browser languages, otherwise English. A note is shown in English when `note_en` exists.
- **Two counters**: the 6am challenge (sessions made, current and best streak, mornings missed, a progress ring and gauge) and a **training streak** that counts sessions at any time of day.
- **Calendar and log**: one row per week with its own goal and rest allowance, one line per logged day, newest first.
- **Native effects**, written in plain JS/CSS: counting numbers, progress ring, fade-in, highlighter, glow on today, a beam around the dark panel, and confetti (canvas-confetti 1.9.3, self-hosted) once per day and per browser when the morning is made. Everything is turned off under `prefers-reduced-motion`.
- **`noindex`** everywhere: meta tag, `robots.txt` and an `X-Robots-Tag` header.

## Stack

- `site/`: one static `index.html` (HTML, CSS and JS, no build step, no framework), a self-hosted font (Archivo) and `data.json`, which the page fetches on load.
- `maj.py`: a command-line tool in standard-library Python (3.9+) that edits `data.json` and pushes it to the server over SSH.
- `nginx.conf`, `run.sh`, `docker-compose.yml`: an optional hardened `nginx:alpine` container.

## Run it locally

```sh
cd site
python -m http.server 8080
# open http://localhost:8080/  (or http://localhost:8080/?lang=en)
```

Or with Docker (published on `127.0.0.1:8080`, change `PORT` if needed):

```sh
docker compose up -d      # or: sh run.sh
```

The `site/data.json` shipped here is **sample data** (a few made-up days in December 2026). Replace it with your own challenge: dates, rendezvous time, and one entry per week with its number of sessions (`seances`) and allowed rest days (`repos`).

## Log a morning

```sh
python maj.py auj succes --heure 05:56
python maj.py hier echec --note "Alarme coupée." --note-en "Alarm switched off."
python maj.py auj sport            # missed 6am but trained later: status "echec" + "sport": true
python maj.py 9 repos --sport      # trained on a rest day
python maj.py 6 repos              # 6 = the 6th of the challenge's first month
python maj.py 6 effacer            # remove a day
python maj.py voir                 # show the state without changing anything
```

Statuses: `succes`, `echec`, `sport`, `repos`, `effacer` (French synonyms such as `réussi`, `raté`, `off` are accepted). Dates: `auj` (today), `hier` (yesterday), `demain`, `YYYY-MM-DD`, or a day number.

The server is the source of truth: the script reads the live `data.json` over SSH, keeps a copy of the previous version in `historique/` (git-ignored), rewrites the local mirror `site/data.json`, sends the new file (atomic write) and, if `DEFI_PUBLIC_URL` is set, checks that the public page serves the change. Add `--sans-envoi` to work on the local file only.

## Configuration

Copy `.env.example` to `.env` (never committed) or set the variables in your shell:

| Variable | Purpose |
| --- | --- |
| `DEFI_SSH_HOST` | SSH host serving the page (an alias from `~/.ssh/config` or `user@host`) |
| `DEFI_REMOTE_PATH` | Path of `data.json` on that host |
| `DEFI_PUBLIC_URL` | Public URL of `data.json`, used to verify an update (optional) |
| `DEFI_TZ` | Time zone for `auj` / `hier` (default `Europe/Brussels`) |
| `PORT` | Port published by `run.sh` / `docker-compose.yml` (default `8080`) |

Without `DEFI_SSH_HOST` and `DEFI_REMOTE_PATH`, `maj.py` runs in local-only mode.

## Streak rules

A day can carry `"sport": true`: the morning still counts as missed for the 6am challenge (it resets the 6am streak), but the session counts for the **training streak**, which follows sessions at any time. A rest day within the week's allowance breaks neither streak; a past day without training resets the training streak; today, if not logged yet, simply stops the count. The same rule is implemented in `site/index.html` and in `maj.py` (`serie_sport`): keep them in sync.

## Where it lives

Anywhere that serves static files. Two simple setups:

- **A server with Docker**: copy the repository, run `sh run.sh` (or `docker compose up -d`) and put a reverse proxy with HTTPS in front (Caddy, Traefik, nginx…). The container is read-only, drops all capabilities except the few nginx needs, and `nginx.conf` sets the security headers (CSP, `nosniff`, `X-Frame-Options`, referrer policy, `X-Robots-Tag`) and the cache rules (`index.html` and `data.json` always revalidated).
- **Any static host**: upload `site/`. Updates to `data.json` then go through whatever the host offers; `maj.py` expects SSH.

To redeploy the page itself, copy `site/index.html`, `site/robots.txt`, `site/js/` and `site/fonts/` to the server. **Never overwrite the server's `data.json` with an old local copy**: go through `maj.py`.

Another site can also read `data.json` at build time to show the challenge's counter.

## License

MIT, see [LICENSE](LICENSE). canvas-confetti is ISC (Kiril Vatev); Archivo is under the SIL Open Font License.

---

## En français

Une page publique qui suit un défi personnel : **être au sport à 6h00, cinq matins par semaine, pendant un mois**. Chaque matin est noté, réussi ou raté ; la page montre le score, les séries (à 6h00 et « sport à toute heure »), un calendrier et un carnet, en français et en anglais.

- **Lancer** : `cd site && python -m http.server 8080`, ou `docker compose up -d`.
- **Noter un matin** : `python maj.py auj succes --heure 05:56`, `python maj.py hier echec --note "…"`, `python maj.py voir`.
- **Configurer** : copier `.env.example` en `.env` (hôte SSH, chemin du `data.json` sur le serveur, URL publique de vérification, fuseau). Sans hôte configuré, le script travaille en local.
- **Données** : le `site/data.json` fourni est un exemple fictif ; remplace-le par ton propre défi.
- **Déployer** : n'importe quel serveur avec Docker (derrière un reverse proxy HTTPS) ou un hébergeur statique. Ne jamais écraser le `data.json` du serveur avec une vieille copie locale : passer par `maj.py`.
