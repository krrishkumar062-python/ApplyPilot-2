"use strict";

const profileFields = {
  name:"Name", email:"Email", education:"Education", skills:"Skills",
  experience:"Experience", projects:"Projects", resume:"Résumé text"
};
let profileDirty = false;
const profileForm = $("profileForm");
profileForm.addEventListener("input",()=>{profileDirty=true;});
function discardPreview(){
  $("previewBox").hidden=true;
  $("suggestions").replaceChildren();
  $("pdfFile").value="";
}
function suggest(data){
  $("suggestions").replaceChildren();
  for(const [key,label] of Object.entries(profileFields)){
    if(!data[key])continue;
    const row=document.createElement("label"), check=document.createElement("input");
    check.type="checkbox";
    check.checked=!profileForm.elements.namedItem(key).value.trim();
    check.value=key;
    const body=document.createElement("span"), title=document.createElement("strong"), value=document.createElement("span");
    title.textContent=label;
    value.textContent=data[key];
    body.append(title,value);row.append(check,body);$("suggestions").append(row);
  }
  $("previewBox").hidden=false;
  $("previewBox").scrollIntoView({block:"start"});
}
$("parsePDF").onclick=e=>action(e.currentTarget,async()=>{
  const file=$("pdfFile").files[0];
  if(!file || file.size>5*1024*1024)throw Error("Choose a PDF up to 5 MB.");
  $("previewBox").hidden=true;
  const r=await fetch("/api/pdf",{method:"POST",body:file,headers:{"Content-Type":"application/pdf","X-ApplyPilot-Token":token}});
  const data=await r.json();
  if(!r.ok)throw Error(data.error);
  suggest(data);
});
$("parseText").onclick=e=>action(e.currentTarget,async()=>{
  $("previewBox").hidden=true;
  suggest(await api("/api/parse",{text:profileForm.elements.resume.value}));
});
$("dismissPreview").onclick=discardPreview;
$("fillProfile").onclick=()=>{
  const checks=$("suggestions").querySelectorAll("input:checked");
  if(!checks.length)return notify("Select at least one field.",true);
  for(const c of checks)profileForm.elements.namedItem(c.value).value=c.nextElementSibling.lastElementChild.textContent;
  profileDirty=true;
  discardPreview();
  profileForm.scrollIntoView();
  notify("Review your details, then choose Save profile.");
};

let searchVersion=0;
function showResults(result,board){
  const list=result.jobs, total=result.total??list.length;
  $("foundPanel").hidden=false;
  $("foundCount").textContent=(board?"Live listings":"Alert previews")+" · "+(total>list.length?list.length+" of ":"")+total;
  $("foundNote").textContent=list.length?"Review a job to check the details before saving.":board?
    "No matching titles. Clear the role or location filter and try again.":
    "Include a direct https://www.linkedin.com/jobs/view/ or https://www.naukri.com/job-listings- link.";
  const dest=$("found");dest.replaceChildren();
  for(const j of list){
    const row=document.createElement("div"), title=document.createElement("strong"), sub=document.createElement("small"), body=document.createElement("div"), btn=document.createElement("button");
    title.textContent=j.title||"Check job title";
    sub.textContent=[j.company||j.board,j.location,j.source||"Greenhouse"].filter(Boolean).join(" · ");
    btn.className="secondary";btn.textContent="Review job →";
    const version=searchVersion;
    btn.onclick=()=>action(btn,async()=>{
      const data=board?await api("/api/discover",{board:j.board,id:j.id}):j;
      if(version!==searchVersion || $("discover").hidden)return;
      const form=$("jobForm");
      if(["title","company","description","location","url"].some(k=>form.elements.namedItem(k).value.trim()) &&
         !confirm("Replace the unsaved listing in Add opportunities?"))return;
      form.reset();
      for(const [k,v] of Object.entries(data))if(form.elements.namedItem(k))form.elements.namedItem(k).value=v;
      view("import");$("returnToResults").hidden=false;
      if(!data.description)notify("Paste the full job description before saving.");
      form.elements.namedItem(data.title?"description":"title").focus({preventScroll:true});
    });
    body.append(title,sub);row.append(body,btn);dest.append(row);
  }
  $("foundPanel").scrollIntoView({block:"nearest"});
}
function lookup(e,board){
  e.preventDefault();
  const id=++searchVersion, data=formData(e.target);
  $("foundPanel").hidden=true;
  action(e.submitter,async()=>{
    const result=await api(board?"/api/discover":"/api/alerts",data);
    if(id===searchVersion)showResults(result,board);
  });
}
$("boardForm").onsubmit=e=>lookup(e,true);
$("alertForm").onsubmit=e=>lookup(e,false);
$("indiaFilter").onclick=()=>{
  $("boardForm").elements.place.value="India, Bengaluru, Bangalore, Hyderabad, Mumbai, Pune, Gurugram, Gurgaon, Chennai, Delhi, Noida, Bhopal, Kolkata, Remote";
};
$("returnToResults").onclick=()=>{view("discover");$("foundPanel").scrollIntoView();};
function saveLetter(j){
  const text=$("draftEdit").value.trim();
  if(!text)return notify("Prepare or write a cover letter first.",true);
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob([text+"\n"],{type:"text/plain;charset=utf-8"}));
  link.download="cover-letter-"+j.id+".txt";
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
function rate(n,total){return total?Math.round(n*100/total)+"%":"—";}
function bars(rows,denom,hint){
  if(!rows.length || !denom)return '<p class="muted">'+E(hint)+'</p>';
  return rows.map(([name,n])=>'<div class="bar-row"><span>'+E(name)+'</span><div class="track"><div style="width:'+100*n/denom+'%"></div></div><b>'+n+'</b></div>').join("");
}
function renderAnalytics(){
  const demo=$("scope").value==="demo";
  const jobs=state.jobs.filter(j=>(j.source==="Demo")===demo);
  const applied=jobs.filter(j=>j.applied);
  const interviews=applied.filter(j=>j.interviewed).length;
  const offers=applied.filter(j=>j.status==="Offer").length;
  const rejected=applied.filter(j=>j.status==="Rejected").length;
  $("outcomes").innerHTML=[
    ["Applications",applied.length,jobs.length+" tracked listings"],
    ["Interviews",interviews,rate(interviews,applied.length)+" of applications"],
    ["Offers",offers,rate(offers,applied.length)+" of applications"],
    ["Rejections",rejected,rate(rejected,applied.length)+" of applications"]
  ].map(([title,n,copy])=>'<div class="stat"><div class="stat-label">'+title+'</div><strong>'+n+'</strong><small>'+(applied.length?copy:"No applications yet")+'</small></div>').join("");
  $("stages").innerHTML=bars(statuses.map(s=>[s,jobs.filter(j=>j.status===s).length]),jobs.length,"No listings in this view.");
  const open=jobs.filter(j=>["Saved","Prepared"].includes(j.status)), gaps=new Map();
  for(const job of open)for(const skill of job.match.missing)gaps.set(skill,(gaps.get(skill)||0)+1);
  const top=[...gaps].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])).slice(0,7);
  $("gaps").innerHTML=bars(top,open.length,open.length?"No missing skills detected in these listings.":"Save a job to start comparing skills.");
  const sources=[...new Set(applied.map(j=>j.source))].sort();
  $("sources").innerHTML=!sources.length?'<p class="muted">Record a submitted application in the tracker to compare sources.</p>':
    '<div class="scroll-table"><table><thead><tr><th>Source</th><th>Applications</th><th>Interviews</th><th>Interview rate</th><th>Offers</th></tr></thead><tbody>'+
    sources.map(s=>{
      const rows=applied.filter(j=>j.source===s), num=rows.filter(j=>j.interviewed).length;
      return '<tr><td>'+E(s)+'</td><td>'+rows.length+'</td><td>'+num+'</td><td>'+rate(num,rows.length)+'</td><td>'+rows.filter(j=>j.status==="Offer").length+'</td></tr>';
    }).join("")+'</tbody></table></div>';
}
$("scope").onchange=renderAnalytics;
function renderWorkspace(prepared,strong){
  const ready=["skills","experience","projects","resume"].some(k=>state.profile[k]?.trim());
  const listing=state.jobs.some(j=>j.status==="Saved");
  const next=!ready?["Start with your résumé","Import a PDF or paste your résumé to find relevant skills and projects.","Import résumé →","profile"]:
    prepared?[prepared+" draft"+(prepared===1?" is":"s are")+" ready for review.","Check the letter and the original posting before applying.","Review drafts →","tracker"]:
    listing?[strong?strong+" strong matches":"Review your saved jobs",strong?"Run matching to prepare drafts for jobs above your threshold.":"Check the skill gaps and job descriptions for each role.","Review jobs →","tracker"]:
    ["Find your next opportunity","Browse a company’s live listings or paste an alert from LinkedIn or Naukri.","Browse jobs →","discover"];
  $("queueHeadline").textContent=next[0];$("queueCopy").textContent=next[1];
  $("nextAction").textContent=next[2];$("nextAction").dataset.go=next[3];
  $("nextAction").onclick=()=>{
    if(next[3]==="tracker"){
      $("search").value="";$("sourceFilter").value="";$("statusFilter").value=prepared?"Prepared":"Saved";renderTracker();
    }
  };
  $("moreJobs").hidden=next[3]==="discover";
  renderAnalytics();
}
document.addEventListener("keydown",e=>{if(e.key==="Escape")document.querySelector(".sidebar").classList.remove("open");});
document.addEventListener("click",e=>{if(!e.target.closest(".sidebar,#mobileNav"))document.querySelector(".sidebar").classList.remove("open");});
refresh().catch(err=>notify(err.message,true));
