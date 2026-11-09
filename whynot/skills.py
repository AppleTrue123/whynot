"""Controlled skill vocabulary and matching.

Each canonical skill has a list of aliases. The first alias is the canonical
spelling. Matching is deterministic regex matching with boundaries that
understand characters like + # . so that "C" doesn't match "C++" and "Java"
doesn't match "JavaScript".
"""

from __future__ import annotations

import re
from functools import lru_cache

SKILLS: dict[str, list[str]] = {
    # Programming languages
    "Python": ["Python"],
    "Java": ["Java"],
    "JavaScript": ["JavaScript", "JS", "ECMAScript"],
    "TypeScript": ["TypeScript", "TS"],
    "C": ["C"],
    "C++": ["C++", "CPP"],
    "C#": ["C#", "CSharp", "C Sharp"],
    "Go": ["Go", "Golang"],
    "R": ["R"],
    "PHP": ["PHP"],
    "Ruby": ["Ruby"],
    "Kotlin": ["Kotlin"],
    "Swift": ["Swift"],
    "Rust": ["Rust"],
    "Dart": ["Dart"],
    "Scala": ["Scala"],
    "MATLAB": ["MATLAB"],
    # Databases
    "SQL": ["SQL"],
    "MySQL": ["MySQL"],
    "PostgreSQL": ["PostgreSQL", "Postgres"],
    "MongoDB": ["MongoDB", "Mongo"],
    "SQLite": ["SQLite"],
    "SQL Server": ["SQL Server", "MSSQL", "MS SQL"],
    "Oracle Database": ["Oracle Database", "Oracle DB", "PL/SQL"],
    "NoSQL": ["NoSQL"],
    "Redis": ["Redis"],
    "Firebase": ["Firebase"],
    # Web
    "HTML": ["HTML", "HTML5"],
    "CSS": ["CSS", "CSS3"],
    "React": ["React", "ReactJS", "React.js"],
    "Angular": ["Angular", "AngularJS"],
    "Vue": ["Vue", "Vue.js", "VueJS"],
    "Node.js": ["Node.js", "NodeJS"],
    "Express": ["Express.js", "ExpressJS"],
    "Next.js": ["Next.js", "NextJS"],
    "Django": ["Django"],
    "Flask": ["Flask"],
    "FastAPI": ["FastAPI"],
    "Spring Boot": ["Spring Boot", "SpringBoot", "Spring Framework"],
    ".NET": [".NET", "dotnet", "ASP.NET"],
    "Laravel": ["Laravel"],
    "Tailwind CSS": ["Tailwind CSS", "Tailwind", "TailwindCSS"],
    "Bootstrap": ["Bootstrap"],
    "REST API": ["REST API", "REST APIs", "RESTful", "REST"],
    "GraphQL": ["GraphQL"],
    # Mobile
    "Flutter": ["Flutter"],
    "React Native": ["React Native"],
    "Android": ["Android"],
    "iOS": ["iOS"],
    # DevOps and cloud
    "Git": ["Git"],
    "GitHub": ["GitHub"],
    "Docker": ["Docker", "Dockers"],
    "Ansible": ["Ansible"],
    "Elasticsearch": ["Elasticsearch", "Elastic Search"],
    "Kubernetes": ["Kubernetes", "K8s"],
    "AWS": ["AWS", "Amazon Web Services"],
    "Azure": ["Azure", "Microsoft Azure"],
    "GCP": ["GCP", "Google Cloud", "Google Cloud Platform"],
    "Linux": ["Linux"],
    "CI/CD": ["CI/CD", "CICD", "Continuous Integration"],
    "Jenkins": ["Jenkins"],
    "Terraform": ["Terraform"],
    "Microservices": ["Microservices", "Microservice"],
    # Data and AI
    "Machine Learning": ["Machine Learning", "ML"],
    "Deep Learning": ["Deep Learning"],
    "TensorFlow": ["TensorFlow"],
    "PyTorch": ["PyTorch"],
    "scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
    "Pandas": ["Pandas"],
    "NumPy": ["NumPy"],
    "NLP": ["NLP", "Natural Language Processing"],
    "Computer Vision": ["Computer Vision"],
    "Data Analysis": ["Data Analysis", "Data Analytics"],
    "Data Visualization": ["Data Visualization", "Data Visualisation"],
    "Power BI": ["Power BI", "PowerBI"],
    "Tableau": ["Tableau"],
    "Excel": ["Excel", "Microsoft Excel", "MS Excel"],
    "Statistics": ["Statistics", "Statistical Analysis"],
    "ETL": ["ETL"],
    "Spark": ["Apache Spark", "Spark", "PySpark"],
    "Hadoop": ["Hadoop"],
    # Practices and tools
    "Agile": ["Agile"],
    "Scrum": ["Scrum"],
    "Jira": ["Jira"],
    "Unit Testing": ["Unit Testing", "Unit Tests", "Unit Test"],
    "Selenium": ["Selenium"],
    "Figma": ["Figma"],
    "UI/UX": ["UI/UX", "UX Design", "UI Design", "User Experience"],
    "OOP": ["OOP", "Object-Oriented Programming", "Object Oriented Programming",
            "Object-Oriented Design", "Object Oriented Design"],
    "Software Testing": ["Software Testing", "QA Testing"],
    "Data Structures": ["Data Structures", "DSA"],
    # Infrastructure and support
    "Networking": ["Networking", "TCP/IP"],
    "Cybersecurity": ["Cybersecurity", "Cyber Security", "Information Security"],
    "Windows Server": ["Windows Server"],
    "Active Directory": ["Active Directory"],
    "Troubleshooting": ["Troubleshooting"],
}

# Aliases that are ordinary English words or units in lower case, so they only
# match with this exact capitalisation ("ML" not "ml", "Swift" not "swift").
CASE_SENSITIVE = {"C", "R", "Go", "REST", "ML", "TS", "JS", "Swift", "Rust", "Excel",
                  "Spark", "Dart", "Flask", "Mongo", "Ruby", "Bootstrap"}

# Very short aliases that must also not be followed by - & or . so that
# "Go-getter", "R&D" and a middle initial like "John C. Tan" don't count.
NO_HYPHEN_AFTER = {"C", "R", "Go"}


def _alias_pattern(alias: str) -> re.Pattern[str]:
    body = re.escape(alias).replace(r"\ ", r"[\s\-]?") if " " in alias else re.escape(alias)
    after = r"(?![\w+#\-&.])" if alias in NO_HYPHEN_AFTER else r"(?![\w+#])"
    pattern = rf"(?<![\w+#.]){body}{after}"
    flags = 0 if alias in CASE_SENSITIVE else re.IGNORECASE
    return re.compile(pattern, flags)


@lru_cache(maxsize=1)
def _compiled() -> list[tuple[str, str, re.Pattern[str]]]:
    out = []
    for canonical, aliases in SKILLS.items():
        for alias in aliases:
            out.append((canonical, alias, _alias_pattern(alias)))
    return out


def find_skills(text: str) -> dict[str, list[str]]:
    """Return {canonical skill: [surface forms as written in the text]}.

    Surface forms keep the text's own spelling, in order of first appearance,
    without duplicates (case-insensitive).
    """
    found: dict[str, list[tuple[int, str]]] = {}
    for canonical, _alias, pattern in _compiled():
        for m in pattern.finditer(text):
            found.setdefault(canonical, []).append((m.start(), m.group(0)))
    result: dict[str, list[str]] = {}
    for canonical in sorted(found, key=lambda c: min(pos for pos, _ in found[c])):
        seen: set[str] = set()
        forms: list[str] = []
        for _pos, form in sorted(found[canonical]):
            key = re.sub(r"\s+", " ", form).lower()
            if key not in seen:
                seen.add(key)
                forms.append(re.sub(r"\s+", " ", form))
        result[canonical] = forms
    return result
