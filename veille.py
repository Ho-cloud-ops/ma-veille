#!/usr/bin/env python3
"""Ma Veille : récupère des flux RSS gratuits et génère une page index.html.

Usage :  python veille.py
Résultat : index.html (à ouvrir dans le navigateur ou à publier sur GitHub Pages)
"""
import html
import re
import sys
from datetime import datetime, timedelta, timezone
from time import mktime

import feedparser

# ---------------------------------------------------------------------------
# 1. TES SOURCES : ajoute, enlève ou change les liens comme tu veux.
#    Format :  "Catégorie": [("Nom de la source", "lien du flux RSS"), ...]
#    Si un lien ne marche plus, le script l'ignore et continue.
# ---------------------------------------------------------------------------
FEEDS = {
    "Tech & IA": [
        ("Hacker News", "https://hnrss.org/frontpage"),
        ("OpenAI", "https://openai.com/news/rss.xml"),
        ("Google DeepMind", "https://deepmind.google/blog/rss.xml"),
        ("Wired IA", "https://www.wired.com/feed/tag/ai/latest/rss"),
        ("TechCrunch", "https://techcrunch.com/feed/"),
        ("Numerama", "https://www.numerama.com/feed/"),
        ("Korben", "https://korben.info/feed"),
    ],
    "Business & Idées": [
        ("Product Hunt", "https://www.producthunt.com/feed"),
        ("Show HN (projets)", "https://hnrss.org/show"),
        ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ],
    "Afrique & Togo": [
        ("TechCabal", "https://techcabal.com/feed"),
        ("Togo First", "https://www.togofirst.com/en/rss-en"),
        ("iciLome", "https://icilome.com/feed"),
        ("Jeune Afrique", "https://www.jeuneafrique.com/feed/"),
        ("RFI Afrique", "https://www.rfi.fr/fr/afrique/rss"),
    ],
    "Monde": [
        ("France 24", "https://www.france24.com/fr/rss"),
        ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("Le Monde", "https://www.lemonde.fr/rss/une.xml"),
    ],
    "Santé": [
        ("OMS (WHO)", "https://www.who.int/rss-feeds/news-english.xml"),
        ("BBC Health", "https://feeds.bbci.co.uk/news/health/rss.xml"),
    ],
    "Science": [
        ("ScienceDaily", "https://www.sciencedaily.com/rss/all.xml"),
        ("Futura Sciences", "https://www.futura-sciences.com/rss/actualites.xml"),
    ],
    "Livres": [
        ("The Guardian Books", "https://www.theguardian.com/books/rss"),
        ("Literary Hub", "https://lithub.com/feed/"),
    ],
    "Productivité": [
        ("Farnam Street", "https://fs.blog/feed/"),
        ("Lifehacker", "https://lifehacker.com/feed/rss"),
        ("Ness Labs", "https://nesslabs.com/feed"),
        ("Cal Newport", "https://calnewport.com/feed/"),
    ],
}

ARTICLES_PAR_SOURCE = 8   # combien d'articles garder par source
MAX_JOURS = 30            # ignorer les articles plus vieux que 30 jours
LONGUEUR_RESUME = 200     # taille max du petit résumé (en caractères)
NB_A_LA_UNE = 3           # nombre d'articles dans "À la une"


def nettoyer(texte: str) -> str:
    """Enlève les balises HTML et raccourcit le texte."""
    texte = re.sub(r"<[^>]+>", " ", texte or "")
    texte = html.unescape(re.sub(r"\s+", " ", texte)).strip()
    if len(texte) > LONGUEUR_RESUME:
        texte = texte[:LONGUEUR_RESUME].rsplit(" ", 1)[0] + "…"
    return texte


def date_article(entree):
    """Renvoie la date de l'article (ou None si le flux n'en donne pas)."""
    for cle in ("published_parsed", "updated_parsed"):
        t = entree.get(cle)
        if t:
            return datetime.fromtimestamp(mktime(t), tz=timezone.utc)
    return None


def lire_flux():
    """Lit tous les flux. Renvoie {catégorie: [articles triés du plus récent au plus ancien]}."""
    resultat = {}
    for categorie, sources in FEEDS.items():
        articles = []
        for nom, url in sources:
            try:
                flux = feedparser.parse(url)
                if not flux.entries:
                    print(f"  (vide ou inaccessible) {nom}", file=sys.stderr)
                    continue
                for e in flux.entries[:ARTICLES_PAR_SOURCE]:
                    articles.append({
                        "titre": nettoyer(e.get("title", "Sans titre")),
                        "lien": e.get("link", "#"),
                        "source": nom,
                        "categorie": categorie,
                        "date": date_article(e),
                        "resume": nettoyer(e.get("summary", "")),
                    })
                print(f"  OK  {nom}: {min(len(flux.entries), ARTICLES_PAR_SOURCE)} articles")
            except Exception as err:  # une source en panne ne doit pas tout casser
                print(f"  ERREUR {nom}: {err}", file=sys.stderr)
        vieux = datetime(1970, 1, 1, tzinfo=timezone.utc)
        limite = datetime.now(timezone.utc) - timedelta(days=MAX_JOURS)
        articles = [a for a in articles if a["date"] is None or a["date"] >= limite]
        articles.sort(key=lambda a: a["date"] or vieux, reverse=True)
        resultat[categorie] = articles
    return resultat


# ---------------------------------------------------------------------------
# 2. L'APPARENCE : le style est dans CSS, le comportement dans JS.
# ---------------------------------------------------------------------------
CSS = """
:root {
  --bg:#fafaf8; --fg:#0f2a1c; --doux:#5b7566; --vert:#0b6b3a; --vert-clair:#e3f7e9;
  --carte:#ffffff; --bord:#e6ebe6; --ombre:0 1px 2px rgba(15,42,28,.04), 0 8px 24px rgba(15,42,28,.05);
  --serif:"Iowan Old Style","Palatino Linotype",Georgia,"Times New Roman",serif;
  --sans:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg:#0b1410; --fg:#e8f1ea; --doux:#97ad9f; --vert:#5fd38d; --vert-clair:#10281b;
    --carte:#111d17; --bord:#1e2f25; --ombre:0 1px 2px rgba(0,0,0,.3), 0 8px 24px rgba(0,0,0,.25);
  }
}
* { box-sizing:border-box; }
html { scroll-behavior:smooth; }
body {
  margin:0; font-family:var(--sans); color:var(--fg); background:var(--bg);
  background-image:radial-gradient(900px 500px at 100% -10%, var(--vert-clair), transparent 70%);
  background-repeat:no-repeat; line-height:1.5;
}
a { color:inherit; }
.conteneur { max-width:1120px; margin:auto; padding:0 24px; }

/* Barre du haut */
.nav { display:flex; align-items:center; justify-content:space-between; padding:22px 0; }
.logo { font-family:var(--serif); font-weight:700; font-size:1.25rem; display:flex; align-items:center; gap:10px; text-decoration:none; }
.logo::before { content:""; width:14px; height:14px; border-radius:50%; background:var(--vert); }
.nav-liens { display:flex; gap:26px; font-size:.9rem; }
.nav-liens a { text-decoration:none; color:var(--doux); }
.nav-liens a:hover { color:var(--vert); }
.bouton { border:1px solid var(--vert); color:var(--vert); border-radius:999px; padding:8px 20px;
          font-size:.9rem; text-decoration:none; background:transparent; }
.bouton:hover { background:var(--vert); color:var(--bg); }
@media (max-width:720px) { .nav-liens { display:none; } }

/* Grand titre */
.hero { padding:56px 0 28px; }
.hero h1 { font-family:var(--serif); font-weight:400; font-size:clamp(2.6rem, 7vw, 5rem);
           line-height:1.02; letter-spacing:-.02em; margin:0 0 18px; }
.hero h1 em { color:var(--vert); font-style:italic; }
.hero p { color:var(--doux); max-width:520px; margin:0 0 6px; font-size:1.05rem; }
.maj { font-size:.82rem; color:var(--doux); }

/* Recherche et onglets */
.outils { position:sticky; top:0; z-index:10; padding:14px 0 12px;
          background:linear-gradient(var(--bg) 75%, transparent); backdrop-filter:blur(6px); }
#recherche { width:100%; padding:14px 20px; border:1px solid var(--bord); border-radius:999px;
             background:var(--carte); color:var(--fg); font-size:1rem; box-shadow:var(--ombre); }
#recherche:focus { outline:2px solid var(--vert); outline-offset:2px; }
.onglets { display:flex; gap:8px; flex-wrap:wrap; margin-top:12px; }
.onglet { border:1px solid var(--bord); background:var(--carte); color:var(--fg); padding:7px 16px;
          border-radius:999px; cursor:pointer; font-size:.88rem; font-family:inherit; }
.onglet:hover { border-color:var(--vert); }
.onglet[aria-pressed="true"] { background:var(--vert); border-color:var(--vert); color:var(--bg); }
.onglet:focus-visible { outline:2px solid var(--vert); outline-offset:2px; }

/* Sections et cartes */
main { padding-bottom:64px; }
h2 { font-family:var(--serif); font-weight:400; font-size:1.7rem; margin:44px 0 16px; letter-spacing:-.01em; }
h2 em { color:var(--vert); }
.grille { display:grid; grid-template-columns:repeat(auto-fill,minmax(290px,1fr)); gap:16px; }
.carte { background:var(--carte); border:1px solid var(--bord); border-radius:22px; padding:20px 22px;
         box-shadow:var(--ombre); display:flex; flex-direction:column; transition:transform .15s, border-color .15s; }
.carte:hover { transform:translateY(-2px); border-color:var(--vert); }
.meta { display:flex; justify-content:space-between; gap:10px; font-size:.76rem; color:var(--doux); margin-bottom:10px; }
.meta b { color:var(--vert); font-weight:600; }
.carte h3 { font-family:var(--serif); font-weight:600; font-size:1.12rem; line-height:1.3; margin:0 0 8px; }
.carte h3 a { text-decoration:none; }
.carte h3 a:hover { color:var(--vert); }
.carte p { margin:0 0 14px; color:var(--doux); font-size:.9rem; }
.lire { margin-top:auto; font-size:.84rem; color:var(--vert); text-decoration:none; font-weight:600; }
.lire:hover { text-decoration:underline; }
.une .carte { background:linear-gradient(160deg, var(--carte), var(--vert-clair)); }
.une .carte h3 { font-size:1.3rem; }
.cache { display:none !important; }
.vide { color:var(--doux); }
footer { border-top:1px solid var(--bord); padding:28px 0 48px; color:var(--doux); font-size:.85rem; }
"""

JS = """
let categorie = "Tout";
const champ = document.getElementById("recherche");
const sections = document.querySelectorAll("[data-cat]");
const boutons = document.querySelectorAll(".onglet");
const une = document.getElementById("une");

function filtrer() {
  const mot = champ.value.trim().toLowerCase();
  sections.forEach(s => {
    const bonneCat = categorie === "Tout" || s.dataset.cat === categorie;
    let visibles = 0;
    s.querySelectorAll(".carte").forEach(c => {
      const ok = bonneCat && (!mot || c.textContent.toLowerCase().includes(mot));
      c.classList.toggle("cache", !ok);
      if (ok) visibles++;
    });
    s.classList.toggle("cache", visibles === 0);
  });
  if (une) une.classList.toggle("cache", categorie !== "Tout" || mot !== "");
}
boutons.forEach(b => b.addEventListener("click", () => {
  boutons.forEach(x => x.setAttribute("aria-pressed", "false"));
  b.setAttribute("aria-pressed", "true");
  categorie = b.dataset.onglet;
  filtrer();
}));
champ.addEventListener("input", filtrer);
"""


def carte(a, avec_categorie=False) -> str:
    date = a["date"].strftime("%d/%m/%Y") if a["date"] else ""
    etiquette = html.escape(a["categorie"]) if avec_categorie else html.escape(a["source"])
    source = f' · {html.escape(a["source"])}' if avec_categorie else ""
    resume = f'<p>{html.escape(a["resume"])}</p>' if a["resume"] else ""
    lien = html.escape(a["lien"], quote=True)
    return (
        '<article class="carte">'
        f'<div class="meta"><span><b>{etiquette}</b>{source}</span><span>{date}</span></div>'
        f'<h3><a href="{lien}" target="_blank" rel="noopener noreferrer">{html.escape(a["titre"])}</a></h3>'
        f'{resume}'
        f'<a class="lire" href="{lien}" target="_blank" rel="noopener noreferrer">Lire l\'article →</a>'
        '</article>'
    )


def generer_html(donnees) -> str:
    maintenant = datetime.now(timezone.utc).strftime("%d/%m/%Y à %H:%M UTC")
    toutes = [a for arts in donnees.values() for a in arts]
    nb_sources = sum(len(s) for s in FEEDS.values())

    # "À la une" : les articles les plus récents, toutes catégories confondues
    vieux = datetime(1970, 1, 1, tzinfo=timezone.utc)
    recents = sorted([a for a in toutes if a["date"]], key=lambda a: a["date"] or vieux, reverse=True)
    une = ""
    if recents:
        cartes_une = "".join(carte(a, avec_categorie=True) for a in recents[:NB_A_LA_UNE])
        une = f'<section id="une" class="une"><h2>À la <em>une</em></h2><div class="grille">{cartes_une}</div></section>'

    onglets = ['<button class="onglet" data-onglet="Tout" aria-pressed="true">Tout</button>']
    sections = []
    for cat, arts in donnees.items():
        c = html.escape(cat, quote=True)
        onglets.append(f'<button class="onglet" data-onglet="{c}" aria-pressed="false">{html.escape(cat)}</button>')
        cartes = "".join(carte(a) for a in arts) or "<p class='vide'>Aucun article récent pour l'instant.</p>"
        sections.append(
            f'<section data-cat="{c}"><h2>{html.escape(cat)}</h2><div class="grille">{cartes}</div></section>'
        )

    page = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>Veille. — l'actualité qui compte</title>
<style>__CSS__</style>
</head>
<body>
<div class="conteneur">
  <nav class="nav">
    <a class="logo" href="#">Veille.</a>
    <div class="nav-liens"><a href="#une">À la une</a><a href="#recherche">Rechercher</a></div>
    <a class="bouton" href="#haut-categories">Thèmes</a>
  </nav>

  <header class="hero">
    <h1>Reste informé,<br>chaque <em>jour.</em></h1>
    <p>Tech, business, Afrique, santé, livres, productivité : tout au même endroit, mis à jour automatiquement.</p>
    <span class="maj">__NB_ARTICLES__ articles · __NB_SOURCES__ sources · mis à jour le __DATE__</span>
  </header>

  <div class="outils" id="haut-categories">
    <input id="recherche" type="search" placeholder="Rechercher un mot : IA, santé, startup…" aria-label="Rechercher">
    <div class="onglets">__ONGLETS__</div>
  </div>

  <main>
    __UNE__
    __SECTIONS__
  </main>
  <footer>Veille. · fabriquée avec des flux RSS gratuits · chaque article renvoie vers son site d'origine.</footer>
</div>
<script>__JS__</script>
</body>
</html>"""
    return (page
            .replace("__CSS__", CSS)
            .replace("__JS__", JS)
            .replace("__NB_ARTICLES__", str(len(toutes)))
            .replace("__NB_SOURCES__", str(nb_sources))
            .replace("__DATE__", maintenant)
            .replace("__ONGLETS__", "".join(onglets))
            .replace("__UNE__", une)
            .replace("__SECTIONS__", "".join(sections)))


if __name__ == "__main__":
    print("Lecture des flux...")
    donnees = lire_flux()
    total = sum(len(v) for v in donnees.values())
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(generer_html(donnees))
    print(f"Terminé : {total} articles écrits dans index.html")
