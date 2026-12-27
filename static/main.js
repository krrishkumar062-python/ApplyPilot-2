"use strict";
const token = document.querySelector('meta[name="applypilot-token"]').content;
const $ = id => document.getElementById(id);
const E = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
const statuses = ["Saved","Prepared","Applied","Interview","Offer","Rejected","Skipped"];
let state = {jobs: [], profile: {}}, noticeTimer;
async function api(path, data) {
  const opts = {headers:{"X-ApplyPilot-Token":token}};
  if(data !== undefined){ opts.method="POST"; opts.headers["Content-Type"]="application/json"; opts.body=JSON.stringify(data); }
  const response=await fetch(path,opts), value=await response.json();
  if(!response.ok) throw Error(value.error || "Request failed.");
  return value;
}
function notify(message, error=false){
  const n=$("detail").open?$("dialogNotice"):$("notice"); $("dialogNotice").hidden=true; $("notice").hidden=true; n.textContent=message; n.classList.toggle("error",error); n.hidden=false;
  clearTimeout(noticeTimer); noticeTimer=setTimeout(()=>n.hidden=true,5000);
}
async function action(btn, fn){
  if(btn) btn.disabled=true;
  try{await fn();}catch(e){notify(e.message || String(e),true);}finally{if(btn)btn.disabled=false;}
}
function formData(form){return Object.fromEntries(new FormData(form));}
function view(id){
  document.querySelectorAll(".view").forEach(v=>v.hidden=v.id!==id);
  document.querySelectorAll(".nav").forEach(n=>{n.classList.toggle("active",n.dataset.view===id);n.setAttribute("aria-current",n.dataset.view===id?"page":"false");});
  $("breadcrumb").textContent="Workspace / "+({dashboard:"Dashboard",profile:"My profile",discover:"Discover jobs",analytics:"Analytics",import:"Add opportunities",tracker:"Application tracker"}[id]);
  document.querySelector(".sidebar").classList.remove("open"); window.scrollTo(0,0);
}
function score(j){return '<span class="score '+(j.match.score<50?"low":"")+'">'+j.match.score+'%</span><span class="meter"><span style="width:'+j.match.score+'%"></span></span>';}
function table(jobs, empty){
  if(!jobs.length)return '<div class="empty"><strong>'+E(empty)+'</strong><span>Add jobs from your preferred portals to start.</span><br><button class="secondary" data-go="import">Add opportunity</button></div>';
  return '<div class="scroll-table"><table><thead><tr><th>Opportunity</th><th>Source</th><th>Match</th><th>Status</th><th> </th></tr></thead><tbody>'+jobs.map(j=>'<tr><td><div class="job-title">'+E(j.title)+'</div><span class="job-company">'+E(j.company)+' · '+E(j.location || "Location unspecified")+'</span></td><td><span class="source">'+E(j.source)+'</span></td><td>'+score(j)+'</td><td><span class="status '+E(j.status.toLowerCase())+'">'+E(j.status)+'</span></td><td><button class="ghost" data-job="'+j.id+'">Review →</button></td></tr>').join("")+'</tbody></table></div>';
}
function renderTracker(){
  const query=$("search").value.trim().toLowerCase(), status=$("statusFilter").value, source=$("sourceFilter").value;
  const filtered=state.jobs.filter(j=>(!query||(j.title+" "+j.company+" "+j.location).toLowerCase().includes(query))&&(!status||j.status===status)&&(!source||j.source===source));
  $("allJobs").innerHTML=table(filtered,"No opportunities found");
}
function render(){
  const jobs=state.jobs, strong=jobs.filter(j=>j.match.score>=state.profile.threshold && (j.status==="Saved"||j.status==="Prepared")).length;
  const prepared=jobs.filter(j=>j.status==="Prepared").length;
  const applied=jobs.filter(j=>j.applied).length;
  $("stats").innerHTML=[
    ["Saved listings",jobs.length,"All opportunities","▤"],
    ["Strong matches",strong,"At your threshold or higher","◎"],
    ["Prepared drafts",prepared,"Ready for your review","✎"],
    ["Applications",applied,"Manually recorded outcomes","↗"]
  ].map(([label,val,desc,icon])=>'<div class="stat"><div class="stat-label">'+E(label)+'<span class="stat-icon">'+E(icon)+'</span></div><strong>'+val+'</strong><small>'+E(desc)+'</small></div>').join("");
  $("greeting").textContent=state.profile.name?"Welcome, "+state.profile.name.split(" ")[0]+".":"Your next opportunity starts here.";
  $("topJobs").innerHTML=table(jobs.filter(j=>["Saved","Prepared"].includes(j.status)).slice(0,5),"No saved opportunities yet");
  const f=$("profileForm");
  if(!profileDirty)for(const [k,v] of Object.entries(state.profile)) if(f.elements.namedItem(k))f.elements.namedItem(k).value=v;
  if(!profileDirty)$("thresholdText").textContent=state.profile.threshold+"%";
  renderTracker();
  renderWorkspace(prepared,strong);
}
async function refresh(){state=await api("/api/state");render();}
async function download(path, name){
  const res=await fetch(path,{headers:{"X-ApplyPilot-Token":token}});
  if(!res.ok)throw Error("Download could not be created.");
  const url=URL.createObjectURL(await res.blob()), a=document.createElement("a");
  a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function chips(items, cls=""){return items.length?items.map(s=>'<span class="chip '+cls+'">'+E(s)+'</span>').join(""):'<span class="source">None detected</span>';}
function labelDate(date){try{return new Date(date).toLocaleString();}catch{return date;}}
function showJob(j){
  $("dialogNotice").hidden=true;
  $("detailSource").textContent=j.source+" · "+j.type;
  $("detailTitle").textContent=j.title;
  $("detailCompany").textContent=j.company+" · "+(j.location||"Location unspecified");
  const m=j.match;
  $("detailBody").innerHTML=
    '<div class="matchbox"><div><div class="score-big">'+m.score+'%</div><small>Explainable match score<br>Not a hiring probability</small></div><div><b>How it was calculated</b><div class="source">Skills '+m.components.skills+'/55 · Role '+m.components.role+'/15 · Semantic '+m.components.semantic+'/20 · Location '+m.components.location+'/5 · Type '+m.components.type+'/5</div><p class="source">Score may be capped for insufficient detail or a seniority/type mismatch.</p></div></div>'+
    '<section><h3>Shared themes</h3><div class="chips">'+chips(m.themes)+'</div><small class="source">Semantic matching links related phrases. Only directly detected skills count toward coverage.</small></section>'+
    '<section><h3>Matched skills</h3><div class="chips">'+chips(m.matched)+'</div></section><section><h3>Skills mentioned without profile evidence</h3><div class="chips">'+chips(m.missing,"missing")+'</div></section>'+
    (m.warnings.length?'<div class="warn">'+m.warnings.map(E).join("<br>")+'</div>':'')+
    (j.source==="Demo"?'<div class="warn">Fictional demo listing. No actual employer or live application.</div>':'')+
    '<section><h3>Job description</h3><pre>'+E(j.description)+'</pre></section>'+
    '<section><h3>Cover letter</h3><div class="actions"><label>Draft style<select id="letterStyle"><option value="standard">Standard</option><option value="short">Concise</option><option value="project">Project focused</option></select></label><button id="letterDownload" class="secondary">Download letter</button></div>'+
    (j.basis.length?'<details class="basis"><summary>Relevant profile evidence</summary>'+j.basis.map(line=>'<p>'+E(line)+'</p>').join("")+'</details>':'<p class="source">Add relevant projects or experience to personalize this letter.</p>')+
    '<label><span>Review and edit before submitting</span><textarea id="draftEdit" rows="9" placeholder="Prepare a draft using your verified profile.">'+E(j.draft)+'</textarea></label></section>'+
    '<label>Private notes<textarea id="notesEdit" rows="3" placeholder="Questions, follow-up dates, or outcomes">'+E(j.notes)+'</textarea></label>'+
    '<div class="actions">'+(["Saved","Prepared"].includes(j.status)?'<button class="primary" id="prepareOne">'+(j.draft?"Regenerate draft":"Prepare draft")+'</button>':'')+'<button class="secondary" id="saveEdits">Save edits</button><button class="secondary" id="packet">↓ Application packet</button></div>'+
    '<div class="statusline"><label>Application status<select id="jobStatus">'+statuses.map(s=>'<option'+(s===j.status?" selected":"")+'>'+s+'</option>').join("")+'</select></label><button class="secondary" id="updateStatus">Update status</button></div>'+
    (j.url&&j.source!=="Demo"?'<a class="primary link-button" id="openOriginal" href="'+E(j.url)+'" target="_blank" rel="noopener noreferrer">Open original listing to review and apply ↗</a>':'<p class="source">No official listing link. Use the relevant portal to find the posting.</p>')+
    '<section><h3>Activity</h3>'+j.events.map(e=>'<div class="event"><span>'+E(e.event)+'</span><span>'+E(labelDate(e.at))+'</span></div>').join("")+'</section>';
  $("letterDownload").onclick=()=>saveLetter(j);
  if($("prepareOne")) $("prepareOne").onclick=e=>action(e.currentTarget,async()=>{
    if($("draftEdit").value.trim() && !confirm("Regenerate and overwrite this draft?"))return;
    await api("/api/jobs/"+j.id+"/edit",{draft:$("draftEdit").value,notes:$("notesEdit").value});
    const style=$("letterStyle").value;showJob(await api("/api/jobs/"+j.id+"/prepare",{style}));$("letterStyle").value=style;await refresh();notify("Draft prepared for review.");
  });
  $("saveEdits").onclick=e=>action(e.currentTarget,async()=>{showJob(await api("/api/jobs/"+j.id+"/edit",{draft:$("draftEdit").value,notes:$("notesEdit").value}));await refresh();notify("Edits saved.");});
  $("packet").onclick=e=>action(e.currentTarget,async()=>{await api("/api/jobs/"+j.id+"/edit",{draft:$("draftEdit").value,notes:$("notesEdit").value});await download("/api/jobs/"+j.id+"/packet","application-"+j.id+".txt");notify("Review packet downloaded.");});
  $("updateStatus").onclick=e=>action(e.currentTarget,async()=>{
    const status=$("jobStatus").value;
    let confirmed=false;
    if(["Applied","Interview","Offer","Rejected"].includes(status)){
      confirmed=confirm(j.source==="Demo"?"Record a simulated outcome for this fictional job?":"Confirm this outcome actually occurred outside ApplyPilot. No application will be submitted by this action.");
      if(!confirmed)return;
    }
    await api("/api/jobs/"+j.id+"/edit",{draft:$("draftEdit").value,notes:$("notesEdit").value});
    showJob(await api("/api/jobs/"+j.id+"/status",{status,confirmed}));await refresh();notify("Status updated.");
  });
  if(!$("detail").open){$("detail").showModal();$("detail").scrollTop=0;}
}
document.addEventListener("click",e=>{
  const nav=e.target.closest("[data-view],[data-go]");
  if(nav){view(nav.dataset.view||nav.dataset.go);return;}
  const job=e.target.closest("[data-job]");
  if(job)action(job,async()=>showJob(await api("/api/jobs/"+job.dataset.job)));
});
$("mobileNav").onclick=()=>document.querySelector(".sidebar").classList.toggle("open");
$("closeDetail").onclick=()=>$("detail").close();
$("detail").addEventListener("click",e=>{if(e.target===$("detail"))$("detail").close();});
$("profileForm").elements.threshold.oninput=e=>$("thresholdText").textContent=e.target.value+"%";
$("profileForm").onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{await api("/api/profile",formData(e.target));profileDirty=false;discardPreview();await refresh();notify("Profile saved. Matches recalculated.");});};
$("jobForm").onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{const r=await api("/api/jobs",formData(e.target));if(r.id===null){notify("This job is already saved.");return;}e.target.reset();$("search").value="";$("sourceFilter").value="";$("statusFilter").value="";await refresh();notify("Opportunity saved and scored.");view("tracker");});};
$("runAgent").onclick=e=>action(e.currentTarget,async()=>{const r=await api("/api/run",{});await refresh();notify("Reviewed "+r.reviewed+" saved jobs and prepared "+r.prepared+" drafts at "+r.threshold+"% threshold.");});
$("loadDemo").onclick=e=>action(e.currentTarget,async()=>{const r=await api("/api/demo",{});await refresh();notify("Loaded "+r.added+" fictional jobs ("+r.duplicates+" duplicates).");});
$("clearDemo").onclick=e=>action(e.currentTarget,async()=>{if(!confirm("Remove fictional demo jobs and the unchanged demo profile?"))return;const r=await api("/api/clear-demo",{});await refresh();notify("Removed "+r.removed+" fictional jobs.");});
$("template").onclick=e=>action(e.currentTarget,()=>download("/api/template","job-import-template.csv"));
$("export").onclick=e=>action(e.currentTarget,()=>download("/api/export","application-tracker.csv"));
$("importCSV").onclick=e=>action(e.currentTarget,async()=>{const file=$("csvFile").files[0];if(!file)throw Error("Choose a CSV file first.");if(file.size>1500000)throw Error("CSV must be smaller than 1.5 MB.");const r=await api("/api/import",{csv:await file.text()});$("importResult").hidden=false;$("importResult").textContent=r.added+" added, "+r.duplicates+" duplicates skipped."+(r.errors.length?"\n"+r.errors.join("\n"):"");await refresh();notify("Import complete.");});
["search","statusFilter","sourceFilter"].forEach(id=>$(id).addEventListener("input",renderTracker));

