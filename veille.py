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
        ("Numerama", "https://www.numerama.com/feed/"),            # à vérifier
        ("Korben", "https://korben.info/feed"),                    # à vérifier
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
        ("Le Monde", "https://www.lemonde.fr/rss/une.xml"),        # à vérifier
    ],
    "Santé": [
        ("OMS (WHO)", "https://www.who.int/rss-feeds/news-english.xml"),
        ("BBC Health", "https://feeds.bbci.co.uk/news/health/rss.xml"),
    ],
    "Science": [
        ("ScienceDaily", "https://www.sciencedaily.com/rss/all.xml"),
        ("Futura Sciences", "https://www.futura-sciences.com/rss/actualites.xml"),  # à vérifier
    ],
    "Livres": [
        ("The Guardian Books", "https://www.theguardian.com/books/rss"),
        ("Literary Hub", "https://lithub.com/feed/"),              # à vérifier
    ],
    "Productivité": [
        ("Farnam Street", "https://fs.blog/feed/"),                # à vérifier
        ("Lifehacker", "https://lifehacker.com/feed/rss"),         # à vérifier
        ("Ness Labs", "https://nesslabs.com/feed"),                # à vérifier
        ("Cal Newport", "https://calnewport.com/feed/"),           # à vérifier
    ],
}

ARTICLES_PAR_SOURCE = 8   # combien d'articles garder par source
MAX_JOURS = 30            # ignorer les articles plus vieux que 30 jours
LONGUEUR_RESUME = 220     # taille max du petit résumé (en caractères)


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


def carte(a) -> str:
    date = a["date"].strftime("%d/%m/%Y") if a["date"] else ""
    resume = f'<p>{html.escape(a["resume"])}</p>' if a["resume"] else ""
    return (
        '<article class="carte">'
        f'<div class="meta"><span>{html.escape(a["source"])}</span><span>{date}</span></div>'
        f'<h3><a href="{html.escape(a["lien"], quote=True)}" target="_blank" rel="noopener noreferrer">'
        f'{html.escape(a["titre"])}</a></h3>{resume}</article>'
    )


def generer_html(donnees) -> str:
    maintenant = datetime.now(timezone.utc).strftime("%d/%m/%Y à %H:%M UTC")
    onglets = ['<button class="onglet actif" data-cat="Tout">Tout</button>']
    sections = []
    for i, (cat, arts) in enumerate(donnees.items()):
        onglets.append(f'<button class="onglet" data-cat="{html.escape(cat, quote=True)}">{html.escape(cat)}</button>')
        cartes = "".join(carte(a) for a in arts) or "<p class='vide'>Aucun article pour l'instant.</p>"
        sections.append(
            f'<section class="cat" data-cat="{html.escape(cat, quote=True)}">'
            f"<h2>{html.escape(cat)}</h2><div class='grille'>{cartes}</div></section>"
        )
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ma Veille</title>
<style>
  :root {{ --bg:#f6f7f9; --fg:#1c2330; --carte:#fff; --accent:#2563eb; --gris:#6b7280; --bord:#e5e7eb; }}
  @media (prefers-color-scheme: dark) {{
    :root {{ --bg:#10141c; --fg:#e6e9ef; --carte:#1a2030; --accent:#7aa2ff; --gris:#9aa3b2; --bord:#2a3246; }}
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,sans-serif; background:var(--bg); color:var(--fg); }}
  header {{ padding:20px 16px 8px; max-width:1100px; margin:auto; }}
  header h1 {{ margin:0 0 4px; font-size:1.6rem; }}
  header small {{ color:var(--gris); }}
  .barre {{ max-width:1100px; margin:auto; padding:8px 16px; position:sticky; top:0; background:var(--bg); z-index:5; }}
  #recherche {{ width:100%; padding:10px 12px; border:1px solid var(--bord); border-radius:8px;
               background:var(--carte); color:var(--fg); font-size:1rem; margin-bottom:8px; }}
  .onglets {{ display:flex; gap:6px; flex-wrap:wrap; }}
  .onglet {{ border:1px solid var(--bord); background:var(--carte); color:var(--fg);
            padding:6px 12px; border-radius:999px; cursor:pointer; font-size:.9rem; }}
  .onglet.actif {{ background:var(--accent); border-color:var(--accent); color:#fff; }}
  main {{ max-width:1100px; margin:auto; padding:0 16px 40px; }}
  h2 {{ margin:24px 0 10px; font-size:1.2rem; }}
  .grille {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(280px,1fr)); gap:12px; }}
  .carte {{ background:var(--carte); border:1px solid var(--bord); border-radius:10px; padding:12px 14px; }}
  .carte h3 {{ margin:6px 0; font-size:1rem; line-height:1.3; }}
  .carte a {{ color:var(--fg); text-decoration:none; }}
  .carte a:hover {{ color:var(--accent); text-decoration:underline; }}
  .carte p {{ margin:0; color:var(--gris); font-size:.88rem; line-height:1.4; }}
  .meta {{ display:flex; justify-content:space-between; font-size:.75rem; color:var(--accent); }}
  .cache {{ display:none; }}
  .vide {{ color:var(--gris); }}
</style>
</head>
<body>
<header>
  <h1>📰 Ma Veille</h1>
  <small>Mis à jour le {maintenant}</small>
</header>
<div class="barre">
  <input id="recherche" type="search" placeholder="Rechercher un mot (IA, santé, startup...)">
  <div class="onglets">{''.join(onglets)}</div>
</div>
<main>{''.join(sections)}</main>
<script>
  let categorie = "Tout";
  const cartes = document.querySelectorAll(".carte");
  const sections = document.querySelectorAll(".cat");
  const champ = document.getElementById("recherche");

  function filtrer() {{
    const mot = champ.value.trim().toLowerCase();
    sections.forEach(s => {{
      const bonneCat = categorie === "Tout" || s.dataset.cat === categorie;
      let visibles = 0;
      s.querySelectorAll(".carte").forEach(c => {{
        const ok = bonneCat && (!mot || c.textContent.toLowerCase().includes(mot));
        c.classList.toggle("cache", !ok);
        if (ok) visibles++;
      }});
      s.classList.toggle("cache", visibles === 0);
    }});
  }}
  document.querySelectorAll(".onglet").forEach(b => b.addEventListener("click", () => {{
    document.querySelectorAll(".onglet").forEach(x => x.classList.remove("actif"));
    b.classList.add("actif");
    categorie = b.dataset.cat;
    filtrer();
  }}));
  champ.addEventListener("input", filtrer);
</script>
</body>
</html>"""


if __name__ == "__main__":
    print("Lecture des flux...")
    donnees = lire_flux()
    total = sum(len(v) for v in donnees.values())
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(generer_html(donnees))
    print(f"Terminé : {total} articles écrits dans index.html")
