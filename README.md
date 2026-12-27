# ApplyPilot 2

A local application assistant for internships and entry-level jobs. You can extract résumé details, browse public Greenhouse listings, import alerts from LinkedIn and Naukri, compare skills, prepare letters and track interviews. You submit each application on the employer’s website.

## Start on Windows

1. Extract the ZIP. Open the ApplyPilot_2 folder.
2. Double-click run_windows.bat. Keep its terminal open. The first start creates a private Python environment inside this folder and installs NumPy and pypdf. You need Python 3.10 or newer and internet access for that installation.
3. If the browser does not open, go to http://127.0.0.1:8766/ in Chrome. To stop the server, press Ctrl+C in the terminal.
4. For a practice run, click Load demo and then Run matching agent. Review one of the five fictional listings. Clear demo removes those jobs and the unchanged demo profile. Clear it before entering personal information.

For VS Code, open this folder and use its terminal. Run the following once if the launcher has not set up the environment.

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt

Start with the command below.

    .\.venv\Scripts\python.exe -X utf8 app.py

On macOS or Linux, run sh run_mac_linux.sh. Use .venv/bin/python for the optional commands below. If another program uses port 8766, run the app with --port 8767 and use the URL printed by the server. The dashboard needs its Python server.

## From résumé to interview

1. In **My profile**, choose a text PDF of at most 5 MB and 10 pages. Select **Extract from PDF**. For scanned images, paste the text into the résumé field instead and choose **Extract from text below**. Review each suggested field. Existing values start unchecked. Choose **Use selected fields**, correct the form, then **Save profile**. Check every claim in the résumé, projects and experience, since each section contributes to matching.
2. In **Discover jobs**, enter a public Greenhouse board ID, such as stripe. Find the ID in the company’s job-boards.greenhouse.io URL. Search a title, select India & remote to fill a location filter or clear both filters for more results. The app shows up to 50 roles per search. The location shortcut includes remote jobs worldwide. Check eligibility on the original site.
3. Alternatively paste direct job alerts into **LinkedIn & Naukri alerts**. Give each role its own lines in this order. Include the full description before the link when available.

       Data Analyst Intern
       Example company
       Bhopal
       Use SQL and Python to analyse customer requests and build weekly reports.
       https://www.linkedin.com/jobs/view/123456789/

   This is a format example. Replace the URL with a real direct jobs/view/ or Naukri job-listings- URL. The app does not read your inbox, log in, follow tracking redirects or fetch portal content. If the alert only contains a title, copy the description yourself. Choose **Review job**, correct the details and select **Save and score job**. You can also enter a job manually or import a CSV in **Add opportunities**.
4. **Dashboard → Run matching agent** prepares letters for saved jobs at or above your threshold. Saved jobs with an existing draft are skipped. In **Application tracker → Review**, inspect the score and gaps. Select Standard, Concise or Project focused and prepare or regenerate a letter. Save changes before closing the review. **Download letter** exports only the edited letter. **Application packet** also includes contact details, notes for review and a checklist. Keep the packet private.
5. Check the official listing, submit yourself and record the actual outcome in the tracker. The app never submits, emails or contacts employers. **Analytics** separates demo and personal listings. Interviews count once per application even after a decision. An offer without a recorded interview does not imply an interview. Marking an outcome records an application date if one is missing. The stage breakdown shows each job’s current status. The gap chart counts up to seven frequent missing skills across saved and prepared openings.

## How scoring works

Skill coverage contributes 55 points, preferred title similarity 15, semantic similarity 20, location 5 and employment type 5. Very short descriptions, no identifiable requirements, seniority flags and incompatible job types cap the score at 49. Empty profiles receive zero. The score helps order the review queue and cannot predict a hiring decision.

The semantic component uses TF-IDF and singular value decomposition on 54 small built-in examples across 18 topics in semantic.py. It can connect related expressions such as forecasting and predictive modelling. Unfamiliar terms may have little effect. Projects and experience lines are ranked by semantic and word overlap. Letters use local templates and the strongest matching profile lines. Check for extraction errors, unsupported claims, optional requirements and awkward phrasing.

## Local data and upgrades

The dashboard listens on 127.0.0.1 only. Saved data lives in data/applypilot.sqlite3 in this folder. It is a local unencrypted file. Protect it and any exports. The PDF is read locally and only fields you save enter the database. Only public board and posting IDs go to Greenhouse when you use discovery. Your résumé and filters stay on the device. External links open in your browser.

The ZIP contains no personal data. To migrate a v1 database yourself, stop both applications and copy the original database into the new data folder only if it has no database yet. Each version keeps its own copy. Avoid replacing a database with newer edits. The first run reads existing profiles and adds an empty experience field where needed.

The CSV template uses these columns.

    title,company,source,location,type,url,description

The import limit is 500 entries and 1.5 MB. Sources include LinkedIn, Naukri, Company, Other and Demo. Demo is reserved for fictional entries and **Clear demo** removes them. Employment types include Internship, Full-time, Part-time, Contract and Any. Use HTTPS listing addresses. Export CSV from the tracker for a spreadsheet summary.

## Optional background matching and tests

Run the worker in a second terminal to review newly saved jobs every five minutes. Refresh the dashboard to see changes. Stop it with Ctrl+C.

    .\.venv\Scripts\python.exe worker.py --watch --interval 300

Run the automated tests from this folder. The optional Chrome test uses a temporary browser profile, local sample data and a simulated job board.

    .\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
    .\.venv\Scripts\python.exe -X utf8 tests\check_browser.py
