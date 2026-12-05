from dataclasses import dataclass, field


@dataclass
class Job:
    id: str                       # stable ID, used for deduplication
    title: str
    url: str
    company: str = ""
    source: str = ""
    location: str = ""
    remote: bool | None = None    # None = not stated
    salary: str = ""
    skills: list[str] = field(default_factory=list)
    experience: str = ""
    years: int | None = None      # years of experience declared by the site
    level: str = ""               # seniority declared by the site, if any
    description: str = ""
    matched: list[str] = field(default_factory=list)
    canton: str = ""              # "TI" etc., when the site declares it
    workload: tuple[int, int] | None = None   # percentage (min, max)
    contract: str = ""
    part_time: bool = False       # declared by the site, percentage unknown
    languages: dict[str, str] = field(default_factory=dict)  # code -> level, as declared
