"""Research sites by name, and searching one of them: "open nvidia blog", "search deep mind for robot learning".

The sites are fixed here, like every page Voice OS opens (voice_os.sites): AI labs and their blogs, research
groups at universities, and paper sites. A spoken name only picks one of them; the address never comes from
speech. "search <site> for <words>" opens a DuckDuckGo search limited to that site's domain
(``site:nvidia.com isaac sim``) in Firefox, so "open the second result", "summarize this page" and "save the
summary to a text file" work on it as on any web search (voice_os.pagecontrol, voice_os.codehelp). Only the
words spoken go to DuckDuckGo, from the browser, as when the person searches themselves.
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Source:
    key: str
    label: str
    url: str
    # A word or words of the page title in Firefox, checked after the page opens.
    title_token: str
    # Spoken names, all in the small speech model's vocabulary. The first one is said back and goes in the grammar.
    aliases: tuple[str, ...]
    # The domain a "search <site> for …" is limited to.
    domain: str


SOURCES: tuple[Source, ...] = (
    Source("nvidia_blog", "NVIDIA Blog", "https://blogs.nvidia.com/", "NVIDIA Blog",
           ("nvidia blog", "nvidia", "the nvidia blog"), "nvidia.com"),
    Source("nvidia_developer", "NVIDIA Technical Blog", "https://developer.nvidia.com/blog/", "NVIDIA Technical Blog",
           ("nvidia developer blog", "nvidia technical blog", "nvidia developer"), "developer.nvidia.com"),
    Source("nvidia_research", "NVIDIA Research", "https://research.nvidia.com/", "Research at NVIDIA",
           ("nvidia research",), "research.nvidia.com"),
    Source("deepmind", "Google DeepMind", "https://deepmind.google/", "DeepMind",
           ("deep mind", "google deep mind"), "deepmind.google"),
    Source("google_research", "Google Research", "https://research.google/blog/", "Google Research",
           ("google research", "google research blog", "google ai"), "research.google"),
    Source("apple_ml", "Apple Machine Learning Research", "https://machinelearning.apple.com/",
           "Machine Learning Research", ("apple machine learning", "apple research", "apple ai"),
           "machinelearning.apple.com"),
    Source("amazon_science", "Amazon Science", "https://www.amazon.science/", "Amazon Science",
           ("amazon science", "amazon research", "amazon ai"), "amazon.science"),
    Source("meta_ai", "AI at Meta", "https://ai.meta.com/blog/", "AI at Meta",
           ("meta ai", "meta research", "meta ai blog"), "ai.meta.com"),
    Source("microsoft_research", "Microsoft Research", "https://www.microsoft.com/en-us/research/blog/",
           "Microsoft Research", ("microsoft research", "microsoft research blog", "microsoft ai"), "microsoft.com"),
    Source("openai", "OpenAI", "https://openai.com/news/", "OpenAI", ("open ai", "open ai news"), "openai.com"),
    Source("anthropic", "Anthropic", "https://www.anthropic.com/news", "Anthropic",
           ("anthropic", "anthropic news", "anthropic research"), "anthropic.com"),
    Source("huggingface", "Hugging Face papers", "https://huggingface.co/papers", "Hugging Face",
           ("hugging face", "hugging face papers"), "huggingface.co"),
    Source("arxiv", "arXiv", "https://arxiv.org/", "arXiv", ("archive", "arc x", "archive papers"), "arxiv.org"),
    Source("mit_news", "MIT News", "https://news.mit.edu/topic/artificial-intelligence2", "MIT News",
           ("m i t news", "m i t"), "news.mit.edu"),
    Source("mit_csail", "MIT CSAIL", "https://www.csail.mit.edu/news", "CSAIL",
           ("m i t computer science lab", "m i t ai lab"), "csail.mit.edu"),
    Source("stanford_hai", "Stanford HAI", "https://hai.stanford.edu/news", "Stanford HAI",
           ("stanford ai", "stanford human centered ai"), "hai.stanford.edu"),
    Source("berkeley_ai", "Berkeley AI Research", "https://bair.berkeley.edu/blog/", "Berkeley Artificial Intelligence",
           ("berkeley ai research", "berkeley ai", "berkeley ai blog"), "bair.berkeley.edu"),
    Source("cmu_robotics", "CMU Robotics Institute", "https://www.ri.cmu.edu/", "Robotics Institute",
           ("carnegie mellon robotics", "robotics institute"), "ri.cmu.edu"),
    Source("harvard_seas", "Harvard SEAS", "https://seas.harvard.edu/news", "Harvard John A. Paulson",
           ("harvard engineering", "harvard seas"), "seas.harvard.edu"),
    Source("nature_mi", "Nature Machine Intelligence", "https://www.nature.com/natmachintell/",
           "Nature Machine Intelligence", ("nature machine intelligence",), "nature.com"),
)
BY_KEY = {source.key: source for source in SOURCES}
_BY_ALIAS = {alias: source for source in SOURCES for alias in source.aliases}
_SEARCH = re.compile(r"^(?:please\s+)?search\s+(?:the\s+)?(?P<site>[a-z ]+?)\s+for\s+(?P<query>.+)$")
_WORDS = re.compile(r"[a-z0-9]+(?: [a-z0-9]+)*")
MAX_QUERY_WORDS = 10


def source_named(spoken: str) -> Source | None:
    return _BY_ALIAS.get(" ".join(spoken.split()))


def search_match(norm: str) -> tuple[str, str] | None:
    """(source key, query) for "search <research site> for <words>"; None for any other phrase."""
    found = _SEARCH.match(" ".join(norm.split()))
    if found is None:
        return None
    source = source_named(found.group("site"))
    query = found.group("query").strip(" ?.!")
    if source is None or not _WORDS.fullmatch(query) or len(query.split()) > MAX_QUERY_WORDS:
        return None
    return source.key, query


def search_target(key: str, query: str) -> tuple[str, str, str] | None:
    """The DuckDuckGo address limited to the site, the label said back, and the title Firefox shows for it."""
    source = BY_KEY.get(key)
    if source is None or not _WORDS.fullmatch(query) or len(query.split()) > MAX_QUERY_WORDS:
        return None
    limited = f"site:{source.domain} {query}"
    url = "https://duckduckgo.com/?" + urllib.parse.urlencode({"q": limited})
    return url, f"Search of {source.label} for {query}", f"{limited} at DuckDuckGo"


def run_search_research(arguments: dict[str, str], ctx: Any) -> str:
    from voice_os.sites import open_https

    key, query = arguments["site"], arguments["query"]
    target = search_target(key, query)
    if target is None:
        return "Say a research site and the words to search for."
    url, label, token = target
    said = open_https(url, label, token, ctx.desktop, ctx.cancel, dry_run=ctx.dry_run, spawn=ctx.spawn, reuse=False)
    label_said = BY_KEY[key].label
    if said == f"{label} is open.":
        # What "open the second result" means now: a web search, read from the page Firefox shows.
        ctx.notes["last_search"] = ("web", f"site:{BY_KEY[key].domain} {query}")
        return f"Searching {label_said} for {query}."
    if said == f"{label} would be opened.":
        return f"I would search {label_said} for {query}."
    return said


def verify_search_research(arguments: dict[str, str], ctx: Any, said: str) -> tuple[bool, str]:
    target = search_target(arguments["site"], arguments["query"])
    if target is None or not said.startswith("Searching "):
        return False, said
    active = ctx.desktop.active_window()
    title = "" if active is None else (active.title or "")
    return target[2].casefold() in title.casefold(), title
