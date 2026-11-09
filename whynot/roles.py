"""Typical entry-level IT job ads, used when the applicant doesn't have the real ad.

They go through the same parser as a pasted ad, so the fallback rubric is as
inspectable as any other. Edit or add roles here; base them on real public
entry-level postings.
"""

ROLES: dict[str, str] = {
    "Junior Software Developer": """
Junior Software Developer

Requirements:
- Bachelor's degree in Computer Science, Software Engineering, Information Technology or related field
- Programming experience in Java, Python or JavaScript
- Understanding of OOP and Data Structures
- Familiar with SQL databases
- Experience with Git
- Fresh graduates are welcome to apply

Nice to have:
- Experience with REST APIs, React or Spring Boot
- Docker, unit testing, Agile/Scrum
""",
    "Junior Data Analyst": """
Junior Data Analyst

Requirements:
- Degree in Data Science, Statistics, Mathematics, Computer Science or related field
- Strong SQL and Excel skills
- Experience with Python (Pandas) or R
- Data visualization using Power BI or Tableau

Preferred:
- Knowledge of Statistics and Machine Learning basics
- Experience with ETL processes
- Fresh graduates are encouraged to apply
""",
    "Junior Web Developer": """
Junior Web Developer (Front-end)

Requirements:
- Diploma or Degree in Computer Science, Information Technology or related field
- Proficient in HTML, CSS and JavaScript
- Experience with React or Vue
- Familiar with Git and REST APIs

Bonus:
- TypeScript, Next.js, Tailwind CSS
- UI/UX awareness and Figma
- Fresh graduates welcome
""",
    "IT Support Executive": """
IT Support Executive

Requirements:
- Diploma or Degree in Information Technology, Computer Science or equivalent
- Knowledge of Networking (TCP/IP) and Troubleshooting
- Familiar with Windows Server and Active Directory
- Basic Linux knowledge

Preferred:
- Cybersecurity fundamentals
- Experience with Azure or AWS is a plus
- Fresh graduates may apply
""",
}
