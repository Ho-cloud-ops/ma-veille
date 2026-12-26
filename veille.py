#!/usr/bin/env python3
"""Ma Veille : récupère des flux RSS gratuits et génère une page index.html.

Usage :  python veille.py
Résultat : index.html (à ouvrir dans le navigateur ou à publier sur GitHub Pages)
"""
import html
import json
import re
import sys
import urllib.parse
import urllib.request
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
    "Data & IA (pro)": [
        ("KDnuggets", "https://www.kdnuggets.com/tag/artificial-intelligence/feed"),
        ("Towards Data Science", "https://towardsdatascience.com/feed"),
        ("Analytics Vidhya", "https://www.analyticsvidhya.com/feed"),
        ("DataCamp", "https://www.datacamp.com/blog/rss.xml"),                 # à vérifier
        ("IEEE Spectrum IA", "https://spectrum.ieee.org/feeds/topic/artificial-intelligence.rss"),
    ],
    "Ingénierie": [
        ("Engineering.com", "https://www.engineering.com/feed/"),
        ("IEEE Spectrum Robotique", "https://spectrum.ieee.org/feeds/topic/robotics.rss"),
        ("Frontiers Mech. Eng.", "https://www.frontiersin.org/journals/mechanical-engineering/rss"),
        ("Interesting Engineering", "https://interestingengineering.com/feed"),  # à vérifier
        ("MIT News · Mécanique", "https://news.mit.edu/rss/topic/mechanical-engineering"),  # à vérifier
        ("Hackaday", "https://hackaday.com/blog/feed/"),                        # à vérifier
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
    # Pas de flux officiel trouvé pour le Togo AI Lab : on utilise Google Actualités,
    # qui crée un flux RSS pour n'importe quelle recherche (à vérifier).
    "Togo IA & Data": [
        ("Google Actualités · Togo AI Lab",
         "https://news.google.com/rss/search?q=%22Togo+AI+Lab%22+OR+%22Togo+Data+Lab%22&hl=fr&gl=FR&ceid=FR:fr"),
        ("Google Actualités · IA au Togo",
         "https://news.google.com/rss/search?q=intelligence+artificielle+Togo&hl=fr&gl=FR&ceid=FR:fr"),
        ("AfriqueITNews", "https://afriqueitnews.com/feed/"),                  # à vérifier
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
    "Énergie & Climat": [
        ("Carbon Brief", "https://www.carbonbrief.org/feed/"),                 # à vérifier
    ],
    "Agriculture": [
        ("AgFunder News", "https://agfundernews.com/feed"),                    # à vérifier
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

# Sources déjà en français : elles n'ont pas de bouton "Traduire".
# Si tu ajoutes une source française, ajoute son nom ici.
SOURCES_FR = {"Numerama", "Korben", "France 24", "Le Monde", "RFI Afrique", "iciLome",
              "Jeune Afrique", "Futura Sciences", "AfriqueITNews"}

# ---------------------------------------------------------------------------
# 2. UN SUJET À APPRENDRE CHAQUE JOUR
#    Le programme en choisit un par jour, dans l'ordre de cette liste, puis
#    recommence au début quand elle est finie. Ajoute les tiens à la fin !
#    Format : (titre affiché, titre de la page Wikipédia, domaine,
#              mini-défi de 15 minutes, recherche pour les vidéos)
# ---------------------------------------------------------------------------
SUJETS = [
    ("L'apprentissage automatique", "Apprentissage automatique", "IA & Data",
     "Explique avec tes mots la différence entre « apprendre par exemples » et « suivre des règles écrites à la main ».",
     "machine learning expliqué simplement"),
    ("Les réseaux de neurones", "Réseau de neurones artificiels", "IA & Data",
     "Dessine un mini réseau : 3 entrées, 2 neurones cachés, 1 sortie. Que fait chaque flèche ?",
     "réseau de neurones expliqué simplement"),
    ("Le théorème de Bayes", "Théorème de Bayes", "IA & Data",
     "Un test détecte 99 % des malades mais se trompe sur 5 % des sains. Cherche pourquoi un test positif ne veut pas dire « malade à 99 % ».",
     "théorème de Bayes expliqué"),
    ("La régression linéaire", "Régression linéaire", "IA & Data",
     "Prends 5 points (surface, prix) et trace à la main une droite qui passe « au mieux » au milieu.",
     "régression linéaire expliquée simplement"),
    ("Le big data", "Big data", "IA & Data",
     "Cite 3 données qu'une application de livraison collecte sur toi, et à quoi elles peuvent servir.",
     "big data expliqué simplement"),
    ("L'entrepôt de données", "Entrepôt de données", "IA & Data",
     "Imagine l'entrepôt de données d'un marché de Lomé : quelles tables (produits, ventes, clients) créerais-tu ?",
     "data warehouse expliqué"),
    ("Le langage SQL", "Structured Query Language", "Code",
     "Écris la requête qui donne les 3 produits les plus vendus d'une table « ventes ».",
     "SQL pour débutants"),
    ("Git et le versionnage", "Git", "Code",
     "Crée un dépôt vide, fais 2 commits et regarde l'historique avec git log.",
     "git pour débutants"),
    ("Les API", "Interface de programmation", "Code",
     "Ouvre dans ton navigateur l'adresse d'une API publique et observe la réponse en JSON.",
     "api rest expliqué simplement"),
    ("Python, le langage", "Python (langage)", "Code",
     "Écris une fonction qui prend une liste de notes et renvoie la moyenne.",
     "python astuces débutant"),
    ("La complexité des algorithmes", "Algorithme", "Code",
     "Compare : chercher un nom dans une liste non triée et dans une liste triée. Lequel est plus rapide, et pourquoi ?",
     "algorithme expliqué simplement"),
    ("La cryptographie", "Cryptographie", "Sécurité",
     "Chiffre un mot avec le code de César (décalage de 3), puis demande à un ami de le déchiffrer.",
     "cryptographie expliquée simplement"),
    ("La sécurité informatique", "Sécurité des systèmes d'information", "Sécurité",
     "Vérifie que tes comptes importants ont un mot de passe unique et une double authentification.",
     "cybersécurité bonnes pratiques"),
    ("La blockchain", "Blockchain", "Tech",
     "Explique en 3 phrases à quoi sert un registre que personne ne peut modifier en secret.",
     "blockchain expliquée simplement"),
    ("L'informatique en nuage", "Informatique en nuage", "Tech",
     "Liste 3 services « dans le nuage » que tu utilises déjà sans y penser.",
     "cloud computing expliqué"),
    ("L'Internet des objets", "Internet des objets", "Tech",
     "Imagine un capteur bon marché qui aiderait un agriculteur togolais. Que mesure-t-il ?",
     "internet des objets expliqué"),
    ("L'éthique de l'IA", "Éthique de l'intelligence artificielle", "IA & Data",
     "Trouve un exemple où une IA pourrait être injuste envers un groupe de personnes, et comment l'éviter.",
     "éthique intelligence artificielle"),
    ("Le traitement automatique des langues", "Traitement automatique des langues", "IA & Data",
     "Réfléchis : pourquoi est-ce plus difficile pour une IA de comprendre l'éwé ou le kabyè que l'anglais ?",
     "traitement automatique du langage"),
    ("L'intérêt composé", "Intérêt composé", "Argent",
     "Calcule ce que deviennent 100 000 FCFA placés à 5 % par an pendant 10 ans.",
     "intérêt composé expliqué"),
    ("Le principe de Pareto (80/20)", "Principe de Pareto", "Business",
     "Dans ta semaine, trouve les 20 % d'activités qui te donnent 80 % de tes résultats.",
     "principe de pareto 80/20"),
    ("Le modèle d'affaires", "Modèle d'affaires", "Business",
     "Décris en 5 lignes le modèle d'affaires de ton app de veille : qui paie, pour quoi ?",
     "business model canvas expliqué"),
    ("La microfinance", "Microfinance", "Argent",
     "Cherche comment fonctionne un prêt de microfinance et qui peut en bénéficier près de chez toi.",
     "microfinance expliquée"),
    ("L'étude de marché", "Étude de marché", "Business",
     "Pose 3 questions à 3 personnes sur un produit que tu imagines. Note ce qui t'a surpris.",
     "étude de marché comment faire"),
    ("Le test A/B", "Test A/B", "Business",
     "Imagine deux titres pour ta revue. Comment saurais-tu lequel donne le plus de clics ?",
     "test AB expliqué"),
    ("Le design thinking", "Design thinking", "Business",
     "Choisis un petit problème du quotidien et liste 5 solutions possibles, même folles.",
     "design thinking expliqué"),
    ("L'économie circulaire", "Économie circulaire", "Monde",
     "Trouve un déchet de ton quotidien qui pourrait devenir la matière première d'un petit commerce.",
     "économie circulaire expliquée"),
    ("L'agriculture de précision", "Agriculture de précision", "Monde",
     "Cherche un exemple où des données (météo, sol) aident à mieux cultiver. Comment l'adapter en Afrique ?",
     "agriculture de précision"),
    ("L'énergie solaire", "Énergie solaire", "Monde",
     "Estime combien d'ampoules et de téléphones un petit panneau solaire peut alimenter.",
     "énergie solaire expliquée"),
    ("Le paludisme", "Paludisme", "Santé",
     "Liste 3 gestes de prévention et cherche lequel est le plus efficace selon l'OMS.",
     "paludisme prévention"),
    ("Le sommeil", "Sommeil", "Santé",
     "Note ton heure de coucher et de lever pendant 3 jours. Que remarques-tu ?",
     "sommeil comment mieux dormir"),
    ("La technique Pomodoro", "Technique Pomodoro", "Productivité",
     "Travaille 25 minutes sans téléphone, puis 5 minutes de pause. Combien de cycles as-tu tenus ?",
     "technique pomodoro"),
    ("Les biais cognitifs", "Biais cognitif", "Esprit",
     "Pense à une décision récente : quel biais a pu t'influencer ?",
     "biais cognitifs exemples"),
    ("La théorie des jeux", "Théorie des jeux", "Esprit",
     "Cherche le « dilemme du prisonnier » et explique pourquoi coopérer est parfois risqué.",
     "théorie des jeux dilemme du prisonnier"),
    ("L'inflation", "Inflation", "Argent",
     "Compare le prix d'un produit que tu achètes souvent il y a 5 ans et aujourd'hui.",
     "inflation expliquée simplement"),
    ("La statistique", "Statistique", "IA & Data",
     "Sur 5 notes de ton choix, calcule la moyenne, la médiane et dis laquelle représente le mieux le groupe.",
     "statistiques pour débutants"),
]

USER_AGENT = "MaVeille/1.0 (veille personnelle; GitHub Pages)"
WIKI = "https://fr.wikipedia.org"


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
                        "langue": "fr" if (nom in SOURCES_FR or nom.startswith("Google Actualités")) else "en",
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
# 3. WIKIPÉDIA : résumé du sujet du jour + contenus du jour (gratuit, sans clé)
# ---------------------------------------------------------------------------
def couper(texte: str, n: int) -> str:
    texte = re.sub(r"\s+", " ", texte or "").strip()
    if len(texte) <= n:
        return texte
    return texte[:n].rsplit(" ", 1)[0] + "…"


def http_json(url: str):
    """Télécharge une adresse et renvoie le JSON. Wikipédia demande un User-Agent."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def infos_page(p: dict) -> dict:
    """Extrait titre, texte, lien et image d'une page Wikipédia (format 'résumé')."""
    titre = (p.get("normalizedtitle") or (p.get("titles") or {}).get("normalized")
             or (p.get("title") or "").replace("_", " "))
    return {
        "titre": titre,
        "description": p.get("description") or "",
        "texte": couper(p.get("extract", ""), 320),
        "url": ((p.get("content_urls") or {}).get("desktop") or {}).get("page")
               or f"{WIKI}/wiki/{urllib.parse.quote(titre.replace(' ', '_'))}",
        "image": (p.get("thumbnail") or {}).get("source", ""),
    }


def resume_wikipedia(titre: str):
    """Résumé d'une page Wikipédia (ou None si introuvable)."""
    url = f"{WIKI}/api/rest_v1/page/summary/{urllib.parse.quote(titre.replace(' ', '_'), safe='')}"
    try:
        return infos_page(http_json(url))
    except Exception as err:
        print(f"  (Wikipédia : pas de résumé pour « {titre} ») {err}", file=sys.stderr)
        return None


def sujet_du_jour(jour=None) -> dict:
    """Choisit le sujet à apprendre aujourd'hui (le même toute la journée)."""
    jour = jour or datetime.now(timezone.utc).date()
    affiche, titre_wiki, domaine, defi, video = SUJETS[jour.toordinal() % len(SUJETS)]
    wiki = resume_wikipedia(titre_wiki) or {}
    return {
        "titre": affiche,
        "domaine": domaine,
        "defi": defi,
        "texte": couper(wiki.get("texte", ""), 520),
        "image": wiki.get("image", ""),
        "wiki_url": wiki.get("url") or f"{WIKI}/wiki/{urllib.parse.quote(titre_wiki.replace(' ', '_'))}",
        "video_url": "https://www.youtube.com/results?search_query=" + urllib.parse.quote(video),
        "numero": jour.toordinal() % len(SUJETS) + 1,
    }


def wiki_du_jour(jour=None) -> list:
    """Quelques sujets différents chaque jour : article du jour, ce jour-là, les plus lus."""
    jour = jour or datetime.now(timezone.utc)

    def flux(j):
        try:
            return http_json(f"{WIKI}/api/rest_v1/feed/featured/{j:%Y/%m/%d}")
        except Exception as err:
            print(f"  (Wikipédia du jour indisponible pour {j:%d/%m}) {err}", file=sys.stderr)
            return {}

    d = flux(jour)
    hier = flux(jour - timedelta(days=1)) if not (d.get("mostread") or {}).get("articles") else {}
    if not d and not hier:
        return []
    cartes = []

    # 1. Dans l'actualité (récent) — si Wikipédia en publie pour cette langue
    for item in (d.get("news") or hier.get("news") or [])[:2]:
        liens = item.get("links") or []
        if not liens:
            continue
        c = infos_page(liens[0])
        c["etiquette"] = "Dans l'actualité"
        c["texte"] = couper(re.sub(r"<[^>]+>", "", html.unescape(item.get("story", ""))), 260) or c["texte"]
        cartes.append(c)

    # 2. L'article mis en avant aujourd'hui
    if d.get("tfa"):
        c = infos_page(d["tfa"])
        c["etiquette"] = "Article du jour"
        cartes.append(c)

    # 3. Les pages les plus lues hier : ce qui intéresse les gens en ce moment
    ignore = ("Liste", "Décès", "Portail", "Wikipédia", "Accueil", "Spécial")
    lus = [a for a in ((d.get("mostread") or hier.get("mostread") or {}).get("articles") or [])
           if ":" not in (a.get("title") or "")
           and not (a.get("title") or "").startswith(ignore)
           and not (a.get("title") or "").replace("_", "").isdigit()]
    for rang, a in enumerate(lus[:4], start=1):
        c = infos_page(a)
        c["etiquette"] = f"Très lu en ce moment · n°{rang}"
        cartes.append(c)

    # 4. Un seul clin d'œil historique, le plus récent possible
    evenements = sorted((e for e in (d.get("onthisday") or []) if e.get("pages")),
                        key=lambda e: e.get("year") or 0, reverse=True)
    for ev in evenements[:1]:
        c = infos_page(ev["pages"][0])
        c["etiquette"] = f"Il y a longtemps · {ev.get('year', '')}".strip(" ·")
        c["texte"] = couper(ev.get("text", "") or c["texte"], 260)
        cartes.append(c)
    return cartes


# ---------------------------------------------------------------------------
# 4. L'APPARENCE : le style est dans CSS, le comportement dans JS.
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
.actions { margin-top:auto; display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; }
.traduire { border:1px solid var(--bord); background:transparent; color:var(--doux); border-radius:999px;
            padding:5px 12px; font-size:.78rem; cursor:pointer; font-family:inherit; }
.traduire:hover { border-color:var(--vert); color:var(--vert); }
.traduire:disabled { opacity:.6; cursor:wait; }

/* Menu Thèmes */
.menu-wrap { position:relative; }
.menu { position:absolute; right:0; top:calc(100% + 10px); z-index:40; min-width:230px; max-height:70vh; overflow:auto;
        background:var(--carte); border:1px solid var(--bord); border-radius:18px; padding:8px; box-shadow:var(--ombre); }
.menu[hidden] { display:none; }
.menu button { display:block; width:100%; text-align:left; background:transparent; border:0; color:var(--fg);
               font:inherit; font-size:.92rem; padding:9px 14px; border-radius:12px; cursor:pointer; }
.menu button:hover, .menu button:focus-visible { background:var(--vert-clair); outline:none; }
.menu button[aria-pressed="true"] { color:var(--vert); font-weight:700; }
main { scroll-margin-top:150px; }
.une .carte { background:linear-gradient(160deg, var(--carte), var(--vert-clair)); }
.une .carte h3 { font-size:1.3rem; }

/* Sujet du jour */
.apprendre { display:grid; grid-template-columns:1.4fr 1fr; gap:24px; background:var(--vert); color:#f3fbf5;
             border-radius:28px; padding:34px; box-shadow:var(--ombre); }
@media (prefers-color-scheme: dark) { .apprendre { background:#0f3a24; } }
@media (max-width:760px) { .apprendre { grid-template-columns:1fr; padding:24px; } }
.apprendre .etiquette { font-size:.78rem; letter-spacing:.08em; text-transform:uppercase; opacity:.8; }
.apprendre h3 { font-family:var(--serif); font-weight:400; font-size:clamp(1.9rem,4vw,2.8rem); line-height:1.08;
                margin:8px 0 14px; letter-spacing:-.01em; }
.apprendre p { margin:0 0 18px; opacity:.92; max-width:560px; }
.apprendre .liens { display:flex; gap:10px; flex-wrap:wrap; }
.apprendre .liens a { border:1px solid rgba(255,255,255,.55); color:#fff; border-radius:999px; padding:8px 18px;
                      font-size:.88rem; text-decoration:none; }
.apprendre .liens a:hover { background:#fff; color:var(--vert); }
.defi { background:rgba(255,255,255,.12); border-radius:20px; padding:20px 22px; align-self:start; }
.defi b { display:block; font-family:var(--serif); font-size:1.15rem; font-weight:600; margin-bottom:6px; }
.defi span { font-size:.95rem; opacity:.95; }
.carte img { width:100%; height:140px; object-fit:cover; border-radius:14px; margin-bottom:12px; }
.carte .desc { color:var(--vert); font-size:.8rem; margin:-4px 0 8px; }
.note { color:var(--doux); font-size:.8rem; margin:10px 2px 0; }
.cache { display:none !important; }
.vide { color:var(--doux); }
footer { border-top:1px solid var(--bord); padding:28px 0 48px; color:var(--doux); font-size:.85rem; }
"""

JS = """
let categorie = "Tout";
const champ = document.getElementById("recherche");
const sections = document.querySelectorAll("[data-cat]");
const une = document.getElementById("du-jour");

const menu = document.getElementById("menu-themes");
const btnThemes = document.getElementById("btn-themes");

function fermerMenu() { menu.hidden = true; btnThemes.setAttribute("aria-expanded", "false"); }

function choisir(cat, defiler) {
  categorie = cat;
  document.querySelectorAll("[data-onglet]").forEach(b =>
    b.setAttribute("aria-pressed", b.dataset.onglet === cat ? "true" : "false"));
  filtrer();
  if (defiler) document.getElementById("resultats").scrollIntoView({ behavior: "smooth", block: "start" });
}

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
// Onglets et menu Thèmes : même fonction pour les deux
document.querySelectorAll("[data-onglet]").forEach(b => b.addEventListener("click", () => {
  choisir(b.dataset.onglet, b.closest(".menu") !== null);
  fermerMenu();
}));
champ.addEventListener("input", filtrer);

// Ouvrir / fermer le menu Thèmes
btnThemes.addEventListener("click", e => {
  e.stopPropagation();
  const ouvert = menu.hidden;
  menu.hidden = !ouvert;
  btnThemes.setAttribute("aria-expanded", String(ouvert));
});
document.addEventListener("click", e => { if (!menu.contains(e.target)) fermerMenu(); });
document.addEventListener("keydown", e => { if (e.key === "Escape") fermerMenu(); });

// Les liens du haut (Apprendre, Wikipédia, À la une) fonctionnent même si un thème est choisi
document.querySelectorAll(".nav-liens a").forEach(a => a.addEventListener("click", () => {
  if (categorie !== "Tout" || champ.value) { champ.value = ""; choisir("Tout", false); }
}));

// Traduction anglais -> français
async function traduireCarte(btn) {
  const carte = btn.closest(".carte");
  const titre = carte.querySelector("h3 a");
  const resume = carte.querySelector("p");
  const original = "🌐 Traduire en français";

  if (carte.dataset.fr === "1") {               // revenir à l'anglais
    titre.textContent = carte.dataset.titreEn;
    if (resume) resume.textContent = carte.dataset.resumeEn;
    carte.dataset.fr = "0"; btn.textContent = original;
    return;
  }
  const secours = () => window.open(
    "https://translate.google.com/translate?sl=auto&tl=fr&u=" + encodeURIComponent(btn.dataset.url),
    "_blank", "noopener");

  if (!("Translator" in self)) { secours(); return; }   // navigateur sans traducteur intégré
  btn.disabled = true;
  try {
    const options = { sourceLanguage: "en", targetLanguage: "fr" };
    if ((await Translator.availability(options)) === "unavailable") throw new Error("indisponible");
    btn.textContent = "Traduction…";
    const traducteur = await Translator.create({
      ...options,
      monitor(m) { m.addEventListener("downloadprogress", e =>
        btn.textContent = "Téléchargement du modèle " + Math.round(e.loaded * 100) + " %"); }
    });
    carte.dataset.titreEn = titre.textContent;
    carte.dataset.resumeEn = resume ? resume.textContent : "";
    titre.textContent = await traducteur.translate(titre.textContent);
    if (resume && resume.textContent) resume.textContent = await traducteur.translate(resume.textContent);
    carte.dataset.fr = "1"; btn.textContent = "↩ Voir l'original";
  } catch (err) {
    btn.textContent = original; secours();
  } finally { btn.disabled = false; }
}
document.addEventListener("click", e => {
  const b = e.target.closest(".traduire");
  if (b) traduireCarte(b);
});
"""


def carte(a, avec_categorie=False) -> str:
    date = a["date"].strftime("%d/%m/%Y") if a["date"] else ""
    etiquette = html.escape(a["categorie"]) if avec_categorie else html.escape(a["source"])
    source = f' · {html.escape(a["source"])}' if avec_categorie else ""
    resume = f'<p>{html.escape(a["resume"])}</p>' if a["resume"] else ""
    lien = html.escape(a["lien"], quote=True)
    # Bouton de traduction seulement pour les articles en anglais
    traduire = (f'<button class="traduire" type="button" data-url="{lien}">🌐 Traduire en français</button>'
                if a.get("langue") == "en" else "")
    return (
        '<article class="carte">'
        f'<div class="meta"><span><b>{etiquette}</b>{source}</span><span>{date}</span></div>'
        f'<h3><a href="{lien}" target="_blank" rel="noopener noreferrer">{html.escape(a["titre"])}</a></h3>'
        f'{resume}'
        '<div class="actions">'
        f'<a class="lire" href="{lien}" target="_blank" rel="noopener noreferrer">Lire l\'article →</a>'
        f'{traduire}</div>'
        '</article>'
    )


def bloc_apprendre(s) -> str:
    """Grande carte verte : le sujet à apprendre aujourd'hui."""
    if not s:
        return ""
    e = html.escape
    texte = f"<p>{e(s['texte'])}</p>" if s["texte"] else ""
    return (
        '<section id="apprendre"><h2>À apprendre <em>aujourd\'hui</em></h2>'
        '<div class="apprendre"><div>'
        f'<span class="etiquette">{e(s["domaine"])} · sujet n°{s["numero"]}</span>'
        f'<h3>{e(s["titre"])}</h3>{texte}'
        '<div class="liens">'
        f'<a href="{e(s["wiki_url"], quote=True)}" target="_blank" rel="noopener noreferrer">Lire sur Wikipédia →</a>'
        f'<a href="{e(s["video_url"], quote=True)}" target="_blank" rel="noopener noreferrer">Voir des vidéos →</a>'
        '</div></div>'
        f'<div class="defi"><b>Mini-défi · 15 minutes</b><span>{e(s["defi"])}</span></div>'
        '</div></section>'
    )


def carte_wiki(c) -> str:
    e = html.escape
    image = f'<img src="{e(c["image"], quote=True)}" alt="" loading="lazy" onerror="this.remove()">' if c.get("image") else ""
    desc = f'<div class="desc">{e(c["description"])}</div>' if c.get("description") else ""
    texte = f'<p>{e(c["texte"])}</p>' if c.get("texte") else ""
    lien = e(c["url"], quote=True)
    return (
        f'<article class="carte">{image}'
        f'<div class="meta"><span><b>{e(c["etiquette"])}</b></span></div>'
        f'<h3><a href="{lien}" target="_blank" rel="noopener noreferrer">{e(c["titre"])}</a></h3>'
        f'{desc}{texte}'
        f'<a class="lire" href="{lien}" target="_blank" rel="noopener noreferrer">Lire sur Wikipédia →</a>'
        '</article>'
    )


def bloc_wiki(cartes) -> str:
    if not cartes:
        return ""
    return (
        '<section id="wikipedia"><h2>Wikipédia <em>du jour</em></h2>'
        f'<div class="grille">{"".join(carte_wiki(c) for c in cartes)}</div>'
        '<p class="note">Textes issus de Wikipédia, disponibles sous licence CC BY-SA.</p></section>'
    )


def generer_html(donnees, apprendre=None, wiki=None) -> str:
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
    # Tout ce qui est "du jour" est regroupé (et caché quand on choisit un thème)
    du_jour = f'<div id="du-jour">{bloc_apprendre(apprendre)}{bloc_wiki(wiki)}{une}</div>'
    une = du_jour

    onglets = ['<button class="onglet" data-onglet="Tout" aria-pressed="true">Tout</button>']
    menu = ['<button type="button" data-onglet="Tout" aria-pressed="true">Tout</button>']
    sections = []
    for cat, arts in donnees.items():
        c = html.escape(cat, quote=True)
        onglets.append(f'<button class="onglet" data-onglet="{c}" aria-pressed="false">{html.escape(cat)}</button>')
        menu.append(f'<button type="button" data-onglet="{c}" aria-pressed="false">{html.escape(cat)}</button>')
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
    <div class="nav-liens"><a href="#apprendre">Apprendre</a><a href="#wikipedia">Wikipédia</a><a href="#une">À la une</a><a href="#recherche">Rechercher</a></div>
    <div class="menu-wrap">
      <button class="bouton" id="btn-themes" type="button" aria-haspopup="true" aria-expanded="false" aria-controls="menu-themes">Thèmes ▾</button>
      <div class="menu" id="menu-themes" hidden>__MENU__</div>
    </div>
  </nav>

  <header class="hero">
    <h1>Reste informé,<br>chaque <em>jour.</em></h1>
    <p>Tech, business, Afrique, santé, livres, productivité : tout au même endroit, mis à jour automatiquement.</p>
    <span class="maj">__NB_ARTICLES__ articles · __NB_SOURCES__ sources · mis à jour le __DATE__</span>
  </header>

  <div class="outils">
    <input id="recherche" type="search" placeholder="Rechercher un mot : IA, santé, startup…" aria-label="Rechercher">
    <div class="onglets">__ONGLETS__</div>
  </div>

  <main id="resultats">
    __UNE__
    __SECTIONS__
  </main>
  <footer>Veille. · fabriquée avec des flux RSS gratuits et Wikipédia · chaque article renvoie vers son site d'origine.</footer>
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
            .replace("__MENU__", "".join(menu))
            .replace("__UNE__", une)
            .replace("__SECTIONS__", "".join(sections)))


if __name__ == "__main__":
    print("Lecture des flux...")
    donnees = lire_flux()
    total = sum(len(v) for v in donnees.values())
    print("Sujet du jour et Wikipédia...")
    sujet = sujet_du_jour()
    wiki = wiki_du_jour()
    print(f"  sujet : {sujet['titre']} · {len(wiki)} cartes Wikipédia")
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(generer_html(donnees, sujet, wiki))
    print(f"Terminé : {total} articles écrits dans index.html")
