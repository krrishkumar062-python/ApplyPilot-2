"""Offline, explainable job matching and application preparation."""
import re
import math
import semantic
from functools import lru_cache
from collections import Counter
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

SKILLS = {
    "Python": ("python",), "SQL": ("sql", "mysql", "postgresql", "sqlite"),
    "Machine Learning": ("machine learning", "ml"), "Deep Learning": ("deep learning",),
    "NLP": ("nlp", "natural language processing"), "Computer Vision": ("computer vision", "opencv"),
    "Pandas": ("pandas",), "NumPy": ("numpy",), "scikit-learn": ("scikit-learn", "sklearn", "scikit learn"),
    "TensorFlow": ("tensorflow", "keras"), "PyTorch": ("pytorch",),
    "Git": ("git", "github"), "Java": ("java",), "JavaScript": ("javascript", "js"),
    "HTML": ("html", "html5"), "CSS": ("css", "css3"), "React": ("react", "react.js"),
    "C++": ("c++", "cpp"), "C": ("c programming",),
    "Flask": ("flask",), "FastAPI": ("fastapi",), "Django": ("django",),
    "REST APIs": ("rest api", "rest apis", "restful"), "Docker": ("docker",),
    "AWS": ("aws", "amazon web services"), "Azure": ("azure",), "GCP": ("gcp", "google cloud"),
    "Excel": ("excel",), "Power BI": ("power bi",), "Tableau": ("tableau",),
    "Statistics": ("statistics", "statistical analysis"), "Data Analysis": ("data analysis", "data analytics"),
    "DSA": ("data structures", "algorithms", "dsa"), "Linux": ("linux",),
    "LLMs": ("llm", "llms", "large language model", "large language models"),
    "Generative AI": ("generative ai", "genai"), "RAG": ("rag", "retrieval augmented generation"),
    "LangChain": ("langchain",), "Selenium": ("selenium",), "Playwright": ("playwright",),
    "Testing": ("unit testing", "pytest", "unittest"), "Communication": ("communication",),
}
STOP = set("a an and are as at be by for from has have in into is it of on or our that the their this to with you your we will can about work role position job team candidate looking using use experience skills skill required requirements internship intern".split())

DEFAULT_PROFILE = {
    "name": "", "email": "", "education": "", "skills": "",
    "roles": "AI/ML Intern, Python Developer Intern, Data Analyst Intern",
    "location": "India, Remote", "type": "Any", "availability": "",
    "projects": "", "experience": "", "resume": "", "threshold": 65,
}

DEMO_PROFILE = {
    "name": "Demo Student", "email": "", "education": "B.Tech, AI and Machine Learning (student)",
    "skills": "Python, SQL, Pandas, NumPy, scikit-learn, Machine Learning, Git",
    "roles": "AI/ML Intern, Data Analyst Intern, Python Developer Intern",
    "location": "India, Remote, Bhopal", "type": "Any", "availability": "Available for a 3-month internship",
    "experience": "", "projects": "Built a sample classifier with scikit-learn.\nCreated a Python task tracker with SQLite.",
    "resume": "Student projects in Python, machine learning, data analysis and SQL. Familiar with Git and Pandas.",
    "threshold": 65,
}

STATUSES = ("Saved", "Prepared", "Applied", "Interview", "Offer", "Rejected", "Skipped")


def split_list(s):
    return [p.strip() for p in re.split(r"[,;\n]+", s or "") if p.strip()]


def phrase_present(phrase, text):
    return bool(re.search(r"(?<![\w])" + re.escape(phrase.casefold()) + r"(?![\w])", text.casefold()))


def extracted_skills(text, extras=()):
    result = set()
    for name, aliases in SKILLS.items():
        if any(phrase_present(alias, text) for alias in aliases):
            result.add(name)
    for skill in extras:
        if not any(phrase_present(alias, skill) for aliases in SKILLS.values() for alias in aliases):
            if phrase_present(skill, text):
                result.add(skill)
    return result


def tokens(text):
    return [w for w in re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]*", text.casefold()) if w not in STOP and len(w) > 1]


def cosine(a, b):
    x, y = Counter(tokens(a)), Counter(tokens(b))
    den = math.sqrt(sum(v*v for v in x.values()) * sum(v*v for v in y.values()))
    return sum(v * y[k] for k, v in x.items()) / den if den else 0.0


@lru_cache(maxsize=12)
def evidence_skills(evidence,skills):
    return extracted_skills(evidence,split_list(skills))


def match(profile, job):
    evidence = " ".join(profile.get(k, "") for k in ("skills", "resume", "projects", "experience"))
    description = job["title"] + " " + job["description"]
    known = evidence_skills(evidence,profile.get("skills",""))
    requested = extracted_skills(description, split_list(profile.get("skills", "")))
    found = sorted(known & requested, key=str.casefold)
    missing = sorted(requested - known, key=str.casefold)
    coverage = len(found) / len(requested) if requested else 0.0
    roles = split_list(profile.get("roles", ""))
    role = max((len(set(tokens(r)) & set(tokens(job["title"]))) / max(1, len(set(tokens(r)))) for r in roles), default=0)
    options = split_list(profile.get("location", ""))
    location = 1.0 if not options or any(phrase_present(p, job.get("location", "")) for p in options) else 0.0
    jobtype = job.get("type", "Any")
    preferred = profile.get("type", "Any")
    type_match = preferred == "Any" or jobtype == preferred
    similarity = semantic.similarity(evidence, description)
    themes = semantic.shared(evidence, description)
    score = round(55 * coverage + 15 * role + 20 * similarity + 5 * location + 5 * int(type_match))
    # Strong explicit mismatch caps recommendations.
    warnings = []
    if not type_match:
        warnings.append("Employment type differs from your preference.")
        score = min(score, 49)
    if not location and options:
        warnings.append("Location does not clearly match your preferences.")
    if not requested:
        warnings.append("No recognizable skill requirements; check the full description.")
        score = min(score, 49)
    if not evidence.strip():
        warnings.append("Add your own verified skills, projects or résumé first.")
        score = 0
    if len(job["description"].strip()) < 40:
        warnings.append("Description too short for reliable matching.")
        score = min(score, 49)
    if re.search(r"\b(?:senior|lead|principal|manager)\b", job["title"], re.I) or re.search(r"\b(?:[3-9]|[1-9][0-9])\+?\s+years?\s+(?:of\s+)?(?:professional\s+)?experience", job["description"], re.I):
        warnings.append("Potential seniority mismatch. Verify experience requirements.")
        score = min(score, 49)
    return {"score": score, "matched": found, "missing": missing, "warnings": warnings,
            "themes": themes, "components": {"skills": round(coverage*55, 1), "role": round(role*15, 1),
                           "semantic": round(similarity*20, 1), "location": round(location*5, 1),
                           "type": 5 if type_match else 0}}


def select_evidence(profile, job):
    """Rank the applicant's confirmed statements by relevance, never the vacancy's claims."""
    target = job["title"]+" "+job["description"]
    candidates = []
    for field in ("projects", "experience"):
        for line in profile.get(field, "").splitlines():
            line = line.strip(" •-")
            if 10 <= len(line) <= 550 and not re.search(r"@|https?://", line):
                score = .62*semantic.similarity(line, target) + .38*cosine(line, target)
                if score > .055:
                    candidates.append((score, line))
    return list(dict.fromkeys(text for _,text in sorted(candidates,reverse=True)))[:2]


def draft(profile, job, result, style="standard"):
    if style not in ("standard","short","project"):
        raise ValueError("Choose a letter style.")
    name = profile.get("name","").strip() or "[Your name]"
    company, title = job["company"], job["title"]
    evidence = select_evidence(profile, job)
    topics = result.get("themes", [])
    skills = result["matched"][:5]
    intro = f"I’m applying for the {title} position at {company}."
    if topics:
        intro += " I’m particularly interested in the opportunity to work on " + " and ".join(topics[:2]) + "."
    if profile.get("education") and style != "short":
        intro += " My academic background is in " + profile["education"].rstrip(".") + "."
    body = []
    if skills:
        skill_text = ", ".join(skills[:-1]) + " and " + skills[-1] if len(skills)>1 else skills[0]
        body.append(f"I would bring my skills in {skill_text} to the team.")
    if evidence:
        sentences = []
        for item in evidence[:2 if style=="project" else 1]:
            if re.match(r"^(built|created|developed|implemented|trained|analysed|analyzed|designed|tested|wrote|managed|led|worked|cleaned|deployed|automated|used|improved|maintained|prepared|assisted|supported|collaborated)\b",item,re.I):
                item = "I " + item[0].lower() + item[1:]
            elif not item.lower().startswith(("i ", "my ", "we ")):
                item = "One example from my background is “" + item.rstrip(".") + "”"
            sentences.append(item.rstrip(".")+".")
        body.insert(0 if style=="project" else len(body)," ".join(sentences))
    if profile.get("availability"):
        body.append(profile["availability"].strip().rstrip(".")+".")
    closing = "Thank you for your time."
    if style!="short":
        closing = f"I’d welcome a conversation about how I could contribute to {company}. Thank you for considering my application."
    return "\n\n".join(filter(None,[f"Dear {company} hiring team,",intro," ".join(body),closing,"Best regards,\n"+name]))


def canonical_url(url):
    url = url.strip()
    if not url:
        return ""
    try:
        p = urlsplit(url)
        if p.scheme.lower() != "https" or not p.hostname or p.username or p.password or p.port not in (None, 443):
            raise ValueError
        if "\\" in url or any(c.isspace() or ord(c) < 32 for c in url):
            raise ValueError
        query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
                 if not k.lower().startswith("utm_") and k.lower() not in ("trackingid", "refid", "trk")]
        return urlunsplit(("https", p.hostname.lower(), p.path or "/", urlencode(sorted(query)), ""))
    except (AttributeError, ValueError):
        raise ValueError("Use a valid HTTPS job URL, without credentials.")


def validate_job(data):
    result = {}
    for field, limit in {"title": 180, "company": 180, "source": 40, "location": 180, "type": 30, "description": 16000, "url": 2000}.items():
        value = str(data.get(field, "") or "").strip()
        if len(value) > limit:
            raise ValueError(f"{field} must be at most {limit} characters.")
        result[field] = value
    for key in ("title", "company", "description"):
        if not result[key]:
            raise ValueError(f"{key.capitalize()} is required.")
    if result["source"] not in ("LinkedIn", "Naukri", "Company", "Other", "Demo"):
        raise ValueError("Choose a supported source.")
    if result["type"] not in ("Internship", "Full-time", "Part-time", "Contract", "Any"):
        raise ValueError("Choose a supported employment type.")
    result["url"] = canonical_url(result["url"])
    if result["source"] in ("LinkedIn", "Naukri") and result["url"]:
        host = urlsplit(result["url"]).hostname
        domain = "linkedin.com" if result["source"] == "LinkedIn" else "naukri.com"
        if host != domain and not host.endswith("." + domain):
            raise ValueError(f"Use a {domain} link or select a different source.")
    return result


def validate_profile(data):
    new = {}
    for key, default in DEFAULT_PROFILE.items():
        if key == "threshold":
            try:
                number = int(data.get(key, default))
            except (ValueError, TypeError):
                raise ValueError("Threshold must be a whole number.")
            if not 50 <= number <= 100:
                raise ValueError("Threshold must be between 50 and 100.")
            new[key] = number
        else:
            new[key] = str(data.get(key, default) or "").strip()
            limit = 25000 if key == "resume" else 5000 if key in ("projects", "experience") else 500
            if len(new[key]) > limit:
                raise ValueError(f"{key} is too long.")
    if new["type"] not in ("Any", "Internship", "Full-time", "Part-time", "Contract"):
        raise ValueError("Invalid employment preference.")
    return new


def packet(profile, job, result):
    return "\n".join([
        "APPLYPILOT — REVIEW BEFORE SUBMITTING",
        f"{job['title']} | {job['company']}", f"Source: {job['source']} | {job['url'] or 'No URL provided'}",
        f"Match score: {result['score']}/100 (heuristic, not a hiring prediction)",
        "Matched skills: " + (", ".join(result["matched"]) or "None detected"),
        "Skills mentioned but not evidenced: " + (", ".join(result["missing"]) or "None detected"),
        "Review: " + ("; ".join(result["warnings"]) or "Verify the original posting and eligibility."),
        "", "COVER LETTER DRAFT", job.get("draft") or draft(profile, job, result),
        "", "SCREENING ANSWER BANK (verify and edit)", f"Name: {profile['name'] or '[Fill in]'}",
        f"Email: {profile['email'] or '[Fill in]'}", f"Education: {profile['education'] or '[Fill in]'}",
        f"Availability: {profile['availability'] or '[Fill in]'}",
        f"Skills: {profile['skills'] or '[Fill in]'}",
        "Work authorization, salary, experience, relocation and other questions: answer yourself truthfully.",
        "", "CHECKLIST", "- Check company and original job listing.", "- Check eligibility and dates.",
        "- Attach your real résumé; review every answer and draft.", "- Submit yourself through the official portal.",
        "- Mark Applied only after seeing confirmation.",
    ])
