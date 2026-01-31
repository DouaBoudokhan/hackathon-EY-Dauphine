from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai.agents.agent_builder.base_agent import BaseAgent
from crewai_tools import SerperDevTool, ScrapeWebsiteTool
from crewai_tools.tools.selenium_scraping_tool.selenium_scraping_tool import SeleniumScrapingTool
from typing import List
from crewai import LLM
import os

from ai_insurance.tools.rag_tool import RagRetrieveTool

# Outils de recherche pour accéder aux sources officielles tunisiennes
serper_tool = SerperDevTool(
    country="tn",
    locale="fr",
    location="Tunis, Tunisia",
    n_results=10,
)

# Outils de scraping FIXÉS sur les URLs demandées (pas de paramètres à fournir)
ftusa_tool = ScrapeWebsiteTool(
    website_url="https://www.ftusanet.org/"
)

# Scraper générique (URL passée à l'exécution) pour lire une page exacte trouvée via Serper
generic_webscraper_tool = ScrapeWebsiteTool()

# Rendre ce scraper générique distinguable (les autres scrapers ont le même nom par défaut)
generic_webscraper_tool.name = "Read website content (generic URL)"
generic_webscraper_tool.description = (
    "Scrape the content of any single web page URL provided at runtime (website_url). "
    "Use this after Serper returns the exact page link."
)


# Selenium (HTML) — permet d'extraire les liens /fr/node/... directement depuis le DOM
selenium_html_tool = SeleniumScrapingTool()
selenium_html_tool.name = "Selenium scrape (HTML)"
selenium_html_tool.description = (
    "Use Selenium to read web pages and return HTML for selected elements (outerHTML). "
    "Good for extracting internal links like /fr/node/... from taxonomy pages."
)
selenium_html_tool.return_html = True
selenium_html_tool.wait_time = 2

# Forcer le contenu en français quand possible
for _tool in (ftusa_tool, generic_webscraper_tool):
    try:
        _tool.headers["Accept-Language"] = "fr-FR,fr;q=0.9,en;q=0.5"
    except Exception:
        pass
llm = LLM(
    model=os.getenv("model"),
    api_key=os.getenv("AZURE_API_KEY"),
    base_url=os.getenv('AZURE_API_BASE'),
    api_version=os.getenv("AZURE_API_VERSION"),
    stream=False,
)
@CrewBase
class AiInsurance():
    """
    Crew IA Assurance Tunisie
    
    Chatbot spécialisé dans le cadre légal des assurances en Tunisie:
    - Code des Assurances (Loi n°92-24 du 9 mars 1992)
    - Assurance maladie CNAM (Loi n°2004-71)
    - Veille réglementaire et conformité
    """

    agents: List[BaseAgent]
    tasks: List[Task]

    @agent
    def assistant_reglementaire_assurance(self) -> Agent:
        """Agent unique: assistant réglementaire assurance (juridique, métier, compliance, pédagogique)."""
        rag_tool = RagRetrieveTool(
            ollama_base_url=os.getenv("OLLAMA_BASE_URL") or os.getenv("ollama_base_url") or None,
            embed_model=os.getenv("OLLAMA_EMBED_MODEL") or os.getenv("ollama_embed_model") or None,
        )
        return Agent(
            config=self.agents_config['assistant_reglementaire_assurance'],
            tools=[
                serper_tool,
                ftusa_tool,
                selenium_html_tool,
                generic_webscraper_tool,
                rag_tool,
            ],
            verbose=True,
            llm=llm,
            memory=False,
            max_iter=8,  # Augmenté pour requêtes complexes
        )

    @task
    def reponse_question_assurance(self) -> Task:
        """
        Tâche de réponse aux questions d'assurance.
        Fournit des réponses conformes au cadre légal tunisien.
        """
        return Task(
            config=self.tasks_config['reponse_question_assurance'],
        )

    @crew
    def crew(self) -> Crew:
        """
        Crée le Crew IA Assurance Tunisie
        
        Mode unique: Question/Réponse réglementaire (assurance automobile)
        """
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
            memory=False,  # Activé pour suivi de conversation
        )
