"""A fictional company for the Theater: its name, city, product, office, the movie OS on its screens, and its roster.

Every name is drawn from invented word pools (coined syllables for companies and tools, invented given-name and
family-name pairs for people) by a seeded ``random.Random``, so the same seed gives the same company. No real company,
person, product or brand is named; tests/test_theater_episode.py checks the pools and the output against a list of
well-known brands. The product is the project being designed (its name and its own summary); the hardware and
operations around it are derived from words in the design (a voice project gets a microphone desk unit).
"""

from __future__ import annotations

import random
import re
from dataclasses import asdict, dataclass
from typing import Any

from voice_os.theater.design import Design

FIRST = ("Vel", "Cor", "Thal", "Mer", "Ash", "Brin", "Quel", "Sol", "Tor", "Ivo", "Lys", "Oren", "Cal", "Dun", "Hal",
         "Pell", "Rook", "Sev")
SECOND = ("mere", "wick", "vane", "holt", "rise", "ford", "line", "dell", "ora", "brook", "stead", "gate", "mark",
          "haven", "crest", "moor")
SUFFIX = ("Systems", "Works", "Labs", "Dynamics", "Instruments", "Industries", "Collective", "Engineering")
# (city, country, skyline style) in the United States and the other G7 countries; the United States weighted first.
CITIES = (("San Francisco", "United States", "hills"), ("Seattle", "United States", "harbor"),
          ("Austin", "United States", "river"), ("Boston", "United States", "harbor"),
          ("New York", "United States", "towers"), ("Pittsburgh", "United States", "bridges"),
          ("Denver", "United States", "mountains"), ("Toronto", "Canada", "towers"), ("Montreal", "Canada", "river"),
          ("London", "United Kingdom", "river"), ("Edinburgh", "United Kingdom", "hills"),
          ("Berlin", "Germany", "towers"), ("Munich", "Germany", "mountains"), ("Paris", "France", "river"),
          ("Lyon", "France", "hills"), ("Milan", "Italy", "towers"), ("Turin", "Italy", "mountains"),
          ("Tokyo", "Japan", "towers"), ("Osaka", "Japan", "harbor"))
GIVEN = ("Anouk", "Bastian", "Calla", "Dario", "Elin", "Farid", "Greta", "Hollis", "Ines", "Joaquin", "Kaia",
         "Lorcan", "Mireille", "Nadim", "Odile", "Pavel", "Quinn", "Rosalind", "Soren", "Talia", "Umar", "Vesna",
         "Wilhelmina", "Yusuf", "Zora", "Amaru", "Beatrix", "Cosimo", "Delphine", "Emeka", "Freya", "Hiroko")
FAMILY = ("Ashdown", "Brightwater", "Castellane", "Dunmore", "Everleigh", "Fairhollow", "Greystone", "Hartwell",
          "Ivesdale", "Kensal", "Larkspur", "Merriweather", "Northcote", "Penhallow", "Quillon", "Ravensworth",
          "Stoneleigh", "Thistlewood", "Underhill", "Vallance", "Whitlock", "Okonedo", "Takemura", "Lindqvist")
CODING_NAMES = ("Sable", "Tessel", "Corvid", "Fathom", "Kestrel-9", "Lathe")
GENERAL_NAMES = ("Orrin", "Halden", "Wynne", "Marlow", "Ostrel", "Pemberly")
STAFF_ROLES = (("product", "Product manager"), ("design", "Designer"), ("qa", "Quality engineer"),
               ("sre", "Site reliability engineer"), ("hardware", "Hardware engineer"), ("security", "Security engineer"))
OS_NAMES = ("Atrium", "Solstice", "Harborline", "Lanternfield", "Quietdeck", "Clearpane")
TRACKERS = ("Ledger", "Tally", "Docket", "Runbook")
CHAT_NAMES = ("Crew", "Commons", "Huddle", "Relay")
COLORS = ("#7cc4ff", "#ffb86b", "#a8e6a1", "#f49ac2", "#c3a6ff", "#ffd66b", "#6be0d0", "#ff8f8f")
HARDWARE = ((re.compile(r"voice|speech|listen|micro|stt|audio|sound"), "far-field microphone desk unit"),
            (re.compile(r"camera|vision|image|video|screen"), "camera and display module"),
            (re.compile(r"robot|motor|sensor|drive|control"), "sensor and actuator controller"),
            (re.compile(r"web|server|api|http|cloud"), "on-premises edge appliance"))


@dataclass(frozen=True)
class Person:
    id: str
    name: str
    kind: str  # coding, general or staff
    role: str
    title: str
    initials: str
    color: str


@dataclass(frozen=True)
class Office:
    city: str
    country: str
    skyline: str
    floor: int
    desk: str
    chair: str
    lamp: str
    mug: str
    plant: str


@dataclass(frozen=True)
class Company:
    name: str
    slug: str
    tagline: str
    founded: int
    product: str
    product_summary: str
    hardware: str
    os_name: str
    tracker: str
    chat: str
    domain: str
    office: Office
    roster: tuple[Person, ...]

    def person(self, person_id: str) -> Person:
        return next(person for person in self.roster if person.id == person_id)

    def to_json(self) -> dict[str, Any]:
        data = asdict(self)
        data["roster"] = [asdict(person) for person in self.roster]
        return data


def _coined(rng: random.Random) -> str:
    return rng.choice(FIRST) + rng.choice(SECOND)


def _person(rng: random.Random, used: set[str], person_id: str, kind: str, role: str, title: str,
            name: str | None = None) -> Person:
    while name is None or name in used:
        name = f"{rng.choice(GIVEN)} {rng.choice(FAMILY)}"
    used.add(name)
    initials = "".join(part[0] for part in name.replace("-", " ").split()[:2]).upper()
    return Person(person_id, name, kind, role, title, initials, COLORS[len(used) % len(COLORS)])


def _summary(design: Design) -> str:
    entry = next((component for component in design.components if component.kind == "app" and component.summary), None)
    largest = max((component for component in design.components if component.summary), key=lambda c: c.lines,
                  default=None)
    chosen = entry or largest
    return chosen.summary if chosen else f"{design.name}, built from {len(design.components)} components."


def hardware_for(design: Design) -> str:
    words = " ".join([design.name, *(component.name for component in design.components),
                      *(component.summary for component in design.components)]).lower()
    return next((product for pattern, product in HARDWARE if pattern.search(words)), "companion device")


def make_company(design: Design, rng: random.Random) -> Company:
    """The company that builds ``design``'s project, with a roster: a coding agent, a general agent and six staff
    agents (product, design, QA, site reliability, hardware, security)."""
    name = f"{_coined(rng)} {rng.choice(SUFFIX)}"
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    city, country, skyline = rng.choice(CITIES[:7] * 2 + CITIES[7:])
    used: set[str] = set()
    roster = [
        _person(rng, used, "coding", "coding", "coding agent", "Coding agent", rng.choice(CODING_NAMES)),
        _person(rng, used, "general", "general", "general agent", "General agent", rng.choice(GENERAL_NAMES)),
    ]
    roster += [_person(rng, used, role, "staff", f"{role} agent", title)
               for role, title in STAFF_ROLES]
    office = Office(city=city, country=country, skyline=skyline, floor=rng.randint(6, 31),
                    desk=rng.choice(("walnut", "white oak", "ash", "smoked oak")),
                    chair=rng.choice(("graphite mesh", "charcoal wool", "slate leather")),
                    lamp=rng.choice(("brass arm", "matte black arm", "white arc")),
                    mug=rng.choice(("speckled stone", "matte blue", "cream enamel", "terracotta")),
                    plant=rng.choice(("snake plant", "fiddle-leaf fig", "pothos", "olive tree")))
    product = design.name
    return Company(
        name=name, slug=slug,
        tagline=rng.choice(("Quiet tools for loud problems.", "Built to be trusted.", "Engineering that lasts.",
                            "From the desk to the field.")),
        founded=rng.randint(2019, 2025), product=product, product_summary=_summary(design),
        hardware=hardware_for(design), os_name=rng.choice(OS_NAMES), tracker=rng.choice(TRACKERS),
        chat=rng.choice(CHAT_NAMES), domain=f"{slug}.internal", office=office, roster=tuple(roster))


def persona_of(company: Company, kind: str, rng: random.Random) -> Person:
    """The agent at the desk: the coding agent, the general agent, or one staff agent chosen by the seed."""
    if kind in ("coding", "general"):
        return company.person(kind)
    staff = [person for person in company.roster if person.kind == "staff"]
    return rng.choice(staff)
