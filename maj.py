"""Note un matin du défi 6h00 et met la page publique à jour.

Le serveur fait foi : le script lit le data.json du serveur (par SSH), le modifie, garde une copie
de l'ancien dans historique/, écrit le miroir local site/data.json, puis le renvoie et vérifie
la version en ligne.

Configuration (variables d'environnement, ou fichier .env à côté du script) :
  DEFI_SSH_HOST     hôte SSH (alias de ~/.ssh/config ou user@hote)
  DEFI_REMOTE_PATH  chemin du data.json sur le serveur
  DEFI_PUBLIC_URL   URL publique du data.json, pour la vérification (facultatif)
  DEFI_TZ           fuseau des dates (défaut Europe/Brussels)
Sans DEFI_SSH_HOST ni DEFI_REMOTE_PATH, le script travaille en local seulement (site/data.json).

Exemples :
  python maj.py auj succes --heure 05:56
  python maj.py hier echec --note "Alarme coupée."
  python maj.py auj sport                  (6h00 raté, séance faite plus tard : compte pour la série sport)
  python maj.py 2026-12-06 repos
  python maj.py 2026-12-06 effacer
  python maj.py voir                       (affiche l'état sans rien changer)
Options : --heure HH:MM (arrivée), --note "texte", --note-en "English text", --sans-envoi (local seulement).
"""
import argparse, json, os, re, subprocess, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ICI = Path(__file__).resolve().parent


def charger_env(fichier):
    """Lit un fichier .env simple (CLE=valeur, # commentaires) sans écraser l'environnement existant."""
    if not fichier.is_file():
        return
    for ligne in fichier.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = ligne.split("=", 1)
        cle, valeur = cle.strip(), valeur.strip()
        if len(valeur) >= 2 and valeur[0] == valeur[-1] and valeur[0] in "'\"":
            valeur = valeur[1:-1]
        os.environ.setdefault(cle, valeur)


charger_env(ICI / ".env")

try:
    from zoneinfo import ZoneInfo
    BXL = ZoneInfo(os.environ.get("DEFI_TZ") or "Europe/Brussels")
except Exception:  # pas de base de fuseaux : UTC+1 par défaut
    BXL = timezone(timedelta(hours=1))

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

LOCAL = ICI / "site" / "data.json"
HISTO = ICI / "historique"
HOTE = os.environ.get("DEFI_SSH_HOST", "").strip()
DISTANT = os.environ.get("DEFI_REMOTE_PATH", "").strip()
URL = os.environ.get("DEFI_PUBLIC_URL", "").strip()
DISTANT_CONFIGURE = bool(HOTE and DISTANT)

SYNONYMES = {
    "succes": "succes", "succès": "succes", "reussi": "succes", "réussi": "succes", "ok": "succes", "fait": "succes",
    "echec": "echec", "échec": "echec", "rate": "echec", "raté": "echec", "loupe": "echec", "loupé": "echec",
    "repos": "repos", "off": "repos",
    "sport": "sport", "tard": "sport", "plus-tard": "sport",
    "effacer": "effacer", "annuler": "effacer",
}


def ssh(*args, entree=None):
    r = subprocess.run(["ssh", "-o", "ConnectTimeout=15", HOTE, *args], input=entree,
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        sys.exit(f"ssh a échoué : {r.stderr.strip()}")
    return r.stdout


def lire(sans_envoi):
    if sans_envoi:
        return json.loads(LOCAL.read_text(encoding="utf-8"))
    return json.loads(ssh("cat", DISTANT))


def resoudre_date(texte, maintenant, debut):
    if texte in ("auj", "aujourdhui", "aujourd'hui"):
        return maintenant.date().isoformat()
    if texte == "hier":
        return (maintenant.date() - timedelta(days=1)).isoformat()
    if texte == "demain":
        return (maintenant.date() + timedelta(days=1)).isoformat()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", texte):
        return texte
    if re.fullmatch(r"\d{1,2}", texte):  # « 3 » = le 3 du mois où commence le défi
        return f"{debut[:7]}-{int(texte):02d}"
    sys.exit(f"Date incomprise : {texte}")


def a_du_sport(j):
    return bool(j) and (j.get("statut") == "succes" or j.get("sport") is True)


def serie_sport(d, auj):
    """Série sport en cours, même règle que la page : un repos dans le quota ne casse rien,
    un jour passé sans sport (raté ou non noté) remet à zéro, aujourd'hui non noté arrête le compte."""
    jours, cour, repos_pris = d.get("jours", {}), 0, {}
    jour = datetime.fromisoformat(d["debut"]).date()
    fin = datetime.fromisoformat(d["fin"]).date()
    while jour <= fin:
        iso = jour.isoformat()
        j = jours.get(iso)
        if iso > auj or (iso == auj and not j):
            break
        sem = next((i for i, s in enumerate(d["semaines"]) if s["du"] <= iso <= s["au"]), -1)
        if j and j.get("statut") == "repos":
            repos_pris[sem] = repos_pris.get(sem, 0) + 1
        if a_du_sport(j):
            cour += 1
        elif j and j.get("statut") == "repos":
            if sem >= 0 and repos_pris[sem] > d["semaines"][sem]["repos"]:
                cour = 0
        else:
            cour = 0
        jour += timedelta(days=1)
    return cour


def resume(d):
    jours = d.get("jours", {})
    nb = {s: sum(1 for j in jours.values() if j.get("statut") == s) for s in ("succes", "echec", "repos")}
    total = sum(s["seances"] for s in d["semaines"])
    sport = sum(1 for j in jours.values() if a_du_sport(j))
    lignes = [f"Séances {nb['succes']}/{total} · ratés {nb['echec']} · repos {nb['repos']}",
              f"Sport à toute heure : {sport} séance(s) · série sport en cours {serie_sport(d, datetime.now(BXL).date().isoformat())}"]
    for s in d["semaines"]:
        dans = [j for iso, j in jours.items() if s["du"] <= iso <= s["au"]]
        ok = sum(1 for j in dans if j.get("statut") == "succes")
        rp = sum(1 for j in dans if j.get("statut") == "repos")
        lignes.append(f"  {s['du']} au {s['au']} : {ok}/{s['seances']} séances, repos {rp}/{s['repos']}")
    return "\n".join(lignes)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("date")
    p.add_argument("statut", nargs="?")
    p.add_argument("--heure")
    p.add_argument("--note")
    p.add_argument("--note-en", help="traduction anglaise de la note, affichée sur la page en anglais")
    p.add_argument("--sport", action="store_true", help="séance faite à une autre heure (avec echec ou repos)")
    p.add_argument("--sans-envoi", action="store_true")
    a = p.parse_args()

    if not a.sans_envoi and not DISTANT_CONFIGURE:
        print("DEFI_SSH_HOST / DEFI_REMOTE_PATH non configurés : mode local seulement (site/data.json).", file=sys.stderr)
        a.sans_envoi = True

    maintenant = datetime.now(BXL)
    d = lire(a.sans_envoi)

    if a.date == "voir":
        print(json.dumps(d.get("jours", {}), ensure_ascii=False, indent=2))
        print(resume(d))
        return

    if not a.statut:
        sys.exit("Statut manquant : succes, echec, sport, repos ou effacer.")
    statut = SYNONYMES.get(a.statut.lower())
    if not statut:
        sys.exit(f"Statut inconnu : {a.statut}")
    # « sport » = 6h00 raté mais séance faite plus tard dans la journée.
    sport = a.sport or statut == "sport"
    if statut == "sport":
        statut = "echec"
    if sport and statut not in ("echec", "repos"):
        sys.exit("--sport ne va qu'avec echec ou repos (un succès compte déjà comme séance).")
    iso = resoudre_date(a.date, maintenant, d["debut"])
    if not (d["debut"] <= iso <= d["fin"]):
        sys.exit(f"{iso} est hors du défi ({d['debut']} au {d['fin']}).")
    if iso > maintenant.date().isoformat() and (statut not in ("repos", "effacer") or sport):
        sys.exit(f"{iso} est dans le futur : seul un repos peut se poser à l'avance.")
    if a.heure and not (re.fullmatch(r"\d{2}:\d{2}", a.heure) and int(a.heure[:2]) < 24 and int(a.heure[3:]) < 60):
        sys.exit("--heure attend HH:MM, par exemple 05:56 ou 18:30.")

    HISTO.mkdir(exist_ok=True)
    (HISTO / f"data-{maintenant:%Y%m%d-%H%M%S}.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")

    jours = d.setdefault("jours", {})
    if statut == "effacer":
        jours.pop(iso, None)
    else:
        entree = {"statut": statut}
        if sport:
            entree["sport"] = True
        if a.heure:
            entree["heure"] = a.heure
        if a.note:
            entree["note"] = a.note.strip()
        if a.note_en:
            entree["note_en"] = a.note_en.strip()
        jours[iso] = entree
    d["jours"] = dict(sorted(jours.items()))
    d["maj"] = maintenant.replace(microsecond=0).isoformat()

    texte = json.dumps(d, ensure_ascii=False, indent=2) + "\n"
    LOCAL.write_text(texte, encoding="utf-8")

    if not a.sans_envoi:
        # Écriture atomique : fichier temporaire puis renommage.
        ssh(f"cat > {DISTANT}.tmp && chmod 644 {DISTANT}.tmp && mv {DISTANT}.tmp {DISTANT}", entree=texte)
        if not URL:
            print(f"Envoyé : {iso} = {statut}{' + sport' if sport else ''} (DEFI_PUBLIC_URL absent : pas de vérification en ligne)")
            print(resume(d))
            return
        r = subprocess.run(["curl", "-s", "-m", "20", f"{URL}?t={int(maintenant.timestamp())}"], capture_output=True, text=True, encoding="utf-8")
        try:
            en_ligne = json.loads(r.stdout)
        except ValueError:
            sys.exit(f"Envoyé, mais la vérification en ligne a échoué : {r.stdout[:200]}")
        if en_ligne.get("jours", {}).get(iso) != d["jours"].get(iso):
            sys.exit("Envoyé, mais la page en ligne ne montre pas la modification.")
        print(f"En ligne : {iso} = {statut}{' + sport' if sport else ''}")
    else:
        print(f"Local seulement : {iso} = {statut}{' + sport' if sport else ''}")
    print(resume(d))


if __name__ == "__main__":
    main()
