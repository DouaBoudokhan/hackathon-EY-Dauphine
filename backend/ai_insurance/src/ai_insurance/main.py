#!/usr/bin/env python
"""
Chatbot IA Assurance Tunisie
============================
Application de conseil en assurance basée sur le cadre légal tunisien.

Modes d'utilisation:
1. Question/Réponse: Poser des questions sur l'assurance auto ou maladie (CNAM)
2. Veille Réglementaire: Générer des rapports sur les évolutions légales

Cadre légal:
- Code des Assurances (Loi n°92-24 du 9 mars 1992)
- Loi n°2004-71 sur l'assurance maladie (CNAM)
"""
import sys
import warnings
import argparse
import re
from datetime import datetime
from functools import lru_cache
from typing import Iterable
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

warnings.filterwarnings("ignore", category=SyntaxWarning, module="pysbd")


FINANCES_BASE = "https://www.finances.gov.tn"
FINANCES_TAXONOMY_TERM_56 = f"{FINANCES_BASE}/fr/taxonomy/term/56"
FINANCES_NODE_REGIME_FORFAITAIRE_OBLIGATIONS = f"{FINANCES_BASE}/fr/node/955"
FINANCES_SEARCH_NODE = f"{FINANCES_BASE}/fr/search/node"
MAX_FINANCES_EVIDENCE_CHARS = 12000


def _normalize_space(text: str) -> str:
    return " ".join((text or "").split())


def _extract_keywords(question: str) -> list[str]:
    q = (question or "").lower()
    tokens = [t.strip("\"'’.,;:!?()[]{}") for t in q.split()]
    stop = {
        "quelles",
        "sont",
        "les",
        "la",
        "le",
        "des",
        "du",
        "de",
        "en",
        "au",
        "aux",
        "pour",
        "d",
        "l",
        "un",
        "une",
        "et",
        "ou",
        "a",
        "à",
        "dans",
        "cours",
        "activité",
        "activite",
        "tunisie",
    }
    keywords: list[str] = []
    for t in tokens:
        if len(t) >= 4 and t not in stop:
            keywords.append(t)
    # Garder les plus informatifs d'abord (heuristique simple)
    return keywords[:8]


def _looks_fiscal(question: str) -> bool:
    q = (question or "").lower()
    triggers = (
        "fiscal",
        "impôt",
        "impot",
        "tva",
        "taxe",
        "tcl",
        "retenue",
        "foprolos",
        "acompt",
        "forfaitaire",
        "irpp",
        "is",
        "facture",
        "facturation",
        "titre de mouvement",
        "titres de mouvement",
    )
    return any(t in q for t in triggers)


def _score_title(title: str, keywords: Iterable[str]) -> int:
    t = (title or "").lower()
    score = 0
    for kw in keywords:
        if kw and kw in t:
            score += 1
    return score


def _extract_finances_main_text(soup: BeautifulSoup) -> str:
    """Extrait le contenu principal d'une page finances.gov.tn (évite menus/nav).

    Le site est basé sur Drupal: le corps utile est souvent dans un article et/ou
    dans un conteneur .field--name-body.
    """
    if soup is None:
        return ""

    for selector in (
        "article .field--name-body",
        "article",
        "main",
        "body",
    ):
        el = soup.select_one(selector)
        if el:
            text = _normalize_space(el.get_text(" "))
            if text:
                return text
    return ""


@lru_cache(maxsize=8)
def _discover_finances_taxonomy_terms_from_seed(seed_url: str) -> list[str]:
    """Découvre des pages d'index (taxonomy/term/..) à partir d'un node de référence.

    On privilégie Selenium (comme demandé) pour récupérer l'HTML et extraire les href,
    puis on retombe sur requests+BS4 si Selenium échoue.
    """

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.5",
    }

    hrefs: list[str] = []
    try:
        from crewai_tools.tools.selenium_scraping_tool.selenium_scraping_tool import (
            SeleniumScrapingTool,
        )

        tool = SeleniumScrapingTool()
        tool.return_html = True
        tool.wait_time = 2
        html = tool.run(website_url=seed_url, css_element="a[href^='/fr/taxonomy/term/']")
        soup = BeautifulSoup(str(html), "html.parser")
        hrefs = [a.get("href") for a in soup.select("a[href^='/fr/taxonomy/term/']") if a.get("href")]
    except Exception:
        hrefs = []

    if not hrefs:
        try:
            r = requests.get(seed_url, headers=headers, timeout=20)
            r.raise_for_status()
            soup = BeautifulSoup(r.text, "html.parser")
            hrefs = [a.get("href") for a in soup.select("a[href^='/fr/taxonomy/term/']") if a.get("href")]
        except Exception:
            hrefs = []

    terms: list[str] = []
    for h in hrefs:
        if not h:
            continue
        url = h if h.startswith("http") else f"{FINANCES_BASE}{h}"
        if url not in terms:
            terms.append(url)
    return terms


def build_finances_context(
    question: str,
    max_nodes: int = 5,
    max_pages: int = 8,
) -> tuple[list[str], str]:
    """Heuristique sans Serper: part de /fr/taxonomy/term/56, trouve les /fr/node/... dont le titre
    ressemble à la question, scrape ces pages et renvoie (urls, texte agrégé).

    Cela évite que le bot "invente" ou cite un mauvais node.
    """
    if not question:
        return [], ""

    q_lower = question.lower()

    keywords = _extract_keywords(question)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.5",
    }

    # Cas déterministe: la question correspond exactement à une FAQ connue
    if "régime forfaitaire" in q_lower or "regime forfaitaire" in q_lower:
        try:
            page = requests.get(
                FINANCES_NODE_REGIME_FORFAITAIRE_OBLIGATIONS,
                headers=headers,
                timeout=20,
            )
            page.raise_for_status()
            page_soup = BeautifulSoup(page.text, "html.parser")
            title_el = page_soup.select_one("h1")
            title = _normalize_space(title_el.get_text(" ")) if title_el else ""
            text = _extract_finances_main_text(page_soup)
            if len(text) > MAX_FINANCES_EVIDENCE_CHARS:
                text = text[:MAX_FINANCES_EVIDENCE_CHARS] + " …"
            evidence = (
                f"URL: {FINANCES_NODE_REGIME_FORFAITAIRE_OBLIGATIONS}\n"
                f"TITRE: {title}\n"
                f"CONTENU: {text}"
            )
            return [FINANCES_NODE_REGIME_FORFAITAIRE_OBLIGATIONS], evidence
        except Exception:
            # Si ça échoue, on retombe sur l'heuristique taxonomy/term
            pass

    # 2-étapes (comme demandé): partir d'un node "seed" (955) -> découvrir un taxonomy/term
    # -> récupérer les /fr/node/... listés et choisir selon la requête.
    seed_terms = _discover_finances_taxonomy_terms_from_seed(FINANCES_NODE_REGIME_FORFAITAIRE_OBLIGATIONS)

    def _crawl_taxonomy_terms(term_urls: list[str]) -> tuple[list[str], str]:
        candidates: list[tuple[int, str, str]] = []
        seen_nodes: set[str] = set()

        def _score_text_block(title: str, teaser: str) -> int:
            t = (title or "").lower()
            s = (teaser or "").lower()
            score = 0
            for kw in keywords:
                if not kw:
                    continue
                if kw in t:
                    score += 3
                if kw in s:
                    score += 1

            # Désambiguisation: éviter de répondre "régime réel" avec la page "régime réel simplifié"
            if "simplifi" not in q_lower and "simplifi" in t:
                score -= 6
            if "forfait" not in q_lower and "forfait" in t:
                score -= 6

            # Bonus si le titre correspond précisément au libellé recherché
            if "régime réel simplifié" in q_lower or "regime reel simplifie" in q_lower:
                if "régime réel simplifié" in t or "regime reel simplifie" in t:
                    score += 6
            elif "régime réel" in q_lower or "regime reel" in q_lower:
                if ("régime réel" in t or "regime reel" in t) and "simplifi" not in t:
                    score += 4
            return score

        for term_url in term_urls:
            for page_idx in range(max_pages):
                url = term_url if page_idx == 0 else f"{term_url}?page={page_idx}"
                try:
                    resp = requests.get(url, headers=headers, timeout=20)
                    resp.raise_for_status()
                except Exception:
                    break

                soup = BeautifulSoup(resp.text, "html.parser")

                for article in soup.select("article[data-history-node-id]"):
                    a = article.select_one("h2 a[rel='bookmark']")
                    if not a:
                        continue
                    href = a.get("href") or ""
                    if not href.startswith("/fr/node/"):
                        continue

                    title = _normalize_space(a.get_text(" "))
                    teaser = _normalize_space(" ".join(p.get_text(" ") for p in article.select("div p")))
                    score = _score_text_block(title, teaser)
                    if score <= 0:
                        continue

                    node_url = f"{FINANCES_BASE}{href}"
                    if node_url in seen_nodes:
                        continue
                    seen_nodes.add(node_url)

                    candidates.append((score, title, node_url))

        candidates.sort(key=lambda x: (-x[0], x[1]))
        selected_urls = [u for _, _, u in candidates[:max_nodes]]
        if not selected_urls:
            return [], ""

        chunks: list[str] = []
        for url in selected_urls:
            try:
                page = requests.get(url, headers=headers, timeout=20)
                page.raise_for_status()
                page_soup = BeautifulSoup(page.text, "html.parser")
                title_el = page_soup.select_one("h1")
                title = _normalize_space(title_el.get_text(" ")) if title_el else ""
                text = _extract_finances_main_text(page_soup)
                if len(text) > MAX_FINANCES_EVIDENCE_CHARS:
                    text = text[:MAX_FINANCES_EVIDENCE_CHARS] + " …"
                chunks.append(f"URL: {url}\nTITRE: {title}\nCONTENU: {text}")
            except Exception:
                continue

        return selected_urls, "\n\n---\n\n".join(chunks)

    if seed_terms:
        urls, evidence = _crawl_taxonomy_terms(seed_terms)
        if urls and evidence:
            return urls, evidence

    # Recherche interne (plus fiable quand la taxonomy seed ne couvre pas le sujet)
    candidates: list[tuple[int, str, str]] = []
    seen_nodes: set[str] = set()

    def _score_text_block(title: str, teaser: str) -> int:
        t = (title or "").lower()
        s = (teaser or "").lower()
        score = 0
        for kw in keywords:
            if not kw:
                continue
            if kw in t:
                score += 3
            if kw in s:
                score += 1

        if "simplifi" not in q_lower and "simplifi" in t:
            score -= 6
        if "forfait" not in q_lower and "forfait" in t:
            score -= 6

        if "régime réel simplifié" in q_lower or "regime reel simplifie" in q_lower:
            if "régime réel simplifié" in t or "regime reel simplifie" in t:
                score += 6
        elif "régime réel" in q_lower or "regime reel" in q_lower:
            if ("régime réel" in t or "regime reel" in t) and "simplifi" not in t:
                score += 4
        return score

    search_query = " ".join(keywords) if keywords else question
    for page_idx in range(max_pages):
        search_url = f"{FINANCES_SEARCH_NODE}?keys={quote_plus(search_query)}"
        if page_idx:
            search_url += f"&page={page_idx}"
        try:
            resp = requests.get(search_url, headers=headers, timeout=20)
            resp.raise_for_status()
        except Exception:
            break

        soup = BeautifulSoup(resp.text, "html.parser")

        # Les résultats sont souvent dans <h3><a href="https://.../fr/node/...">
        for h3 in soup.select("h3"):
            a = h3.select_one("a[href*='/fr/node/']")
            if not a:
                continue
            href = (a.get("href") or "").strip()
            if "/fr/node/" not in href:
                continue
            node_url = href if href.startswith("http") else f"{FINANCES_BASE}{href}"
            if node_url in seen_nodes:
                continue
            seen_nodes.add(node_url)

            title = _normalize_space(a.get_text(" "))

            # teaser (texte sous le titre)
            teaser = ""
            li = h3.find_parent("li")
            if li:
                teaser = _normalize_space(" ".join(p.get_text(" ") for p in li.select("p")))
            score = _score_text_block(title, teaser)
            if score <= 0:
                continue
            candidates.append((score, title, node_url))

        # Si aucun /fr/node/... trouvé sur cette page, inutile de paginer davantage
        if not soup.select("a[href*='/fr/node/']"):
            break

    candidates.sort(key=lambda x: (-x[0], x[1]))
    selected_urls = [u for _, _, u in candidates[:max_nodes]]

    if selected_urls:
        chunks: list[str] = []
        for url in selected_urls:
            try:
                page = requests.get(url, headers=headers, timeout=20)
                page.raise_for_status()
                page_soup = BeautifulSoup(page.text, "html.parser")
                title_el = page_soup.select_one("h1")
                title = _normalize_space(title_el.get_text(" ")) if title_el else ""
                text = _extract_finances_main_text(page_soup)
                if len(text) > MAX_FINANCES_EVIDENCE_CHARS:
                    text = text[:MAX_FINANCES_EVIDENCE_CHARS] + " …"
                chunks.append(f"URL: {url}\nTITRE: {title}\nCONTENU: {text}")
            except Exception:
                continue
        if chunks:
            return selected_urls, "\n\n---\n\n".join(chunks)

    # Fallback final: taxonomy term historique
    candidates = []
    seen_nodes = set()

    # Parcours de pagination (?page=1, ?page=2...) car beaucoup de contenus ne sont pas en page 1
    for page_idx in range(max_pages):
        url = FINANCES_TAXONOMY_TERM_56 if page_idx == 0 else f"{FINANCES_TAXONOMY_TERM_56}?page={page_idx}"
        try:
            resp = requests.get(url, headers=headers, timeout=20)
            resp.raise_for_status()
        except Exception:
            continue

        soup = BeautifulSoup(resp.text, "html.parser")

        for article in soup.select("article[data-history-node-id]"):
            a = article.select_one("h2 a[rel='bookmark']")
            if not a:
                continue
            href = a.get("href") or ""
            if not href.startswith("/fr/node/"):
                continue

            title = _normalize_space(a.get_text(" "))
            # Teaser visible sur la taxonomy (souvent contient déjà la réponse)
            teaser = _normalize_space(" ".join(p.get_text(" ") for p in article.select("div p")))
            score = _score_text_block(title, teaser)

            node_url = f"{FINANCES_BASE}{href}"
            if node_url in seen_nodes:
                continue
            seen_nodes.add(node_url)

            if score <= 0:
                continue
            # Bonus si on voit des expressions typiques d'obligations déclaratives
            if "doivent" in (title.lower() + " " + teaser.lower()):
                score += 1
            if "déclaration" in (title.lower() + " " + teaser.lower()):
                score += 1

            candidates.append((score, title, node_url))

    candidates.sort(key=lambda x: (-x[0], x[1]))
    selected_urls = [u for _, _, u in candidates[:max_nodes]]

    if not selected_urls:
        return [], ""

    chunks: list[str] = []
    for url in selected_urls:
        try:
            page = requests.get(url, headers=headers, timeout=20)
            page.raise_for_status()
            page_soup = BeautifulSoup(page.text, "html.parser")
            title_el = page_soup.select_one("h1")
            title = _normalize_space(title_el.get_text(" ")) if title_el else ""
            text = _extract_finances_main_text(page_soup)
            if len(text) > MAX_FINANCES_EVIDENCE_CHARS:
                text = text[:MAX_FINANCES_EVIDENCE_CHARS] + " …"
            chunks.append(f"URL: {url}\nTITRE: {title}\nCONTENU: {text}")
        except Exception:
            continue

    return selected_urls, "\n\n---\n\n".join(chunks)


def process_question(crew_factory, question: str) -> str:
    """Process a question through the CrewAI insurance assistant."""
    inputs = {
        'question_utilisateur': question,
        'current_year': str(datetime.now().year),
    }

    # Pre-scraping for fiscal questions
    if _looks_fiscal(question):
        urls, evidence = build_finances_context(question)
        if urls and evidence:
            inputs['urls_suggerees'] = "\n".join(urls)
            inputs['sources_pre_scrapees'] = evidence

    try:
        crew = crew_factory.crew()
        result = crew.kickoff(inputs=inputs)
        output = getattr(result, "raw", str(result))
        return output
    except Exception as exc:
        return f"Une erreur est survenue: {exc}"


def run_text_mode():
    """Run the chatbot in text mode (original behavior)."""
    print("\n" + "="*60)
    print("🏛️ CHATBOT IA ASSURANCE TUNISIE")
    print("="*60)
    print("\nDomaines couverts:")
    print("  🚗 Assurance Automobile (RC obligatoire)")
    print("  🏥 Assurance Maladie (CNAM)")
    print("  📋 Cadre légal et réglementaire")
    print("\n" + "-"*60)
    print("Saisissez vos questions (tapez 'q' pour quitter).")
    
    from ai_insurance.crew import AiInsurance
    crew_factory = AiInsurance()

    while True:
        try:
            question = input("\n📝 Votre question: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSession terminée.")
            break

        if not question:
            continue

        if question.lower() in {"q", "quit", "exit", "quitter"}:
            print("Fermeture de l'assistant. À bientôt!")
            break

        print("\n⏳ Analyse en cours...\n")
        output = process_question(crew_factory, question)
        print("\n" + "="*60)
        print("✅ RÉPONSE")
        print("="*60)
        print(f"\n{output}\n")


def run_voice_mode(voice_type: str = "cedar"):
    """Run the chatbot in voice mode using GPT-Realtime."""
    import time

    print("\n" + "="*60)
    print("🏛️ ASSISTANT VOCAL IA ASSURANCE TUNISIE - GPT-REALTIME")
    print("="*60)
    print("🎤 Voice: Azure GPT-Realtime (STT + TTS)")
    print("🧠 Brain: CrewAI Insurance Assistant (RAG, Web Scraping)")
    print("="*60 + "\n")

    try:
        from ai_insurance.tools.voice.gpt_realtime import GPTRealtimeVoice
    except ImportError as e:
        print(f"❌ Erreur d'import: {e}")
        print("   Installez: pip install pyaudio websockets")
        return

    # Initialize voice with selected voice type
    try:
        voice = GPTRealtimeVoice(voice=voice_type)
    except Exception as e:
        print(f"❌ Erreur initialisation voice: {e}")
        return

    if not voice.is_available():
        print("❌ Dépendances manquantes.")
        print("   Installez: pip install pyaudio websockets")
        return

    # Initialize CrewAI
    print("🔧 Initialisation CrewAI...")
    from ai_insurance.crew import AiInsurance
    crew_factory = AiInsurance()

    def clean_for_speech(text: str) -> str:
        """Clean text for TTS - remove markdown, URLs, paths."""
        # Remove markdown
        text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
        text = re.sub(r'\*(.+?)\*', r'\1', text)
        text = re.sub(r'#+\s*', '', text)
        text = re.sub(r'\[(.+?)\]\(.+?\)', r'\1', text)
        text = re.sub(r'`(.+?)`', r'\1', text)
        # Remove URLs
        text = re.sub(r'https?://\S+', '', text)
        # Remove file paths
        text = re.sub(r'[A-Za-z]:\\[^\s]+', '', text)
        text = re.sub(r'/[A-Za-z0-9/_-]+\.\w+', '', text)
        # Clean whitespace
        text = re.sub(r'\n\s*\n', '\n', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    print("\n" + "="*50)
    print("🎤 MODE VOCAL ACTIVÉ")
    print("="*50)
    print("Parlez naturellement - l'assistant vous répondra")
    print("Dites 'quitter' ou 'au revoir' pour arrêter")
    print("="*50 + "\n")

    # Welcome message
    welcome = "Bonjour, je suis l'assistant IA Assurance Tunisie. Posez-moi vos questions sur l'assurance automobile ou la CNAM."
    print(f"🤖 Assistant: {welcome}")
    voice.speak(welcome)

    exit_words = ["quitter", "au revoir", "stop", "arrêter", "fin", "bye", "exit"]

    while True:
        try:
            print("\n" + "-"*50)
            print("🎤 C'EST VOTRE TOUR DE PARLER...")
            print("-"*50)

            user_text = voice.listen_once(timeout_seconds=15)

            if not user_text:
                retry_msg = "Je n'ai pas compris. Pouvez-vous répéter votre question?"
                print(f"🤖 Assistant: {retry_msg}")
                voice.speak(retry_msg)
                continue

            print(f"\n👤 Vous: {user_text}")

            # Check for exit
            if any(word in user_text.lower() for word in exit_words):
                goodbye = "Au revoir. N'hésitez pas à revenir pour toute question sur les assurances en Tunisie."
                print(f"🤖 Assistant: {goodbye}")
                voice.speak(goodbye)
                break

            # Process through CrewAI
            print("\n🔄 Traitement par CrewAI...")
            response = process_question(crew_factory, user_text)

            clean_response = clean_for_speech(response)
            # Truncate for display
            display_response = clean_response[:300] + "..." if len(clean_response) > 300 else clean_response
            print(f"\n🤖 Assistant: {display_response}")

            voice.speak(clean_response)
            time.sleep(0.5)

        except KeyboardInterrupt:
            print("\n\n👋 Au revoir!")
            break
        except Exception as e:
            print(f"\n❌ Erreur: {e}")
            voice.speak("Une erreur s'est produite. Veuillez réessayer.")


def run():
    """
    Launch the chatbot. Use --voice flag for voice mode.
    
    Exemples de questions:
    - "Quelles sont les garanties obligatoires de l'assurance auto?"
    - "Comment fonctionne le remboursement CNAM?"
    - "Quels sont les délais pour déclarer un sinistre?"
    """
    parser = argparse.ArgumentParser(description="Chatbot IA Assurance Tunisie")
    parser.add_argument('--voice', '-v', action='store_true',
                        help='Activer le mode vocal (GPT-Realtime)')
    parser.add_argument('--voice-type', '-vt', type=str, default='cedar',
                        choices=['cedar', 'shimmer', 'nova', 'alloy', 'echo', 'fable', 'onyx'],
                        help='Choisir la voix: cedar (homme chaleureux), shimmer (femme), nova (femme pro), alloy (neutre), echo (homme), fable (homme UK), onyx (homme grave)')

    # Parse only known args to avoid conflicts with other entry points
    args, _ = parser.parse_known_args()

    if args.voice:
        run_voice_mode(voice_type=args.voice_type)
    else:
        run_text_mode()


def run_voice_entry():
    """Direct entry point for voice mode."""
    run_voice_mode()


def veille():
    """
    Mode veille réglementaire: Générer un rapport sur les évolutions légales.
    
    Types d'analyse:
    - mise_a_jour_legale
    - analyse_impact
    - synthese_periodique
    - alerte_changement
    """
    print("\n" + "="*60)
    print("📊 VEILLE RÉGLEMENTAIRE - ASSURANCES TUNISIE")
    print("="*60)
    
    print("\nTypes d'analyse disponibles:")
    print("  1. mise_a_jour_legale - Nouvelles publications légales")
    print("  2. analyse_impact - Impact d'un texte spécifique")
    print("  3. synthese_periodique - Récapitulatif des évolutions")
    print("  4. alerte_changement - Alertes sur changements critiques")
    print("\n" + "-"*60)
    
    sujet = input("\n📌 Sujet de veille: ").strip()
    if not sujet:
        sujet = "Évolutions récentes du régime CNAM"

    type_analyse = input("📋 Type d'analyse (1-4): ").strip()
    types_map = {
        '1': 'mise_a_jour_legale',
        '2': 'analyse_impact',
        '3': 'synthese_periodique',
        '4': 'alerte_changement'
    }
    type_analyse = types_map.get(type_analyse, 'synthese_periodique')

    # IMPORTANT: on ne transmet que les mêmes paramètres pour toutes les tâches
    # (question_utilisateur + current_year) afin d'assurer une interpolation identique.
    question_veille = f"[VEILLE:{type_analyse}] {sujet}"
    inputs = {
        'question_utilisateur': question_veille,
        'current_year': str(datetime.now().year),
        'urls_suggerees': "",
        'sources_pre_scrapees': "",
    }

    print(f"\n⏳ Analyse réglementaire (type: {type_analyse})...\n")
    
    try:
        from ai_insurance.crew import AiInsurance

        result = AiInsurance().crew().kickoff(inputs=inputs)
        print("\n" + "="*60)
        print("✅ RAPPORT GÉNÉRÉ")
        print("="*60)
        print(result)
        print("\nℹ️ Note: configuration actuelle = 1 agent / 1 tâche (pas de fichier rapport généré automatiquement).")
    except Exception as e:
        raise Exception(f"Erreur lors de la génération du rapport: {e}")


def train():
    """
    Entraîner le crew sur un nombre d'itérations donné.
    """
    question_train = "Quelles sont les garanties de l'assurance auto obligatoire en Tunisie?"
    inputs = {
        "question_utilisateur": question_train,
        'current_year': str(datetime.now().year),
        'urls_suggerees': "",
        'sources_pre_scrapees': "",
    }
    try:
        from ai_insurance.crew import AiInsurance

        AiInsurance().crew().train(
            n_iterations=int(sys.argv[1]), 
            filename=sys.argv[2], 
            inputs=inputs
        )
    except Exception as e:
        raise Exception(f"Erreur lors de l'entraînement: {e}")

def replay():
    """
    Rejouer l'exécution du crew depuis une tâche spécifique.
    """
    try:
        from ai_insurance.crew import AiInsurance

        AiInsurance().crew().replay(task_id=sys.argv[1])
    except Exception as e:
        raise Exception(f"Erreur lors du replay: {e}")


def test():
    """
    Tester l'exécution du crew et retourner les résultats.
    """
    question_test = "Quels sont les droits des victimes d'accident de la route en Tunisie?"
    inputs = {
        "question_utilisateur": question_test,
        "current_year": str(datetime.now().year),
        'urls_suggerees': "",
        'sources_pre_scrapees': "",
    }
    
    try:
        from ai_insurance.crew import AiInsurance

        AiInsurance().crew().test(
            n_iterations=int(sys.argv[1]), 
            eval_llm=sys.argv[2], 
            inputs=inputs
        )
    except Exception as e:
        raise Exception(f"Erreur lors du test: {e}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] == "veille":
            veille()
        elif sys.argv[1] == "train":
            train()
        elif sys.argv[1] == "replay":
            replay()
        elif sys.argv[1] == "test":
            test()
        else:
            run()
    else:
        run()
