"""Optional Chrome check. Uses only a temporary database, app copy and browser profile."""
import base64
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_upgrade import sample_pdf, JOB
import app

SCRIPT=r"""
(async()=>{
  let stage='starting';
  const pause=t=>new Promise(r=>setTimeout(r,t));
  const el=s=>document.querySelector(s), click=s=>el(s).click();
  const nav=n=>click('[data-view="'+n+'"]');
  const wait=async(fn,label)=>{
    for(let i=0;i<130;i++){if(fn())return;await pause(50);}
    throw Error(label+' '+$('notice').textContent+' '+$('dialogNotice').textContent);
  };
  const check=(test,msg)=>{if(!test)throw Error(msg);};
  const done=async message=>{await fetch('/test-result',{method:'POST',headers:{'X-ApplyPilot-Token':token},body:message});};
  try{
    await wait(()=>el('#stats .stat'),'Dashboard failed');
    stage='PDF profile';
    click('#nextAction');
    const bytes=Uint8Array.from(atob('PDFDATA'),ch=>ch.charCodeAt(0));
    const transfer=new DataTransfer();
    transfer.items.add(new File([bytes],'sample.pdf',{type:'application/pdf'}));
    $('pdfFile').files=transfer.files;
    click('#parsePDF');
    await wait(()=>el('#suggestions input'),'No PDF suggestions');
    click('#fillProfile');
    check(el('#profileForm [name=name]').value==='Riya Sample','Name extraction');
    check(el('#profileForm [name=experience]').value.includes('scripts'),'Experience extraction');
    click('#profileForm [type=submit]');
    await wait(()=>state.profile.name==='Riya Sample','Save profile');
    stage='Greenhouse fixture';
    nav('discover');click('#indiaFilter');click('#boardForm .primary');
    await wait(()=>el('#found button'),'Board search');
    click('#found button');
    await wait(()=>!$('import').hidden,'Board detail');
    check(el('#jobForm textarea').value.includes('clean datasets'),'Description missing');
    click('#jobForm [type=submit]');
    await wait(()=>el('#allJobs [data-job]'),'Save and score');
    stage='Review and draft';
    click('#allJobs [data-job]');
    await wait(()=>$('letterStyle'),'Review');
    $('letterStyle').value='project';click('#prepareOne');
    await wait(()=>state.jobs[0].status==='Prepared','Prepare');
    check($('draftEdit').value.includes('dashboard')&&!$('draftEdit').value.includes('Power BI'),'Draft grounding');
    const saved=$('draftEdit').value+' edited';
    $('draftEdit').value=saved;click('#saveEdits');
    await wait(()=>state.jobs[0].draft===saved,'Draft edits');
    stage='Application analytics';
    window.confirm=()=>true;
    for(const status of ['Applied','Interview','Offer']){
      $('jobStatus').value=status;click('#updateStatus');
      await wait(()=>state.jobs[0].status===status,'Update '+status);
    }
    click('#closeDetail');nav('analytics');
    check($('sources').textContent.includes('100%'),'Interview history');
    stage='Alerts';
    nav('discover');
    el('#alertForm textarea').value='Python Intern\nExample Labs\nBhopal\nBuild utilities in Python and SQL, with Git and Docker for deployment.\nhttps://www.linkedin.com/jobs/view/1234/?trk=demo\nData Analyst\nExample Research\nDelhi\nhttps://www.naukri.com/job-listings-123';
    click('#alertForm button');
    await wait(()=>document.querySelectorAll('#found button').length===2,'Alert results');
    click('#found button');click('#jobForm [type=submit]');
    await wait(()=>state.jobs.length===2,'Alert save');
    nav('analytics');
    check($('gaps').textContent.includes('Docker'),'Skill gap');
    stage='Demo isolation and matching';
    nav('dashboard');click('#loadDemo');
    await wait(()=>state.jobs.length===7,'Load demo');
    click('#runAgent');
    await wait(()=>$('notice').textContent.includes('Reviewed'),'Run agent');
    nav('analytics');
    check(el('#outcomes strong').textContent==='1','Real jobs count');
    $('scope').value='demo';$('scope').dispatchEvent(new Event("change"));
    check(el('#outcomes strong').textContent==='0','Demo jobs count');
    for(const name of ['profile','discover','analytics','tracker','import','dashboard']){
      nav(name);check(document.documentElement.scrollWidth<=innerWidth+1,'Overflow on '+name);
    }
    await done('PASS Chrome '+innerWidth+'px: PDF, board fixture, review, draft, outcomes, alerts, gaps, matching, layout.');
  } catch(e){await done('FAIL '+stage+' '+e.message);}
})();
"""

def main():
    chrome=next((p for p in [shutil.which("chromium"),shutil.which("google-chrome"),
            str(Path(os.environ.get("PROGRAMFILES",""))/"Google/Chrome/Application/chrome.exe"),
            str(Path(os.environ.get("LOCALAPPDATA",""))/"Google/Chrome/Application/chrome.exe"),
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"] if p and Path(p).is_file()),None)
    if not chrome:
        raise RuntimeError("Chrome is required for this optional check.")
    fixture=dict(id=1234,title=JOB['title'],company_name=JOB['company'],location={"name":JOB["location"]},
                 absolute_url=JOB["url"],content="&lt;p&gt;"+JOB["description"]+"&lt;/p&gt;")
    def fake_board(board,jid):
        return fixture if jid else {"jobs":[fixture]}
    signal=threading.Event()
    results=[]
    class CheckHandler(app.Handler):
        def do_POST(self):
            if self.path=="/test-result" and self.host_ok() and self.headers.get("X-ApplyPilot-Token")==app.TOKEN:
                results.append(self.rfile.read(min(500,int(self.headers['Content-Length']))).decode())
                self.json({});signal.set()
            else:
                super().do_POST()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,patch("intake.fetch_board",side_effect=fake_board):
        work=Path(tmp)
        shutil.copytree(app.ROOT/"static",work/"static")
        js=work/"static/workspace.js"
        js.write_text(js.read_text(encoding="utf-8")+"\n"+SCRIPT.replace("PDFDATA",base64.b64encode(sample_pdf()).decode()),encoding="utf-8")
        app.ROOT=work
        srv=app.ThreadingHTTPServer(("127.0.0.1",0),CheckHandler)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        for width in [1366,420]:
            srv.store=app.Store(work/f"browser-{width}.db")
            signal.clear()
            cmd=[chrome,"--headless","--no-first-run","--no-default-browser-check","--disable-extensions",
                 "--disable-background-networking","--disable-sync","--disable-gpu",
                 "--user-data-dir="+str(work/f"profile-{width}"),"--window-size="+str(width)+",860",
                 f"http://127.0.0.1:{srv.server_port}/"]
            proc=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                if not signal.wait(40):
                    raise RuntimeError("Timed out waiting for browser test.")
                print(results[-1],flush=True)
                if not results[-1].startswith("PASS "):
                    sys.exit(1)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=8)
        srv.shutdown();srv.server_close()

if __name__=="__main__":
    main()
