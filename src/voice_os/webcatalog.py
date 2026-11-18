"""Websites by name: about 160 popular sites, and searching them: "open reddit", "search stack overflow for <words>".

The catalog: search engines, AI tools, developer sites and documentation, learning, scholarly research, news,
video and music, shopping, social sites, productivity, maps and weather; no banks, no government sites, nothing
for adults. Each site has a fixed https address, a word its Firefox title shows (checked after it opens), the
names it is called by, and how "search <site> for <words>" searches it: the site's own public search address,
or a DuckDuckGo search limited to the site's domain (as voice_os.research does), or not at all (chat and mail
apps, where a search would be a message). voice_os.sites merges the catalog into SITES and its allowed hosts, so
"open reddit" and "go to stack overflow" open them like any fixed page: a spoken name only picks a site, and
the address never comes from speech. Only plain spoken words go into a search address.

A catalog site opens only with a verb ("open slack"; voice_os.parse): the bare word "slack", "medium" or
"booking" stays a word, where the older sites ("you tube") open by name alone. Any other name is
voice_os.webplace's: an installed app, else the site a web search finds.
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass
from typing import Any

from voice_os.packs import Match, Pack, PackCapability
from voice_os.pagecontrol import page_name, robot_check

# "search <site> for <words>" through DuckDuckGo, limited to the site's domain.
SITE = "site"


@dataclass(frozen=True)
class WebSite:
    key: str
    label: str
    url: str
    # A word or words of the page title in Firefox, checked after the page opens. Brands, not common words: a
    # Firefox window already showing it is focused instead of opening another tab (voice_os.sites.open_https).
    title_token: str
    # Spoken names; the first is said back. Plain lower case words, none an older site, app or agent name.
    aliases: tuple[str, ...]
    kind: str
    # The site's own search address with {q} for the words, SITE, or "" for no search.
    search: str = ""
    # What the search page's title shows, {q} for the words, when it is known (Google's "<words> - Google Search");
    # otherwise the title token, which shows the site is in front but not that its results are.
    search_token: str = ""


_S = WebSite
# Specific names before general ones, so the first site whose token a title shows is the specific one ("Google
# Scholar" before "Google"). voice_os.sites.site_from_title finds these sites only by a whole part of the title.
CATALOG: tuple[WebSite, ...] = (
    # Search engines.
    _S("bing", "Bing", "https://www.bing.com/", "Bing", ("bing", "microsoft bing"), "search"),
    _S("duckduckgo", "DuckDuckGo", "https://duckduckgo.com/", "DuckDuckGo", ("duck duck go", "duckduckgo"), "search",
       "https://duckduckgo.com/?q={q}", "{q} at DuckDuckGo"),
    _S("brave_search", "Brave Search", "https://search.brave.com/", "Brave Search", ("brave search",), "search",
       "https://search.brave.com/search?q={q}"),
    _S("ecosia", "Ecosia", "https://www.ecosia.org/", "Ecosia", ("ecosia",), "search",
       "https://www.ecosia.org/search?q={q}"),
    _S("startpage", "Startpage", "https://www.startpage.com/", "Startpage", ("startpage", "start page"), "search",
       "https://www.startpage.com/do/search?q={q}"),
    _S("yahoo_finance", "Yahoo Finance", "https://finance.yahoo.com/", "Yahoo Finance", ("yahoo finance",), "news"),
    _S("yahoo", "Yahoo", "https://www.yahoo.com/", "Yahoo", ("yahoo",), "search",
       "https://search.yahoo.com/search?p={q}", "Yahoo Search"),
    _S("wolfram_alpha", "Wolfram Alpha", "https://www.wolframalpha.com/", "Wolfram", ("wolfram alpha", "wolfram"),
       "search", "https://www.wolframalpha.com/input?i={q}"),
    # AI tools: no search, since a "search" there is a message to the model.
    _S("gemini", "Google Gemini", "https://gemini.google.com/app", "Gemini", ("gemini", "google gemini"), "ai"),
    _S("google_ai_studio", "Google AI Studio", "https://aistudio.google.com/", "AI Studio",
       ("google ai studio", "ai studio"), "ai"),
    _S("notebooklm", "NotebookLM", "https://notebooklm.google.com/", "NotebookLM",
       ("notebook l m", "notebook lm", "notebooklm"), "ai"),
    _S("perplexity", "Perplexity", "https://www.perplexity.ai/", "Perplexity", ("perplexity", "perplexity ai"), "ai"),
    _S("microsoft_copilot", "Microsoft Copilot", "https://copilot.microsoft.com/", "Copilot",
       ("microsoft copilot", "microsoft co pilot"), "ai"),
    _S("deepseek", "DeepSeek", "https://chat.deepseek.com/", "DeepSeek", ("deep seek", "deepseek"), "ai"),
    _S("mistral", "Le Chat by Mistral AI", "https://chat.mistral.ai/chat", "Mistral",
       ("mistral", "mistral ai", "le chat"), "ai"),
    _S("openrouter", "OpenRouter", "https://openrouter.ai/", "OpenRouter", ("open router", "openrouter"), "ai"),
    _S("openai_platform", "OpenAI Platform", "https://platform.openai.com/", "OpenAI Platform",
       ("open ai platform", "openai platform"), "ai"),
    _S("ollama", "Ollama", "https://ollama.com/", "Ollama", ("ollama",), "ai", SITE),
    # Developer sites and documentation.
    _S("stackoverflow", "Stack Overflow", "https://stackoverflow.com/", "Stack Overflow", ("stack overflow",),
       "developer", "https://stackoverflow.com/search?q={q}"),
    _S("robotics_stackexchange", "Robotics Stack Exchange", "https://robotics.stackexchange.com/",
       "Robotics Stack Exchange", ("robotics stack exchange",), "developer",
       "https://robotics.stackexchange.com/search?q={q}"),
    _S("askubuntu", "Ask Ubuntu", "https://askubuntu.com/", "Ask Ubuntu", ("ask ubuntu",), "developer",
       "https://askubuntu.com/search?q={q}"),
    _S("github_docs", "GitHub Docs", "https://docs.github.com/en", "GitHub Docs",
       ("git hub docs", "github docs", "git hub documentation"), "developer", SITE),
    _S("gitlab", "GitLab", "https://gitlab.com/", "GitLab", ("gitlab", "git lab"), "developer",
       "https://gitlab.com/search?search={q}"),
    _S("bitbucket", "Bitbucket", "https://bitbucket.org/", "Bitbucket", ("bitbucket", "bit bucket"), "developer"),
    _S("pypi", "PyPI", "https://pypi.org/", "PyPI", ("pypi", "pie pie", "py pi", "python package index"),
       "developer", "https://pypi.org/search/?q={q}"),
    _S("npm", "npm", "https://www.npmjs.com/", "npm", ("npm", "n p m", "node package manager"), "developer",
       "https://www.npmjs.com/search?q={q}"),
    _S("crates_io", "crates.io", "https://crates.io/", "crates.io", ("crates dot io", "rust crates", "crates"),
       "developer", "https://crates.io/search?q={q}"),
    _S("python_docs", "Python documentation", "https://docs.python.org/3/library/index.html",
       "Python Standard Library", ("python docs", "python documentation", "python library docs"), "developer",
       "https://docs.python.org/3/search.html?q={q}", "Python 3"),
    _S("python_org", "Python.org", "https://www.python.org/", "Python.org", ("python dot org", "python website"),
       "developer"),
    _S("mdn", "MDN Web Docs", "https://developer.mozilla.org/en-US/", "MDN",
       ("m d n", "mdn", "mdn web docs", "m d n web docs", "mozilla developer network"), "developer",
       "https://developer.mozilla.org/en-US/search?q={q}"),
    _S("w3schools", "W3Schools", "https://www.w3schools.com/", "W3Schools", ("w three schools", "w3schools"),
       "developer", SITE),
    _S("devdocs", "DevDocs", "https://devdocs.io/", "DevDocs", ("dev docs", "devdocs"), "developer"),
    _S("docker_hub", "Docker Hub", "https://hub.docker.com/", "Docker Hub", ("docker hub",), "developer", SITE),
    _S("docker_docs", "Docker Docs", "https://docs.docker.com/", "Docker Docs", ("docker docs", "docker documentation"),
       "developer", SITE),
    _S("kubernetes", "Kubernetes documentation", "https://kubernetes.io/docs/home/", "Kubernetes",
       ("kubernetes", "kubernetes docs"), "developer", SITE),
    _S("ros_docs", "ROS 2 Documentation", "https://docs.ros.org/en/rolling/", "ROS 2 Documentation",
       ("ross docs", "ross documentation", "ros docs", "r o s docs", "ross two docs"), "developer", SITE),
    _S("isaac_sim_docs", "Isaac Sim documentation", "https://docs.isaacsim.omniverse.nvidia.com/latest/index.html",
       "Isaac Sim", ("isaac sim docs", "isaac sim documentation"), "developer", SITE),
    _S("vscode_docs", "VS Code documentation", "https://code.visualstudio.com/docs",
       "Documentation for Visual Studio Code", ("vs code docs", "visual studio code docs", "vs code documentation"),
       "developer", SITE),
    _S("go_dev", "The Go Programming Language", "https://go.dev/", "Go Programming Language",
       ("golang", "go language", "go programming language"), "developer", SITE),
    _S("nodejs", "Node.js", "https://nodejs.org/en", "Node.js", ("node js", "node dot js", "nodejs"), "developer",
       SITE),
    _S("typescript", "TypeScript", "https://www.typescriptlang.org/", "TypeScript", ("typescript", "type script"),
       "developer", SITE),
    _S("pytorch", "PyTorch", "https://pytorch.org/", "PyTorch", ("pytorch", "pie torch", "py torch"), "developer",
       SITE),
    _S("tensorflow", "TensorFlow", "https://www.tensorflow.org/", "TensorFlow", ("tensorflow", "tensor flow"),
       "developer", SITE),
    _S("numpy", "NumPy", "https://numpy.org/", "NumPy", ("numpy", "num pie", "num py"), "developer", SITE),
    _S("pandas", "pandas", "https://pandas.pydata.org/", "Python Data Analysis", ("pandas", "pandas docs"),
       "developer", SITE),
    _S("scikit_learn", "scikit-learn", "https://scikit-learn.org/stable/", "scikit-learn",
       ("scikit learn", "sci kit learn"), "developer", SITE),
    _S("matplotlib", "Matplotlib", "https://matplotlib.org/", "Matplotlib", ("matplotlib", "mat plot lib"),
       "developer", SITE),
    _S("jupyter", "Project Jupyter", "https://jupyter.org/", "Jupyter",
       ("jupyter", "jupyter notebook", "jupiter notebook"), "developer"),
    _S("leetcode", "LeetCode", "https://leetcode.com/", "LeetCode", ("leetcode", "leet code"), "developer"),
    _S("replit", "Replit", "https://replit.com/", "Replit", ("replit", "rep lit"), "developer"),
    _S("hacker_news", "Hacker News", "https://news.ycombinator.com/", "Hacker News", ("hacker news",), "developer",
       SITE),
    _S("dev_to", "DEV Community", "https://dev.to/", "DEV Community", ("dev to", "dev community"), "developer", SITE),
    _S("geeksforgeeks", "GeeksforGeeks", "https://www.geeksforgeeks.org/", "GeeksforGeeks",
       ("geeks for geeks", "geeksforgeeks"), "developer", SITE),
    _S("cppreference", "cppreference.com", "https://en.cppreference.com/", "cppreference",
       ("c plus plus reference", "cpp reference"), "developer", SITE),
    _S("arch_wiki", "ArchWiki", "https://wiki.archlinux.org/", "ArchWiki", ("arch wiki", "arch linux wiki"),
       "developer", "https://wiki.archlinux.org/index.php?search={q}"),
    _S("overleaf", "Overleaf", "https://www.overleaf.com/", "Overleaf", ("overleaf", "over leaf"), "productivity"),
    _S("kaggle", "Kaggle", "https://www.kaggle.com/", "Kaggle", ("kaggle",), "learning",
       "https://www.kaggle.com/search?q={q}"),
    # Learning and reference.
    _S("coursera", "Coursera", "https://www.coursera.org/", "Coursera", ("coursera",), "learning",
       "https://www.coursera.org/search?query={q}"),
    _S("edx", "edX", "https://www.edx.org/", "edX", ("e d x", "edx"), "learning", "https://www.edx.org/search?q={q}"),
    _S("khan_academy", "Khan Academy", "https://www.khanacademy.org/", "Khan Academy", ("khan academy",), "learning",
       "https://www.khanacademy.org/search?page_search_query={q}"),
    _S("udemy", "Udemy", "https://www.udemy.com/", "Udemy", ("udemy",), "learning",
       "https://www.udemy.com/courses/search/?q={q}"),
    _S("mit_ocw", "MIT OpenCourseWare", "https://ocw.mit.edu/", "MIT OpenCourseWare",
       ("m i t open courseware", "open courseware", "m i t o c w"), "learning", "https://ocw.mit.edu/search/?q={q}"),
    _S("duolingo", "Duolingo", "https://www.duolingo.com/", "Duolingo", ("duolingo",), "learning"),
    _S("codecademy", "Codecademy", "https://www.codecademy.com/", "Codecademy", ("codecademy", "code academy"),
       "learning", SITE),
    _S("quizlet", "Quizlet", "https://quizlet.com/", "Quizlet", ("quizlet",), "learning", SITE),
    _S("britannica", "Britannica", "https://www.britannica.com/", "Britannica",
       ("britannica", "encyclopedia britannica"), "learning", "https://www.britannica.com/search?query={q}"),
    _S("wiktionary", "Wiktionary", "https://en.wiktionary.org/", "Wiktionary", ("wiktionary",), "learning",
       "https://en.wiktionary.org/w/index.php?search={q}"),
    _S("merriam_webster", "Merriam-Webster", "https://www.merriam-webster.com/", "Merriam-Webster",
       ("merriam webster",), "learning", "https://www.merriam-webster.com/dictionary/{q}"),
    _S("thesaurus", "Thesaurus.com", "https://www.thesaurus.com/", "Thesaurus.com", ("thesaurus", "thesaurus dot com"),
       "learning", "https://www.thesaurus.com/browse/{q}"),
    _S("google_translate", "Google Translate", "https://translate.google.com/", "Google Translate",
       ("google translate",), "learning"),
    _S("deepl", "DeepL Translate", "https://www.deepl.com/translator", "DeepL", ("deepl", "deep l"), "learning"),
    # Scholarly research (arXiv, Hugging Face papers and the AI labs are voice_os.research's).
    _S("google_scholar", "Google Scholar", "https://scholar.google.com/", "Google Scholar", ("google scholar",),
       "research", "https://scholar.google.com/scholar?q={q}", "{q} - Google Scholar"),
    _S("semantic_scholar", "Semantic Scholar", "https://www.semanticscholar.org/", "Semantic Scholar",
       ("semantic scholar",), "research", "https://www.semanticscholar.org/search?q={q}"),
    _S("researchgate", "ResearchGate", "https://www.researchgate.net/", "ResearchGate", ("research gate",),
       "research", "https://www.researchgate.net/search?q={q}"),
    _S("ieee_xplore", "IEEE Xplore", "https://ieeexplore.ieee.org/", "IEEE Xplore",
       ("i triple e xplore", "i triple e explore", "ieee xplore", "ieee explore"), "research",
       "https://ieeexplore.ieee.org/search/searchresult.jsp?queryText={q}"),
    _S("acm_dl", "ACM Digital Library", "https://dl.acm.org/", "ACM Digital Library",
       ("a c m digital library", "acm digital library"), "research", "https://dl.acm.org/action/doSearch?AllField={q}"),
    _S("springer", "Springer Nature Link", "https://link.springer.com/", "Springer", ("springer", "springer link"),
       "research", "https://link.springer.com/search?query={q}"),
    _S("sciencedirect", "ScienceDirect", "https://www.sciencedirect.com/", "ScienceDirect", ("science direct",),
       "research", "https://www.sciencedirect.com/search?qs={q}"),
    _S("biorxiv", "bioRxiv", "https://www.biorxiv.org/", "bioRxiv", ("bio archive",), "research", SITE),
    _S("openreview", "OpenReview", "https://openreview.net/", "OpenReview", ("open review", "openreview"),
       "research", "https://openreview.net/search?term={q}"),
    _S("dblp", "dblp", "https://dblp.org/", "dblp", ("d b l p", "dblp"), "research", "https://dblp.org/search?q={q}"),
    _S("jstor", "JSTOR", "https://www.jstor.org/", "JSTOR", ("j stor", "jay stor", "jstor"), "research"),
    _S("zotero", "Zotero", "https://www.zotero.org/", "Zotero", ("zotero",), "research"),
    _S("elicit", "Elicit", "https://elicit.com/", "Elicit", ("elicit",), "research"),
    _S("internet_archive", "Internet Archive", "https://archive.org/", "Internet Archive",
       ("internet archive", "wayback machine"), "research", "https://archive.org/search?query={q}"),
    _S("project_gutenberg", "Project Gutenberg", "https://www.gutenberg.org/", "Project Gutenberg",
       ("project gutenberg", "gutenberg"), "research", "https://www.gutenberg.org/ebooks/search/?query={q}"),
    # News.
    _S("google_news", "Google News", "https://news.google.com/", "Google News", ("google news",), "news",
       "https://news.google.com/search?q={q}"),
    _S("bbc_news", "BBC News", "https://www.bbc.com/news", "BBC", ("b b c news", "bbc news", "b b c", "bbc"),
       "news", SITE),
    _S("reuters", "Reuters", "https://www.reuters.com/", "Reuters", ("reuters",), "news", SITE),
    _S("ap_news", "AP News", "https://apnews.com/", "AP News", ("a p news", "ap news", "associated press"), "news",
       SITE),
    _S("guardian", "The Guardian", "https://www.theguardian.com/international", "The Guardian",
       ("guardian", "the guardian"), "news", SITE),
    _S("nytimes", "The New York Times", "https://www.nytimes.com/", "New York Times",
       ("new york times", "the new york times", "n y times"), "news", SITE),
    _S("washington_post", "The Washington Post", "https://www.washingtonpost.com/", "Washington Post",
       ("washington post", "the washington post"), "news", SITE),
    _S("al_jazeera", "Al Jazeera", "https://www.aljazeera.com/", "Al Jazeera", ("al jazeera", "aljazeera"), "news",
       SITE),
    _S("cnn", "CNN", "https://edition.cnn.com/", "CNN", ("c n n", "cnn"), "news", SITE),
    _S("npr", "NPR", "https://www.npr.org/", "NPR", ("n p r", "npr"), "news", SITE),
    _S("bloomberg", "Bloomberg", "https://www.bloomberg.com/", "Bloomberg", ("bloomberg",), "news", SITE),
    _S("economist", "The Economist", "https://www.economist.com/", "The Economist", ("economist", "the economist"),
       "news", SITE),
    _S("techcrunch", "TechCrunch", "https://techcrunch.com/", "TechCrunch", ("tech crunch", "techcrunch"), "news",
       SITE),
    _S("the_verge", "The Verge", "https://www.theverge.com/", "The Verge", ("verge", "the verge"), "news", SITE),
    _S("ars_technica", "Ars Technica", "https://arstechnica.com/", "Ars Technica", ("ars technica",), "news", SITE),
    _S("ieee_spectrum", "IEEE Spectrum", "https://spectrum.ieee.org/", "IEEE Spectrum",
       ("i triple e spectrum", "ieee spectrum"), "news", SITE),
    _S("mit_tech_review", "MIT Technology Review", "https://www.technologyreview.com/", "MIT Technology Review",
       ("m i t technology review", "technology review"), "news", SITE),
    _S("robot_report", "The Robot Report", "https://www.therobotreport.com/", "The Robot Report",
       ("robot report", "the robot report"), "news", SITE),
    _S("espn", "ESPN", "https://www.espn.com/", "ESPN", ("e s p n", "espn"), "news", SITE),
    # Video and music.
    _S("youtube_music", "YouTube Music", "https://music.youtube.com/", "YouTube Music",
       ("you tube music", "youtube music"), "video"),
    _S("netflix", "Netflix", "https://www.netflix.com/", "Netflix", ("netflix", "net flix"), "video"),
    _S("twitch", "Twitch", "https://www.twitch.tv/", "Twitch", ("twitch",), "video",
       "https://www.twitch.tv/search?term={q}"),
    _S("vimeo", "Vimeo", "https://vimeo.com/", "Vimeo", ("vimeo",), "video", SITE),
    _S("spotify", "Spotify", "https://open.spotify.com/", "Spotify", ("spotify",), "video",
       "https://open.spotify.com/search/{q}"),
    _S("soundcloud", "SoundCloud", "https://soundcloud.com/", "SoundCloud", ("soundcloud", "sound cloud"), "video",
       "https://soundcloud.com/search?q={q}"),
    _S("bandcamp", "Bandcamp", "https://bandcamp.com/", "Bandcamp", ("bandcamp", "band camp"), "video", SITE),
    _S("imdb", "IMDb", "https://www.imdb.com/", "IMDb", ("i m d b", "imdb"), "video", "https://www.imdb.com/find/?q={q}"),
    _S("rotten_tomatoes", "Rotten Tomatoes", "https://www.rottentomatoes.com/", "Rotten Tomatoes",
       ("rotten tomatoes",), "video", SITE),
    # Shopping: a search is fine; buying is never done (AGENTS.md: purchases need "approve submit").
    _S("amazon", "Amazon", "https://www.amazon.com/", "Amazon", ("amazon", "amazon dot com"), "shopping",
       "https://www.amazon.com/s?k={q}", "Amazon.com : {q}"),
    _S("ebay", "eBay", "https://www.ebay.com/", "eBay", ("ebay", "e bay"), "shopping",
       "https://www.ebay.com/sch/i.html?_nkw={q}"),
    _S("etsy", "Etsy", "https://www.etsy.com/", "Etsy", ("etsy",), "shopping", "https://www.etsy.com/search?q={q}"),
    _S("ikea", "IKEA", "https://www.ikea.com/", "IKEA", ("ikea",), "shopping"),
    _S("best_buy", "Best Buy", "https://www.bestbuy.com/", "Best Buy", ("best buy",), "shopping"),
    _S("newegg", "Newegg", "https://www.newegg.com/", "Newegg", ("newegg", "new egg"), "shopping"),
    _S("digikey", "DigiKey", "https://www.digikey.com/", "DigiKey", ("digi key", "digikey"), "shopping", SITE),
    _S("mouser", "Mouser Electronics", "https://www.mouser.com/", "Mouser", ("mouser", "mouser electronics"),
       "shopping", SITE),
    _S("adafruit", "Adafruit", "https://www.adafruit.com/", "Adafruit", ("adafruit", "ada fruit"), "shopping", SITE),
    _S("sparkfun", "SparkFun", "https://www.sparkfun.com/", "SparkFun", ("sparkfun", "spark fun"), "shopping", SITE),
    # Social sites and messaging. Typing and sending there go through dictation and "approve submit".
    _S("reddit", "Reddit", "https://www.reddit.com/", "Reddit", ("reddit",), "social",
       "https://www.reddit.com/search/?q={q}"),
    # X's titles end in "/ X" ("Home / X"); a bare "X" would match nearly every title.
    _S("x_twitter", "X", "https://x.com/", "/ X", ("twitter", "x dot com"), "social"),
    _S("linkedin", "LinkedIn", "https://www.linkedin.com/", "LinkedIn", ("linkedin", "linked in"), "social",
       "https://www.linkedin.com/search/results/all/?keywords={q}"),
    _S("facebook", "Facebook", "https://www.facebook.com/", "Facebook", ("facebook", "face book"), "social"),
    _S("instagram", "Instagram", "https://www.instagram.com/", "Instagram", ("instagram",), "social"),
    _S("tiktok", "TikTok", "https://www.tiktok.com/", "TikTok", ("tiktok", "tik tok", "tick tock"), "social"),
    _S("pinterest", "Pinterest", "https://www.pinterest.com/", "Pinterest", ("pinterest",), "social",
       "https://www.pinterest.com/search/pins/?q={q}"),
    _S("quora", "Quora", "https://www.quora.com/", "Quora", ("quora",), "social", SITE),
    _S("bluesky", "Bluesky", "https://bsky.app/", "Bluesky", ("bluesky", "blue sky"), "social"),
    _S("medium", "Medium", "https://medium.com/", "Medium", ("medium dot com", "medium blog"), "social", SITE),
    _S("substack", "Substack", "https://substack.com/", "Substack", ("substack", "sub stack"), "social"),
    _S("discord", "Discord", "https://discord.com/app", "Discord", ("discord",), "social"),
    _S("whatsapp", "WhatsApp Web", "https://web.whatsapp.com/", "WhatsApp", ("whatsapp", "whats app", "what's app"),
       "social"),
    _S("telegram", "Telegram Web", "https://web.telegram.org/", "Telegram", ("telegram", "telegram web"), "social"),
    _S("slack", "Slack", "https://app.slack.com/", "Slack", ("slack",), "social"),
    _S("microsoft_teams", "Microsoft Teams", "https://teams.microsoft.com/", "Microsoft Teams",
       ("microsoft teams",), "social"),
    _S("google_meet", "Google Meet", "https://meet.google.com/", "Google Meet", ("google meet",), "social"),
    # Productivity.
    _S("google_sheets", "Google Sheets", "https://docs.google.com/spreadsheets/", "Google Sheets",
       ("google sheets", "google sheet"), "productivity"),
    _S("google_slides", "Google Slides", "https://docs.google.com/presentation/", "Google Slides",
       ("google slides",), "productivity"),
    _S("google_keep", "Google Keep", "https://keep.google.com/", "Google Keep", ("google keep",), "productivity"),
    _S("google_photos", "Google Photos", "https://photos.google.com/", "Google Photos", ("google photos",),
       "productivity"),
    _S("notion", "Notion", "https://www.notion.so/", "Notion", ("notion",), "productivity"),
    _S("trello", "Trello", "https://trello.com/", "Trello", ("trello",), "productivity"),
    _S("dropbox", "Dropbox", "https://www.dropbox.com/", "Dropbox", ("dropbox", "drop box"), "productivity"),
    _S("onedrive", "OneDrive", "https://onedrive.live.com/", "OneDrive", ("onedrive", "one drive"), "productivity"),
    _S("outlook", "Outlook", "https://outlook.live.com/", "Outlook", ("outlook", "outlook mail"), "productivity"),
    _S("proton_mail", "Proton Mail", "https://mail.proton.me/", "Proton", ("proton mail",), "productivity"),
    _S("figma", "Figma", "https://www.figma.com/", "Figma", ("figma",), "productivity"),
    _S("excalidraw", "Excalidraw", "https://excalidraw.com/", "Excalidraw", ("excalidraw", "excali draw"),
       "productivity"),
    _S("draw_io", "draw.io", "https://app.diagrams.net/", "draw.io", ("draw i o", "draw dot io", "diagrams net"),
       "productivity"),
    _S("speedtest", "Speedtest", "https://www.speedtest.net/", "Speedtest",
       ("speedtest", "speed test", "internet speed test"), "productivity"),
    # Maps, weather and travel.
    _S("openstreetmap", "OpenStreetMap", "https://www.openstreetmap.org/", "OpenStreetMap",
       ("open street map", "openstreetmap", "open street maps"), "maps",
       "https://www.openstreetmap.org/search?query={q}"),
    _S("google_earth", "Google Earth", "https://earth.google.com/web/", "Google Earth", ("google earth",), "maps"),
    _S("google_flights", "Google Flights", "https://www.google.com/travel/flights", "Google Flights",
       ("google flights",), "maps"),
    _S("weather_channel", "The Weather Channel", "https://weather.com/", "Weather Channel",
       ("weather channel", "the weather channel", "weather dot com"), "maps"),
    _S("accuweather", "AccuWeather", "https://www.accuweather.com/", "AccuWeather", ("accuweather", "accu weather"),
       "maps"),
    _S("windy", "Windy", "https://www.windy.com/", "Windy", ("windy dot com", "windy map"), "maps"),
    _S("flightradar", "Flightradar24", "https://www.flightradar24.com/", "Flightradar24",
       ("flight radar", "flightradar", "flight radar twenty four"), "maps"),
    _S("booking", "Booking.com", "https://www.booking.com/", "Booking.com", ("booking dot com", "booking"), "maps"),
    _S("airbnb", "Airbnb", "https://www.airbnb.com/", "Airbnb", ("airbnb", "air b and b", "air bnb"), "maps"),
    _S("tripadvisor", "Tripadvisor", "https://www.tripadvisor.com/", "Tripadvisor",
       ("tripadvisor", "trip advisor"), "maps"),
    # Last: the plain "Google" token is in every Google product's title.
    _S("google", "Google", "https://www.google.com/", "Google", ("google", "google search", "google dot com"),
       "search", "https://www.google.com/search?q={q}", "{q} - Google Search"),
)
BY_KEY = {site.key: site for site in CATALOG}
_BY_ALIAS = {alias: site for site in CATALOG for alias in site.aliases}
_WORDS = re.compile(r"[a-z0-9]+(?: [a-z0-9]+)*")
MAX_QUERY_WORDS = 10


def hosts() -> frozenset[str]:
    """Every host the catalog opens: each site's address and its own search address."""
    found = {urllib.parse.urlparse(site.url).hostname or "" for site in CATALOG}
    found |= {urllib.parse.urlparse(site.search).hostname or "" for site in CATALOG if site.search.startswith("https://")}
    return frozenset(found - {""})


def site_named(spoken: str) -> WebSite | None:
    return _BY_ALIAS.get(" ".join(spoken.split()))


def _domain(site: WebSite) -> str:
    host = urllib.parse.urlparse(site.url).hostname or ""
    return host[4:] if host.startswith("www.") else host


def search_target(key: str, query: str) -> tuple[str, str, str, tuple[str, str] | None] | None:
    """The search address, the label said back, the title the search page shows, and what "open the first
    result" reads afterwards (a DuckDuckGo search) or None; None when the site has no search or the words are not
    plain words."""
    site = BY_KEY.get(key)
    if site is None or not site.search or not _WORDS.fullmatch(query) or len(query.split()) > MAX_QUERY_WORDS:
        return None
    label = f"Search of {site.label} for {query}"
    if site.search == SITE:
        limited = f"site:{_domain(site)} {query}"
        url = "https://duckduckgo.com/?" + urllib.parse.urlencode({"q": limited})
        return url, label, f"{limited} at DuckDuckGo", ("web", limited)
    # Words in a query string are form-encoded ("+"); words in a path are percent-encoded.
    in_query = "?" in site.search.split("{q}", 1)[0]
    quoted = urllib.parse.quote_plus(query) if in_query else urllib.parse.quote(query, safe="")
    url = site.search.replace("{q}", quoted)
    token = (site.search_token or site.title_token).replace("{q}", query)
    last = ("web", query) if urllib.parse.urlparse(url).hostname == "duckduckgo.com" else None
    return url, label, token, last


_SEARCH = re.compile(r"^(?:please\s+)?search\s+(?:the\s+)?(?P<site>[a-z0-9' ]+?)(?:\s+for(?:\s+(?P<query>.+))?)?$")


def search_match(phrase: str) -> Match:
    """("search_web_site", arguments) for "search <catalog site> for <words>", a refusal for words that cannot
    go into an address, None for every other phrase ("search reddit" alone still searches the project in view,
    voice_os.sites.named_page_search)."""
    found = _SEARCH.match(phrase)
    if found is None or found.group("query") is None and not phrase.rstrip().endswith(" for"):
        return None
    site = site_named(found.group("site"))
    if site is None:
        return None
    if not site.search:
        return f"I cannot search {site.label} by voice. Say open {site.aliases[0]}."
    query = (found.group("query") or "").strip(" ?.!")
    if not query:
        return f"Say what to search {site.label} for: search {site.aliases[0]} for, then the words."
    if not _WORDS.fullmatch(query):
        return f"Say only plain words to search {site.label} for."
    if len(query.split()) > MAX_QUERY_WORDS:
        return f"Say at most {MAX_QUERY_WORDS} words to search {site.label} for."
    return SEARCH_WEB_SITE, {"site": site.key, "query": query}


def _robot(title: str) -> bool:
    # Walmart and others title their check "Robot or human?"; pagecontrol.robot_check knows the common ones.
    return robot_check(title) or re.match(r"robot or human", page_name(title), re.IGNORECASE) is not None


def _active_title(ctx: Any) -> str:
    active = ctx.desktop.active_window()
    return "" if active is None else str(active.title or "")


def run_search_web_site(arguments: dict[str, str], ctx: Any) -> str:
    from voice_os.sites import open_https

    site = BY_KEY[arguments["site"]]
    target = search_target(site.key, arguments["query"])
    if target is None:
        return f"Say plain words to search {site.label} for."
    url, label, token, last = target
    said = open_https(url, label, token, ctx.desktop, ctx.cancel, dry_run=ctx.dry_run, spawn=ctx.spawn, reuse=False,
                      proc=getattr(ctx, "proc", None))
    query = arguments["query"]
    if said == f"{label} is open." and _robot(_active_title(ctx)):
        return f"{site.label} shows a robot check, which I do not answer."
    if said == f"{label} is open.":
        if last is not None:
            # "open the second result" then reads this search from the page Firefox shows (voice_os.pagecontrol).
            ctx.notes["last_search"] = last
        return f"Searching {site.label} for {query}."
    if said == f"{label} would be opened.":
        return f"I would search {site.label} for {query}."
    if _robot(_active_title(ctx)):
        return f"{site.label} shows a robot check, which I do not answer."
    return said


def verify_search_web_site(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    target = search_target(arguments.get("site", ""), arguments.get("query", ""))
    if target is None or not said.startswith("Searching "):
        return False, said
    title = _active_title(ctx)
    return target[2].casefold() in title.casefold() and not _robot(title), title


def _query_ok(arguments: dict[str, str]) -> bool:
    return set(arguments) == {"site", "query"} and search_target(arguments["site"], arguments["query"]) is not None


def _search_goal(arguments: dict[str, str]) -> str:
    site = BY_KEY.get(arguments.get("site", ""))
    return f"Search {site.label if site else 'the site'} for {arguments.get('query', '')}."


def match(phrase: str) -> Match:
    return search_match(phrase)


# The sites heard best by the small speech model, each by its first name; the others are heard by the free pass.
# Every grammar phrase pulls short commands toward its words, so the list stays short.
_GRAMMAR_OPEN = ("reddit", "stack overflow", "amazon", "netflix", "spotify", "linkedin", "facebook", "instagram",
                 "google scholar", "google translate", "google news", "hacker news", "twitter", "discord", "slack",
                 "notion", "dropbox", "outlook", "coursera", "khan academy", "perplexity", "gemini")
_GRAMMAR_SEARCH = ("reddit", "stack overflow", "amazon", "google scholar")


def phrases() -> tuple[str, ...]:
    return (*(f"open {name}" for name in _GRAMMAR_OPEN), *(f"search {name} for" for name in _GRAMMAR_SEARCH))


SEARCH_WEB_SITE = "search_web_site"
PACK = Pack(
    name="websites",
    capabilities=(
        PackCapability(
            name=SEARCH_WEB_SITE,
            tier=1,
            arguments=frozenset({"site", "query"}),
            run=run_search_web_site,
            verify=verify_search_web_site,
            valid=_query_ok,
            goal=_search_goal,
            timeout_s=30.0,
            idempotent=False,
            verify_level="effect",
            method="subprocess",
            target_kind="site",
            expects="A search of the site for {query} is in front.",
            retry_limit=0,
            effects=frozenset({"network", "pointer", "spawn"}),
            category="search-information", rollback="page_control", reversible="yes",
        ),
    ),
    match=match,
    phrases=phrases,
    commands=("open <website by name> (reddit, stack overflow, amazon, google scholar, hacker news, linkedin, "
              "netflix, spotify, and about 160 more) | "
              "search <site> for <words> (reddit, stack overflow, amazon, google scholar, pypi, coursera)"),
)
