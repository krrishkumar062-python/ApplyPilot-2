"""Local résumé previews, alert parsing and read-only Greenhouse listings."""
from html import unescape
from html.parser import HTMLParser
from io import BytesIO
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.parse import urlsplit

if __name__ != "__main__":
    from agent import canonical_url, extracted_skills

HEADINGS = {
    "experience": "experience|professional experience|internship experience|work history|employment history|internships?|work experience|relevant experience|training",
    "projects": "projects?|academic projects?|personal projects?|selected projects?|technical projects?|key projects?",
    "skills": "skills|technical skills|core skills|technologies|languages and tools|programming languages",
    "education": "education|qualification[s]?|academic background|educational qualifications",
    "other": "certificates|summary|achievements|certifications|objective|awards|interests|hobbies|languages|references|profile|contact|leadership|volunteering|activities|links",
}

def parse_resume(text):
    lines = [re.sub(r"\s+"," ",l).strip(" \t•") for l in text.splitlines()]
    lines = [l for l in lines if l]
    if len(" ".join(lines)) < 15:
        raise ValueError("No readable text found. Use a text-based PDF or paste the résumé text.")
    text = "\n".join(lines)
    if len(text)>25000:
        raise ValueError("Résumé exceeds 25,000 characters. Paste a shorter version.")
    items = {k: [] for k in HEADINGS}
    active = "other"
    for line in lines:
        for key, regex in HEADINGS.items():
            m = re.fullmatch(r"(?:"+regex+r")\s*(?::\s*(.*))?",line,re.I)
            if m:
                active = key
                line = m.group(1) or ""
                break
        if line:
            items[active].append(line)
    email = re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",text)
    name = lines[0].split("|")[0].strip()
    if not (2<=len(name.split())<=5 and re.fullmatch(r"[^\W\d_][^\d@:/|]{1,70}",name) and not re.search(r"résumé|resume|curriculum|intern|developer|engineer|student",name,re.I)):
        name=""
    return dict(name=name, email=email[0] if email else "", education=" · ".join(items["education"][:2])[:500],
                skills=", ".join(sorted(extracted_skills(text),key=str.lower))[:500],
                experience="\n".join(items["experience"])[:5000], projects="\n".join(items["projects"])[:5000],resume=text)

def pdf_preview(data):
    if not data.startswith(b"%PDF-"):
        raise ValueError("Please select a PDF file.")
    try:
        run = subprocess.run([sys.executable, str(Path(__file__).resolve())], input=data,
                             capture_output=True, timeout=16, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if run.returncode:
            raise ValueError("Unable to read PDF. Use an unlocked résumé of up to 10 pages.")
        return parse_resume(run.stdout.decode("utf-8"))
    except subprocess.TimeoutExpired:
        raise ValueError("PDF took too long to read. Paste its text instead.")

class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in {"br","li","p","div","h1","h2","h3","h4"}:
            self.parts.append("\n")
    def handle_data(self,data):
        self.parts.append(data)

def plain(raw):
    p=Text()
    p.feed(unescape(raw))
    return "\n".join(" ".join(l.split()) for l in "".join(p.parts).splitlines() if l.strip())

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def fetch_board(board,job_id=""):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,70}",board):
        raise ValueError("Enter a Greenhouse board ID such as stripe, without a URL.")
    if job_id and not re.fullmatch(r"\d{1,16}",job_id):
        raise ValueError("Invalid posting ID.")
    uri="https://boards-api.greenhouse.io/v1/boards/"+board+"/jobs"+("/"+job_id if job_id else "")
    try:
        with build_opener(NoRedirect()).open(Request(uri,headers={"Accept":"application/json","User-Agent":"ApplyPilot/2.0"}),timeout=12) as response:
            raw=response.read(8_000_001)
        if len(raw)>8_000_000:
            raise ValueError("Board is too large. Try a smaller board.")
        data=json.loads(raw)
        if not isinstance(data,dict):
            raise ValueError("Unexpected board response.")
        return data
    except HTTPError as e:
        raise ValueError("Board or job not found. Check the ID." if e.code==404 else "Board returned HTTP "+str(e.code)+". Please retry later.")
    except (OSError, json.JSONDecodeError):
        raise ValueError("Could not reach Greenhouse. Check your internet connection or paste an alert.")

def discover(data):
    board=str(data.get("board","")).strip()
    jid=str(data.get("id","")).strip()
    response=fetch_board(board,jid)
    if jid:
        if not response.get("title") or not response.get("absolute_url"):
            raise ValueError("This job has no public listing. Try another role.")
        title=unescape(response["title"])[:180]
        return dict(title=title, company=(response.get("company_name") or board)[:180],source="Company",
                    location=((response.get("location") or {}).get("name") or "")[:180],
                    type="Internship" if re.search(r"\bintern(ship)?s?\b",title,re.I) else "Any",
                    url=canonical_url(response.get("absolute_url","")),description=plain(response.get("content") or "")[:16000])
    words=str(data.get("role","")).lower().split()
    locations=[q.strip().lower() for q in str(data.get("place","")).split(",") if q.strip()]
    out=[]
    for item in response.get("jobs",[]):
        title=unescape(item.get("title",""))
        place=(item.get("location") or {}).get("name") or ""
        if not item.get("id") or item.get("internal_job_id",True) is None:
            continue
        if all(w in title.lower() for w in words) and (not locations or any(l in place.lower() for l in locations)):
            out.append(dict(title=title,location=place,id=str(item["id"]),board=board))
    return dict(jobs=out[:50],total=len(out))

def alerts(raw):
    lines=[s.strip(" \t•") for s in str(raw).splitlines() if s.strip()]
    out=[]
    seen=set()
    last=0
    for i,line in enumerate(lines):
        for address in re.findall(r'https://[^\s<>"\']+',line):
            start=max(i-6,last)
            last=i+1
            try:
                url=canonical_url(address.rstrip(".,)>]"))
            except ValueError:
                continue
            domain=urlsplit(url).hostname
            source=next((n for d,n in (("linkedin.com","LinkedIn"),("naukri.com","Naukri")) if domain==d or (domain or "").endswith("."+d)),None)
            if not source or url in seen:
                continue
            if source=="LinkedIn" and "/jobs/view/" not in urlsplit(url).path:
                continue
            if source=="Naukri" and "/job-listings-" not in urlsplit(url).path:
                continue
            seen.add(url)
            chunk=lines[start:i]+[line.split(address)[0].strip()]
            chunk=[q for q in chunk if q and q.lower() not in ("view job","apply now","apply","view listing")]
            parts=re.split(r"\s+(?:at|@|–|—|\||-)\s+",chunk[0],maxsplit=1,flags=re.I) if chunk else [""]
            company=parts[1] if len(parts)>1 else (chunk[1] if len(chunk)>1 else "")
            rest=chunk[1 if len(parts)>1 else 2:]
            out.append(dict(title=parts[0][:180],company=company[:180],source=source,location=rest[0][:180] if rest else "",
                            type="Internship" if "intern" in parts[0].lower() else "Any",url=url,description="\n".join(rest[1:])[:16000]))
            if len(out)>=50:
                return out
    return out

if __name__=="__main__":
    from pypdf import PdfReader
    doc=PdfReader(BytesIO(sys.stdin.buffer.read()))
    if doc.is_encrypted or len(doc.pages)>10:
        sys.exit(2)
    for page in doc.pages:
        sys.stdout.buffer.write(((page.extract_text() or "")[:26000]+"\n").encode("utf-8"))
