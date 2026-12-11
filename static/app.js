const page=document.body.dataset.page||'home';
const accountTypeField=document.querySelector('[name=accountType]');
if(accountTypeField){
 if(!Array.from(accountTypeField.options).some(option=>option.value==='Volunteer'))accountTypeField.insertAdjacentHTML('beforeend','<option value="Volunteer">Volunteer</option>');
 if(!Array.from(accountTypeField.options).some(option=>option.value==='Admin'))accountTypeField.insertAdjacentHTML('beforeend','<option value="Admin">Administrator</option>');
 const note=accountTypeField.parentElement.querySelector('.field-note');
 const updateAccountType=()=>{
  const old=document.querySelector('#admin-access-field');
  if(accountTypeField.value==='Admin'&&!old){
   accountTypeField.parentElement.insertAdjacentHTML('beforeend','<label id="admin-access-field">Administrator access phrase<input name="adminPass" type="password" autocomplete="off" required></label>');
   const input=document.querySelector('#admin-access-field input');
   const field=document.createElement('span'),toggle=document.createElement('button');
   field.className='password-field';toggle.type='button';toggle.className='password-toggle';toggle.textContent='Show';
   input.parentNode.replaceChild(field,input);field.append(input,toggle);
   toggle.addEventListener('click',()=>{input.type=input.type==='password'?'text':'password';toggle.textContent=input.type==='password'?'Show':'Hide'});
  }else if(accountTypeField.value!=='Admin')old?.remove();
  if(note)note.textContent=accountTypeField.value==='Admin'?'Administrator accounts require the private access phrase.':accountTypeField.value==='Volunteer'?'Volunteer accounts can save activity registrations in a personal profile.':accountTypeField.value==='Organization'?'Organization accounts can manage a public profile and submit charity campaigns.':'Choose the account type that best fits how you will use the platform.';
 };
 accountTypeField.addEventListener('change',updateAccountType);updateAccountType();
 if(document.body.dataset.adminRegistrationEnabled!=='true')Array.from(accountTypeField.options).find(option=>option.value==='Admin')?.remove();
}
const landingFor=accountType=>accountType==='Volunteer'?'volunteer/profile':accountType==='Admin'?'admin':'account';
document.querySelectorAll('input[type=password]').forEach(input=>{const field=document.createElement('span'),toggle=document.createElement('button');field.className='password-field';toggle.type='button';toggle.className='password-toggle';toggle.textContent='Show';toggle.setAttribute('aria-label','Show password');input.parentNode.replaceChild(field,input);field.append(input,toggle);toggle.addEventListener('click',()=>{const visible=input.type==='text';input.type=visible?'password':'text';toggle.textContent=visible?'Show':'Hide';toggle.setAttribute('aria-label',visible?'Show password':'Hide password');toggle.setAttribute('aria-pressed',String(!visible))})});
const navItems=[['Donate','/donate','donate'],['Medical funds','/medical-fundraising','medical-fundraising'],['Charity campaigns','/charity-campaigns','charity-campaigns'],['Donate items','/item-donations','item-donations'],['Requests','/requests','requests'],['Contributions','/contributions','contributions'],['Home','/','home'],['Lost & Found','/found','found'],['Volunteer','/volunteer','volunteer']];
if(document.body.dataset.volunteerProfile)navItems.push(['My profile','volunteer/profile','volunteer-profile']);
document.querySelector('[data-report="Missing Person"]')?.addEventListener('click',event=>{event.stopImmediatePropagation();location.href='/missing-person'});
const header=document.querySelector('[data-site-header],#site-header');
if(header){header.innerHTML=`<div class="container nav-wrap"><a class="brand" href="index.html"><span class="brand-mark">♡</span><span>Hands Together</span></a><button class="menu-toggle" aria-label="Toggle navigation" aria-expanded="false">☰</button><nav class="nav-links" aria-label="Main navigation">${navItems.map(([label,url,key])=>`<a href="${url}" class="${page===key?'active':''}">${label}</a>`).join('')}</nav><div class="nav-actions"><a class="button button-outline button-small" href="login.html">Log in</a><a class="button button-small" href="signup.html">Join us</a></div></div>`;}
if(document.body.dataset.volunteerProfile){const actions=document.querySelector('.nav-actions');if(actions)actions.innerHTML='<a class="button button-outline button-small" href="volunteer/profile">My profile</a><a class="button button-small" href="volunteer.html">Find activities</a>';}
fetch('/api/session').then(response=>response.ok?response.json():null).then(user=>{if(!user?.authenticated)return;const actions=document.querySelector('.nav-actions');if(!actions)return;const profile=user.accountType==='Volunteer'?'volunteer/profile':user.accountType==='Admin'?'admin':'account';const destination=user.accountType==='Volunteer'?'My profile':user.accountType==='Admin'?'Admin panel':user.accountType==='Organization'?'Organization profile':'My account';actions.innerHTML=`<span class="welcome-user">Welcome, ${safe(user.name)}</span><a class="button button-outline button-small" href="${profile}">${destination}</a><button class="text-button" type="button" data-logout>Log out</button>`;actions.querySelector('[data-logout]').addEventListener('click',async()=>{await fetch('/api/logout',{method:'POST'});location.href='index.html'})}).catch(()=>{});
fetch('/api/session').then(response=>response.ok?response.json():null).then(user=>{if(user?.accountType!=='Admin')return;const nav=document.querySelector('.nav-links');const actions=document.querySelector('.nav-actions');if(nav)nav.innerHTML=`<a href="/">Home</a><a href="/admin" class="${page==='admin'?'active':''}">Dashboard</a><a href="/admin/campaigns" class="${page==='admin-campaigns'?'active':''}">Campaign review</a>`;if(actions)actions.innerHTML=`<span class="welcome-user">Welcome, ${safe(user.name)}</span><button class="text-button" type="button" data-admin-logout>Log out</button>`;actions?.querySelector('[data-admin-logout]')?.addEventListener('click',async()=>{await fetch('/api/logout',{method:'POST'});location.href='/'})}).catch(()=>{});
const footer=document.querySelector('[data-site-footer],#site-footer');
if(footer){footer.innerHTML=`<div class="container"><div class="footer-grid"><div class="footer-brand"><a class="brand" href="index.html"><span class="brand-mark">♡</span><span>Hands Together</span></a><p>Small acts of care can make a whole community stronger. Find a way to help, or ask your neighbours for support.</p></div><div><div class="footer-title">Explore</div><div class="footer-links"><a href="found.html">Lost & Found</a><a href="volunteer.html">Volunteer opportunities</a><a href="signup.html">Create an account</a></div></div><div><div class="footer-title">Your community</div><div class="footer-links"><a href="login.html">Log in</a><a href="signup.html">Join Hands Together</a><span>Bangladesh</span></div></div></div><div class="footer-bottom"><span>© 2026 Hands Together · Community support, built with care.</span><span>Be kind. Stay safe. Help together.</span></div></div>`;}
document.querySelector('.footer-grid>div:nth-child(2) .footer-links')?.insertAdjacentHTML('beforeend','<a href="/donate">Make a donation</a><a href="/medical-fundraising">Medical fundraising</a><a href="/item-donations">Donate items</a><a href="/requests">Community requests</a><a href="complaint">Send a complaint</a>');
const toastNode=document.querySelector('.toast');let toastTimer;
function toast(message){if(!toastNode)return;toastNode.textContent=message;toastNode.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>toastNode.classList.remove('show'),3400)}
document.querySelector('.menu-toggle')?.addEventListener('click',e=>{const nav=document.querySelector('.nav-links');const open=nav.classList.toggle('open');e.currentTarget.setAttribute('aria-expanded',String(open));e.currentTarget.textContent=open?'×':'☰'});
document.querySelectorAll('[data-toast]').forEach(el=>el.addEventListener('click',e=>{e.preventDefault();toast(el.dataset.toast)}));
document.querySelectorAll('dialog').forEach(d=>{d.addEventListener('click',e=>{if(e.target===d)d.close()});d.querySelectorAll('[data-close-dialog]').forEach(b=>b.addEventListener('click',()=>d.close()))});
document.querySelectorAll('[data-prototype-form]').forEach(form=>form.addEventListener('submit',e=>{e.preventDefault();if(!form.reportValidity())return;toast(form.dataset.success||'Thanks!')}));
async function sendJson(url,payload){const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const data=await response.json().catch(()=>({error:'The server returned an invalid response.'}));if(!response.ok)throw new Error(data.error||'The request could not be completed.');return data}
document.querySelector('#signup-form')?.addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget;if(!form.reportValidity())return;const a=form.querySelector('[name=password]'),b=form.querySelector('[name=confirmPassword]');if(a.value!==b.value){b.setCustomValidity('Passwords do not match.');b.reportValidity();b.setCustomValidity('');return}try{const result=await sendJson('/api/signup',Object.fromEntries(new FormData(form)));toast(`Welcome, ${result.name}! Your account is saved.`);setTimeout(()=>location.href=landingFor(result.accountType),1200)}catch(err){toast(err.message)}});
document.querySelector('#login-form')?.addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget;if(!form.reportValidity())return;try{const result=await sendJson('/api/login',Object.fromEntries(new FormData(form)));toast(`Welcome back, ${result.name}.`);setTimeout(()=>location.href=landingFor(result.accountType),1000)}catch(err){toast(err.message)}});
document.querySelector('[data-forgot]')?.addEventListener('click',()=>toast('Password reset is not connected in this prototype.'));

const reports=[];
const reportGrid=document.querySelector('#report-grid,#found-grid');
const matchGrid=document.querySelector('#potential-matches');
const matchReviewDialog=document.querySelector('#match-review-dialog');
const matchReviewContent=document.querySelector('#match-review-content');
let reportKind='all',reportMatches=[],matchingReports=[],reportsLoaded=false,matchesLoaded=false;
function safe(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function reportContactLinks(report){const message=report.contactable?`<button class="button button-green button-small" type="button" data-message-type="report" data-message-id="${safe(report.id)}" data-message-title="${safe(report.title)}">Message poster</button>`:'';const email=report.contact_email?`<a class="button button-outline button-small" href="mailto:${encodeURIComponent(report.contact_email).replace(/%40/gi,'@')}?subject=${encodeURIComponent(`About your ${report.kind} report: ${report.title}`)}">Email poster</a>`:'';const phone=report.contact_phone?`<a class="button button-outline button-small" href="tel:${safe(report.contact_phone.replace(/[^\d+]/g,''))}">Call poster</a>`:'';return message||email||phone?`<div class="report-contact-actions">${message}${email}${phone}</div>`:'<p class="privacy-note">Poster has not shared public contact details.</p>'}
function formatReportDate(value){return new Date(`${value}T12:00:00`).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})}
function renderReports(){if(!reportGrid)return;const cat=document.querySelector('#report-category,#found-category')?.value||'all',area=document.querySelector('#found-area')?.value||'',q=(document.querySelector('#report-search,#found-search')?.value||'').trim().toLowerCase();const list=reports.filter(r=>(reportKind==='all'||r.kind===reportKind)&&(cat==='all'||cat===''||(cat==='Missing Person'?r.kind==='missing':r.category===cat))&&(!area||r.location.toLowerCase().includes(area.toLowerCase()))&&(!q||`${r.title} ${r.category} ${r.location} ${r.text}`.toLowerCase().includes(q)));reportGrid.innerHTML=list.length?list.map(r=>`<article class="listing-card"><div class="listing-visual"><span class="tag">${r.kind==='missing'?'Missing person':r.kind==='lost'?'Lost item':'Found item'}</span>${r.image_data?`<img src="${safe(r.image_data)}" alt="Photo of ${safe(r.title)}">`:`<span aria-hidden="true">${r.icon}</span>`}</div><div class="listing-body"><div class="eyebrow">${safe(r.category)}</div><h3>${safe(r.title)}</h3><p>${safe(r.text)}</p><div class="card-meta"><span>📍 ${safe(r.location)}</span><span>📅 ${formatReportDate(r.date)}</span></div>${reportContactLinks(r)}</div></article>`).join(''):'<div class="empty-state">No reports match those filters. Try a different search or add a report.</div>';document.querySelector('#found-count')?.replaceChildren(String(list.length));renderMatches()}
function renderMatchReport(report){const kind=report.kind==='lost'?'Lost item':'Found item';const photo=report.image_data?`<img src="${safe(report.image_data)}" alt="Photo of ${safe(report.title)}">`:'';return `<article class="match-review-item">${photo}<span class="tag">${kind}</span><h3>${safe(report.title)}</h3><p><b>${safe(report.category)}</b></p><p>${safe(report.text)}</p><div class="card-meta"><span>📍 ${safe(report.location)}</span><span>📅 ${formatReportDate(report.date)}</span></div>${reportContactLinks(report)}</article>`}
function renderMatches(errorMessage){if(!matchGrid)return;if(errorMessage){matchGrid.innerHTML=`<div class="empty-state">${safe(errorMessage)}</div>`;return}if(!reportsLoaded||!matchesLoaded){matchGrid.innerHTML='<div class="empty-state">Loading possible matches…</div>';return}const reportsById=new Map(reports.map(report=>[report.id,report]));matchingReports=reportMatches.map(match=>({match,lost:reportsById.get(match.lost_id),found:reportsById.get(match.found_id)})).filter(pair=>pair.lost&&pair.found);matchGrid.innerHTML=matchingReports.length?matchingReports.map(({match,lost,found},index)=>`<article class="match-card"><span class="match-icon" aria-hidden="true">⤳</span><div><span class="match-label">POTENTIAL LOST / FOUND PAIR</span><h3>${safe(lost.title)} ↔ ${safe(found.title)}</h3><p>Same category · Same area · ${match.days_apart} day${match.days_apart===1?'':'s'} apart · Similar description</p></div><button class="match-score match-review-button" type="button" data-review-match="${index}">Review</button></article>`).join(''):'<div class="empty-state">No possible lost-and-found matches yet. New reports will be checked automatically.</div>'}
function loadPublicReports(){if(!reportGrid)return Promise.resolve();return fetch('/api/reports').then(response=>{if(!response.ok)throw new Error('Community reports could not be loaded. Please try again.');return response.json()}).then(saved=>{reports.splice(0,reports.length,...saved.map(row=>({...row,icon:row.kind==='missing'?'🧍':row.kind==='lost'?'🔎':'📦'})));reportsLoaded=true;renderReports()})}
function loadReportMatches(){if(!matchGrid)return Promise.resolve();return fetch('/api/report-matches').then(response=>{if(!response.ok)throw new Error('Possible matches could not be loaded. Please try again.');return response.json()}).then(data=>{reportMatches=data.matches;matchesLoaded=true;renderMatches()})}
document.querySelectorAll('[data-report-kind],[data-kind]').forEach(b=>b.addEventListener('click',()=>{reportKind=b.dataset.reportKind||b.dataset.kind;document.querySelectorAll('[data-report-kind],[data-kind]').forEach(x=>x.classList.toggle('active',x===b));renderReports()}));
document.querySelector('#report-category,#found-category')?.addEventListener('change',renderReports);document.querySelector('#report-search,#found-search,#found-area')?.addEventListener('input',renderReports);document.querySelector('#found-area')?.addEventListener('change',renderReports);
matchGrid?.addEventListener('click',event=>{const button=event.target.closest('[data-review-match]');if(!button)return;const pair=matchingReports[Number(button.dataset.reviewMatch)];if(!pair)return;matchReviewContent.innerHTML=`<p class="match-review-note">Compare both reports before deciding whether they refer to the same item. Contact details appear only when the poster chose to share them.</p>${renderMatchReport(pair.lost)}${renderMatchReport(pair.found)}`;matchReviewDialog.showModal()});
const reportDialog=document.querySelector('#report-dialog');document.querySelectorAll('[data-open-report],[data-report]').forEach(b=>b.addEventListener('click',()=>{const raw=b.dataset.openReport||b.dataset.report;const kind=raw.toLowerCase().includes('missing')?'missing':raw.toLowerCase().includes('found')?'found':'lost';const title=document.querySelector('#report-dialog-title,#report-title');if(title)title.textContent=kind==='missing'?'Report a missing person':`Report a ${kind} item`;const warning=document.querySelector('#missing-warning');warning?.classList.toggle('hidden',kind!=='missing');const kindField=document.querySelector('#new-report-kind,#report-form [name=type]');if(kindField)kindField.value=kind;reportDialog?.showModal()}));
document.querySelector('#report-form')?.addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget;if(!form.reportValidity())return;const fd=new FormData(form),kind=fd.get('kind')||fd.get('type');try{const image_data=await imageAsData(form.querySelector('[name=image]')?.files[0]);const result=await sendJson('/api/reports',{kind,title:fd.get('title'),category:fd.get('category'),location:fd.get('location'),date:fd.get('date'),description:fd.get('description'),contactEmail:fd.get('contactEmail'),contactPhone:fd.get('contactPhone'),imageData:image_data});if(kind!=='missing'){reports.unshift({id:result.id,kind,title:fd.get('title'),category:fd.get('category'),location:fd.get('location'),date:fd.get('date'),icon:kind==='lost'?'🔎':'📦',text:fd.get('description'),image_data,contact_email:fd.get('contactEmail'),contact_phone:fd.get('contactPhone')});reportsLoaded=true;renderReports();loadReportMatches().catch(error=>renderMatches(error.message))}form.reset();reportDialog?.close();toast(kind==='missing'?'Saved privately for moderation review.':result.message)}catch(err){toast(err.message)}});
if(reportGrid){reportGrid.innerHTML='<div class="empty-state">Loading community reports…</div>';loadPublicReports().catch(error=>{reportsLoaded=true;reportGrid.innerHTML=`<div class="empty-state">${safe(error.message)}</div>`;renderMatches(error.message)})}
if(matchGrid)loadReportMatches().catch(error=>{matchesLoaded=true;renderMatches(error.message)});

const opportunities=[
 {title:'Pack family food parcels',org:'Neighbourhood Food Circle',category:'Food & Relief',location:'Dhanmondi, Dhaka',date:'2026-10-24',time:'9:00 AM – 12:00 PM',slots:8,icon:'🥬',text:'Sort donated staples and prepare weekly parcels for local families.'},
 {title:'Community blood donor day',org:'Shurokkha Community Clinic',category:'Blood Donation',location:'Mirpur, Dhaka',date:'2026-10-29',time:'10:00 AM – 3:00 PM',slots:5,icon:'🩸',text:'Welcome visitors, guide registration, and support the clinic team.'},
 {title:'Plant trees along the canal',org:'Green Steps Bangladesh',category:'Environment',location:'Uttara, Dhaka',date:'2026-11-07',time:'8:00 AM – 11:00 AM',slots:12,icon:'🌱',text:'Help plant native saplings and keep the riverside clean.'},
 {title:'Saturday reading circle',org:'Alor Pathshala',category:'Education',location:'Mohammadpur, Dhaka',date:'2026-11-14',time:'Every Saturday · 10 AM',slots:4,icon:'📚',text:'Read with children and help them practice conversational English.'},
 {title:'Prepare for monsoon response',org:'Community Ready Network',category:'Disaster relief',location:'Old Dhaka',date:'2026-11-21',time:'9:30 AM – 1:00 PM',slots:10,icon:'⛑️',text:'Sort essential supplies and learn how local response teams coordinate.'},
 {title:'Neighbourhood clean-up',org:'Ward 19 Community Group',category:'Community Cleaning',location:'Banani, Dhaka',date:'2026-11-28',time:'Every last Saturday · 8 AM',slots:15,icon:'🧹',text:'Bring neighbours together to clean shared streets and public spaces.'},
 {title:'Visit and read with elders',org:'Shanti Seniors Centre',category:'Elderly Support',location:'Bashundhara, Dhaka',date:'2026-12-05',time:'First Friday each month · 3 PM',slots:6,icon:'☕',text:'Spend a relaxed afternoon reading, chatting, and listening.'}
];
const oppGrid=document.querySelector('#opportunity-grid,#volunteer-grid');
const volunteerSearch=document.querySelector('#opportunity-search,#volunteer-search');if(volunteerSearch){const searchQuery=new URLSearchParams(location.search).get('search');if(searchQuery)volunteerSearch.value=searchQuery}
function renderOpps(){
 if(!oppGrid)return;
 const cat=document.querySelector('#opportunity-category,#volunteer-category')?.value||'all',q=(document.querySelector('#opportunity-search,#volunteer-search')?.value||'').trim().toLowerCase(),area=document.querySelector('#opportunity-area,#volunteer-area')?.value||'all',sort=document.querySelector('#volunteer-sort')?.value||'soonest';
 const list=opportunities.filter(o=>(cat==='all'||cat===''||o.category===cat)&&(area==='all'||area===''||o.location.toLowerCase().includes(area.toLowerCase()))&&(!q||`${o.title} ${o.org} ${o.location} ${o.text} ${o.category}`.toLowerCase().includes(q)));
 list.sort((a,b)=>sort==='places'?b.slots-a.slots:sort==='name'?a.title.localeCompare(b.title):a.date.localeCompare(b.date));
 document.querySelector('#volunteer-count')?.replaceChildren(String(list.length));
 oppGrid.innerHTML=list.length?list.map(o=>`<article class="listing-card"><div class="listing-visual"><span class="tag">${safe(o.category)}</span><span aria-hidden="true">${o.icon}</span></div><div class="listing-body"><div class="eyebrow">${safe(o.org)}</div><h3>${safe(o.title)}</h3><p>${safe(o.text)}</p><div class="card-meta"><span>📍 ${safe(o.location)}</span><span>📅 ${new Date(`${o.date}T12:00:00`).toLocaleDateString('en-GB',{day:'numeric',month:'short'})}</span><span>🕒 ${safe(o.time)}</span><span>🙋 ${o.slots} places</span></div><button class="button button-small" data-join="${opportunities.indexOf(o)}">Join this activity</button>${o.contactable?` <button class="button button-green button-small" type="button" data-message-type="volunteer-activity" data-message-id="${safe(o.id)}" data-message-title="${safe(o.title)}">Contact organizer</button>`:''}${o.id?` <button class="button button-outline button-small" type="button" data-flag-type="volunteer-activity" data-flag-id="${safe(o.id)}" data-flag-title="${safe(o.title)}">Report</button>`:''}</div></article>`).join(''):'<div class="empty-state">No activities match those filters. Try a different search or clear all filters.</div>';
 const cards=oppGrid.querySelectorAll('.listing-card');
 list.forEach((o,index)=>{
  if(o.contactable)return;
  const joinButton=cards[index]?.querySelector('[data-join]');
  if(!joinButton)return;
  let action;
  if(o.is_owner){
   action=document.createElement('span');
   action.textContent='Your activity';
  }else if(o.messaging_available){
   action=document.createElement('a');
   action.href='/login';
   action.textContent='Log in to contact organizer';
  }else if(o.id){
   action=document.createElement('span');
   action.textContent='Organizer messaging unavailable for this activity';
  }
  if(action){
   action.className='activity-message-note';
   joinButton.insertAdjacentElement('afterend',action);
  }
 });
 oppGrid.querySelectorAll('[data-join]').forEach(b=>b.addEventListener('click',()=>{const o=opportunities[Number(b.dataset.join)];const title=document.querySelector('#join-activity,#join-title');if(title)title.textContent=`${o.title} · ${o.org}`;const summary=document.querySelector('#join-summary');if(summary)summary.textContent=`${o.location} · ${o.time}`;const activityId=document.querySelector('#join-activity-id');if(activityId)activityId.value=o.id||'';document.querySelector('#join-dialog')?.showModal()}))
}
['#opportunity-category','#opportunity-area','#volunteer-category','#volunteer-area','#volunteer-sort'].forEach(sel=>document.querySelector(sel)?.addEventListener('change',renderOpps));document.querySelector('#opportunity-search,#volunteer-search')?.addEventListener('input',renderOpps);document.querySelector('#clear-volunteer-filters')?.addEventListener('click',()=>{['#volunteer-category','#volunteer-area','#volunteer-sort'].forEach(sel=>{const field=document.querySelector(sel);if(field)field.selectedIndex=0});const search=document.querySelector('#volunteer-search');if(search)search.value='';renderOpps()});
document.querySelector('#join-form')?.addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget;if(!form.reportValidity())return;const opportunity=document.querySelector('#join-activity,#join-title')?.textContent||'Volunteer activity';try{const payload={...Object.fromEntries(new FormData(form)),activity:opportunity,activityId:document.querySelector('#join-activity-id')?.value||''};const result=await sendJson('/api/volunteer-signups',payload);form.reset();document.querySelector('#join-dialog')?.close();toast(result.message)}catch(err){toast(err.message)}});renderOpps();
if(oppGrid)fetch('/api/volunteer-activities').then(response=>{if(!response.ok)throw new Error('Could not load approved volunteer activities.');return response.json()}).then(rows=>{opportunities.push(...rows.map(activity=>({...activity,icon:'🤝'})));renderOpps()}).catch(error=>toast(error.message));
document.querySelector('#add-activity-form')?.addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget;if(!form.reportValidity())return;const payload=Object.fromEntries(new FormData(form));payload.slots=Number(payload.slots);try{const result=await sendJson('/api/volunteer-activities',payload);form.reset();toast(result.message)}catch(error){toast(error.message)}});
document.querySelector('#donation-form')?.addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget;if(!form.reportValidity())return;try{const result=await sendJson('/api/donations',Object.fromEntries(new FormData(form)));form.reset();toast(`${result.message} Reference: HT-${String(result.id).padStart(6,'0')}. Track it at /account.`)}catch(err){toast(err.message)}});
document.querySelectorAll('[data-donation-amount]').forEach(button=>button.addEventListener('click',()=>{const amount=document.querySelector('#donation-amount');if(amount){amount.value=button.dataset.donationAmount;amount.focus()}document.querySelectorAll('[data-donation-amount]').forEach(item=>item.classList.toggle('active',item===button))}));
document.querySelector('#missing-person-form')?.addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget;if(!form.reportValidity())return;const formData=new FormData(form);try{const result=await sendJson('/api/reports',{kind:'missing',title:formData.get('title'),category:formData.get('category'),date:formData.get('date'),location:formData.get('location'),description:formData.get('description'),imageData:await imageAsData(form.querySelector('[name=image]')?.files[0])});form.reset();toast(result.message)}catch(err){toast(err.message)}});
document.querySelector('#complaint-form')?.addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget;if(!form.reportValidity())return;try{const result=await sendJson('/api/complaints',Object.fromEntries(new FormData(form)));form.reset();toast(result.message)}catch(err){toast(err.message)}});
document.querySelectorAll('[data-admin-action]').forEach(button=>button.addEventListener('click',async()=>{button.disabled=true;try{const payload=button.dataset.adminAction==='content-flags'?{action:button.dataset.status}:{status:button.dataset.status};await sendJson(`/api/admin/${button.dataset.adminAction}/${button.dataset.id}`,payload);location.reload()}catch(err){button.disabled=false;toast(err.message)}}));
const imageAsData=file=>new Promise((resolve,reject)=>{if(!file)return resolve('');const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(file)});
if(document.body.dataset.adminDashboard){
 const queue=document.createElement('section');
 queue.className='admin-queue';
 queue.id='medical-campaigns';
 queue.innerHTML='<div class="admin-section-head"><p class="eyebrow">MEDICAL FUNDRAISING · PENDING</p><h2>Medical campaigns</h2><p>Review sensitive campaign information and uploaded documents before publication.</p></div><div class="empty-state">Loading medical campaigns…</div>';
 document.querySelector('#support-offers')?.after(queue);
 fetch('/api/admin/medical-campaigns').then(response=>{if(!response.ok)throw new Error('Pending medical campaigns could not be loaded.');return response.json()}).then(items=>{
  queue.innerHTML=`<div class="admin-section-head"><p class="eyebrow">MEDICAL FUNDRAISING · ${items.length} PENDING</p><h2>Medical campaigns</h2><p>Full patient details and documents are private to administrators until a campaign is approved.</p></div>${items.length?items.map(item=>`<article class="admin-item admin-view-item"><div>${item.supporting_image?`<img class="admin-report-photo" src="${safe(item.supporting_image)}" alt="Supporting image for ${safe(item.patient_name)}">`:''}<h3>${safe(item.patient_name)}</h3><p><b>Treatment:</b> ${safe(item.treatment_info)} · <b>Hospital:</b> ${safe(item.hospital_info)}</p><p><b>Goal:</b> ৳${safe(item.required_amount)} · Submitted ${safe(String(item.created_at).slice(0,10))}</p><p>${safe(item.description)}</p>${item.medical_document?`<p><a class="medical-document-link" href="${safe(item.medical_document)}" download="medical-document-${safe(item.id)}">View medical document</a></p>`:''}<p class="admin-member">Submitted by: <b>${safe(item.member_name)}</b> · ${safe(item.member_email)}</p><p class="privacy-note">Patient/guardian public-sharing consent recorded.</p></div><div class="admin-actions"><button data-medical-review data-id="${safe(item.id)}" data-status="published" class="button button-small">Approve &amp; publish</button><button data-medical-review data-id="${safe(item.id)}" data-status="rejected" class="button button-outline button-small">Reject</button></div></article>`).join(''):'<div class="empty-state">No medical campaigns need review.</div>'}`;
 }).catch(error=>{queue.querySelector('.admin-section-head').insertAdjacentHTML('afterend',`<div class="empty-state">${safe(error.message)}</div>`)});
 queue.addEventListener('click',async event=>{
  if(!(event.target instanceof Element))return;
  const button=event.target.closest('[data-medical-review]');
  if(!button)return;
  button.disabled=true;
  try{
   await sendJson(`/api/admin/medical-campaigns/${button.dataset.id}`,{status:button.dataset.status});
   location.reload();
  }catch(error){button.disabled=false;toast(error.message)}
 });
}
document.addEventListener('click',event=>{if(!(event.target instanceof Element))return;const button=event.target.closest('[data-flag-type]');if(!button)return;document.querySelector('#flag-target-type').value=button.dataset.flagType;document.querySelector('#flag-target-id').value=button.dataset.flagId;document.querySelector('#flag-target-title').textContent=button.dataset.flagTitle;document.querySelector('#flag-dialog')?.showModal()});
document.querySelector('#flag-form')?.addEventListener('submit',async event=>{event.preventDefault();const form=event.currentTarget;if(!form.reportValidity())return;try{const result=await sendJson('/api/content-flags',Object.fromEntries(new FormData(form)));form.reset();document.querySelector('#flag-dialog')?.close();toast(result.message)}catch(error){toast(error.message)}});
document.querySelector('[data-open-request]')?.addEventListener('click',()=>document.querySelector('#request-dialog')?.showModal());
document.querySelector('#request-type')?.addEventListener('change',event=>{const type=event.target.value;document.querySelector('#target-amount-field')?.classList.toggle('hidden',type==='materials');document.querySelector('#materials-needed-field')?.classList.toggle('hidden',type==='money')});
document.querySelector('#donation-request-form')?.addEventListener('submit',async event=>{event.preventDefault();const form=event.currentTarget;if(!form.reportValidity())return;try{const payload=Object.fromEntries(new FormData(form));payload.imageData=await imageAsData(document.querySelector('#request-image')?.files[0]);const result=await sendJson('/api/donation-requests',payload);form.reset();document.querySelector('#request-dialog')?.close();toast(result.message)}catch(error){toast(error.message)}});
const supportType=document.querySelector('#support-type');supportType?.addEventListener('change',()=>{const materials=supportType.value==='materials';document.querySelector('#support-amount-field')?.classList.toggle('hidden',materials);document.querySelector('#support-material-field')?.classList.toggle('hidden',!materials)});
document.querySelector('#support-form')?.addEventListener('submit',async event=>{event.preventDefault();const form=event.currentTarget;if(!form.reportValidity())return;try{const payload=Object.fromEntries(new FormData(form));payload.requestId=document.querySelector('#support-request-id').value;payload.imageData=await imageAsData(document.querySelector('#support-image')?.files[0]);const result=await sendJson('/api/donations',payload);form.reset();document.querySelector('#support-dialog')?.close();toast(`${result.message} Reference: HT-${String(result.id).padStart(6,'0')}. Track it at /account.`)}catch(error){toast(error.message)}});
const requestGrid=document.querySelector('#donation-request-grid');
let publicRequests=[],publicVolunteerActivities=[];
const helpCategoryLabels={wheelchairs:'Wheelchairs',clothing:'Clothes',books:'Books',food:'Food',educational_materials:'Educational materials',medical_equipment:'Medical equipment',other:'Other / general support'};
const demoHelpRequests=[
 {id:'sample-wheelchair-request',title:'Manual wheelchair for a neighbor',location:'Mirpur, Dhaka',category:'wheelchairs',request_type:'materials',materials_needed:'One safe, working manual wheelchair with footrests.',description:'A family member needs a wheelchair for daily trips and appointments.',requester_name:'Sample member',target_amount:null,raised_amount:0,is_demo:true},
 {id:'sample-clothing-request',title:'Warm clothes for children',location:'Uttara, Dhaka',category:'clothing',request_type:'materials',materials_needed:'Clean winter jackets and sweaters in children’s sizes.',description:'A local family could use warm clothes before the colder months.',requester_name:'Sample member',target_amount:null,raised_amount:0,is_demo:true},
 {id:'sample-books-request',title:'Books for a reading corner',location:'Mohammadpur, Dhaka',category:'books',request_type:'materials',materials_needed:'Children’s story books and early readers in good condition.',description:'A neighborhood reading group is collecting books for primary-school children.',requester_name:'Sample member',target_amount:null,raised_amount:0,is_demo:true},
 {id:'sample-food-request',title:'Pantry food for a family',location:'Old Dhaka',category:'food',request_type:'materials',materials_needed:'Rice, lentils, cooking oil, and other sealed pantry staples.',description:'A family needs basic food supplies. Please check expiry dates before offering.',requester_name:'Sample member',target_amount:null,raised_amount:0,is_demo:true},
 {id:'sample-education-request',title:'School supplies for students',location:'Keraniganj',category:'educational_materials',request_type:'materials',materials_needed:'Notebooks, pencils, rulers, and school bags.',description:'Learning materials would help local students prepare for the next term.',requester_name:'Sample member',target_amount:null,raised_amount:0,is_demo:true},
 {id:'sample-medical-request',title:'Walking frame for an older adult',location:'Khilgaon, Dhaka',category:'medical_equipment',request_type:'materials',materials_needed:'One adjustable walking frame in safe working condition.',description:'A mobility aid is needed for an older adult recovering at home.',requester_name:'Sample member',target_amount:null,raised_amount:0,is_demo:true}
];
function locationsOverlap(left,right){const a=String(left||'').toLowerCase().split(',').map(part=>part.trim()).filter(Boolean),b=String(right||'').toLowerCase().split(',').map(part=>part.trim()).filter(Boolean);return a.some(part=>b.some(other=>part===other||part.includes(other)||other.includes(part)))}
function renderRequestCards(){
 if(!requestGrid)return;
 const type=document.querySelector('#request-type-filter')?.value||'',location=(document.querySelector('#request-location-filter')?.value||'').trim().toLowerCase();
 const category=document.querySelector('#request-category-filter')?.value||'';
 const rows=publicRequests.filter(item=>(!type||item.request_type===type)&&(!category||item.category===category)&&(!location||String(item.location||'').toLowerCase().includes(location)));
 requestGrid.innerHTML=rows.length?rows.map(item=>{
  const target=Number(item.target_amount)||0,raised=Number(item.raised_amount)||0,progress=target?Math.min(100,Math.round(raised/target*100)):0;
  const matches=[...publicVolunteerActivities,...opportunities].filter(activity=>locationsOverlap(item.location,activity.location)).slice(0,2);
  const suggestions=matches.length?`<div class="request-match"><b>Volunteer opportunities nearby</b><ul>${matches.map(activity=>`<li><a href="/volunteer?search=${encodeURIComponent(activity.location)}">${safe(activity.title)}</a></li>`).join('')}</ul></div>`:'';
  const messageButton=item.contactable?` <button class="button button-green button-small" type="button" data-message-type="donation-request" data-message-id="${safe(item.id)}" data-message-title="${safe(item.title)}">Message requester</button>`:'';
  const sampleTag=item.is_demo?'<span class="sample-listing-tag">SAMPLE</span>':'';
  const actions=item.is_demo?'<p class="privacy-note">Example only; this is not an active request.</p>':`<button class="button button-small" data-support-id="${safe(item.id)}" data-support-title="${safe(item.title)}">Offer support</button>${messageButton} <button class="button button-outline button-small" type="button" data-flag-type="donation-request" data-flag-id="${safe(item.id)}" data-flag-title="${safe(item.title)}">Report</button>`;
  return `<article class="request-card">${item.image_data?`<img src="${safe(item.image_data)}" alt="Support request image">`:'<div class="request-card-placeholder">♡</div>'}<div class="request-card-body"><span class="request-kind">${safe(helpCategoryLabels[item.category]||'Other / general support')}</span>${sampleTag}<span class="request-kind">${safe(item.request_type)} help</span><h3>${safe(item.title)}</h3><p>${safe(item.description)}</p><p class="request-location">📍 ${safe(item.location||'Location not provided')}</p>${target?`<p><b>Target:</b> ৳${safe(target)}</p><div class="request-progress" role="progressbar" aria-label="Reviewed offer progress" aria-valuemin="0" aria-valuemax="${safe(target)}" aria-valuenow="${safe(Math.min(raised,target))}"><span style="width:${progress}%"></span></div><p class="progress-note">Reviewed offers: ৳${safe(raised)} of ৳${safe(target)}. This is not payment confirmation.</p>`:''}${item.materials_needed?`<p><b>Items or materials:</b> ${safe(item.materials_needed)}</p>`:''}<p class="requester-name">Requested by <b>${safe(item.requester_name)}</b></p>${suggestions}${actions}</div></article>`
 }).join(''):'<div class="empty-state">No support requests match those filters. Try another location or request type.</div>';
 requestGrid.querySelectorAll('[data-support-id]').forEach(button=>button.addEventListener('click',()=>{const request=publicRequests.find(item=>String(item.id)===button.dataset.supportId);if(supportType){supportType.value=request?.request_type==='materials'?'materials':'money';supportType.dispatchEvent(new Event('change'))}document.querySelector('#support-request-id').value=button.dataset.supportId;document.querySelector('#support-title').textContent=`Support: ${button.dataset.supportTitle}`;document.querySelector('#support-dialog')?.showModal()}))
}
if(requestGrid){requestGrid.innerHTML='<div class="empty-state">Loading reviewed requests…</div>';fetch('/api/donation-requests').then(response=>{if(!response.ok)throw new Error('Community requests could not be loaded. Please try again.');return response.json()}).then(rows=>{publicRequests=[...rows,...demoHelpRequests];renderRequestCards()}).catch(error=>{publicRequests=demoHelpRequests;renderRequestCards();toast(error.message)});fetch('/api/volunteer-activities').then(response=>{if(!response.ok)throw new Error('Nearby volunteer opportunities could not be loaded. Please try again.');return response.json()}).then(rows=>{publicVolunteerActivities=rows;renderRequestCards()}).catch(error=>toast(error.message));document.querySelector('#request-type-filter')?.addEventListener('change',renderRequestCards);document.querySelector('#request-category-filter')?.addEventListener('change',renderRequestCards);document.querySelector('#request-location-filter')?.addEventListener('input',renderRequestCards);document.querySelector('#clear-request-filters')?.addEventListener('click',()=>{document.querySelector('#request-type-filter').value='';document.querySelector('#request-category-filter').value='';document.querySelector('#request-location-filter').value='';renderRequestCards()})}
const homeRequestGrid=document.querySelector('#home-request-grid');if(homeRequestGrid)fetch('/api/donation-requests').then(response=>{if(!response.ok)throw new Error('Community requests could not be loaded. Please try again.');return response.json()}).then(rows=>{const featured=rows.slice(0,3);homeRequestGrid.innerHTML=featured.length?featured.map(item=>`<article class="request-card">${item.image_data?`<img src="${safe(item.image_data)}" alt="Support request image">`:'<div class="request-card-placeholder">♡</div>'}<div class="request-card-body"><span class="request-kind">${safe(item.request_type)}</span><h3>${safe(item.title)}</h3><p>${safe(item.description)}</p><p class="requester-name">Requested by <b>${safe(item.requester_name)}</b></p><a class="button button-small" href="/requests">View request</a></div></article>`).join(''):'<div class="empty-state">No reviewed requests are available right now. Visit again soon.</div>'}).catch(error=>{homeRequestGrid.innerHTML=`<div class="empty-state">${safe(error.message)}</div>`});
if(page==='donate')document.querySelector('.donation-hero .hero-actions')?.insertAdjacentHTML('beforeend','<a class="button button-outline-light" href="/item-donations">Donate an item</a><a class="button button-outline-light" href="/medical-fundraising">Medical fundraising</a>');
const itemDonationGrid=document.querySelector('#item-donation-grid');
const itemCategoryLabels={clothing:'Clothing',books:'Books',furniture:'Furniture',mobile_phones:'Mobile phones',computers:'Computers',food:'Food',wheelchairs:'Wheelchairs',medical_equipment:'Medical equipment',educational_materials:'Educational materials',other:'Other'};
const demoItemDonations=[
 {id:'sample-clothing',title:'Warm winter clothing bundle',category:'clothing',item_condition:'Clean and gently used',quantity:6,location:'Mirpur, Dhaka',description:'Warm sweaters and jackets in several adult sizes.',is_demo:true},
 {id:'sample-books',title:'Children’s story books',category:'books',item_condition:'Good condition',quantity:12,location:'Mohammadpur, Dhaka',description:'A mixed set of picture books and early readers.',is_demo:true},
 {id:'sample-furniture',title:'Study desk and chair',category:'furniture',item_condition:'Good; minor surface marks',quantity:1,location:'Uttara, Dhaka',description:'A sturdy desk and matching chair, suitable for a student.',is_demo:true},
 {id:'sample-phone',title:'Basic mobile phone',category:'mobile_phones',item_condition:'Working; used',quantity:1,location:'Dhanmondi, Dhaka',description:'Unlocked basic phone with charger. Battery still holds charge.',is_demo:true},
 {id:'sample-computer',title:'Refurbished laptop',category:'computers',item_condition:'Working; refurbished',quantity:1,location:'Bashundhara, Dhaka',description:'Older laptop suitable for study and web browsing; charger included.',is_demo:true},
 {id:'sample-food',title:'Sealed pantry food pack',category:'food',item_condition:'Sealed; expires 2027-03',quantity:5,location:'Old Dhaka',description:'Unopened dry-food packs. Please check the printed expiry date at handoff.',is_demo:true},
 {id:'sample-wheelchair',title:'Folding manual wheelchair',category:'wheelchairs',item_condition:'Good; brakes checked',quantity:1,location:'Farmgate, Dhaka',description:'Folding manual wheelchair with footrests and working brakes.',is_demo:true},
 {id:'sample-medical',title:'Walking frame',category:'medical_equipment',item_condition:'Clean; good condition',quantity:1,location:'Khilgaon, Dhaka',description:'Adjustable-height walking frame with rubber tips.',is_demo:true},
 {id:'sample-education',title:'School learning materials',category:'educational_materials',item_condition:'Unused',quantity:10,location:'Keraniganj',description:'Notebooks, pencils, rulers, and basic classroom supplies.',is_demo:true}
];
let availableItems=demoItemDonations;
function renderItemDonations(){
 if(!itemDonationGrid)return;
 const category=document.querySelector('#item-category-filter')?.value||'',query=(document.querySelector('#item-search')?.value||'').trim().toLowerCase();
 const items=availableItems.filter(item=>(!category||item.category===category)&&(!query||`${item.title} ${item.description} ${item.location} ${item.category}`.toLowerCase().includes(query)));
 document.querySelector('#item-donation-count')?.replaceChildren(String(items.length));
 itemDonationGrid.innerHTML=items.length?items.map(item=>{
  const action=item.is_demo?'<p class="privacy-note">Example only; this is not an active offer.</p>':item.is_owner?`<button class="button button-small" type="button" data-claim-item="${safe(item.id)}">Mark as given</button>`:item.contactable?`<button class="button button-small" type="button" data-message-type="item-donation" data-message-id="${safe(item.id)}" data-message-title="${safe(item.title)}">Message donor</button>`:item.messaging_available?'<a class="button button-small" href="/login">Sign in to contact donor</a>':'';
  const sampleTag=item.is_demo?'<span class="sample-listing-tag">SAMPLE</span>':'';
  const reportButton=item.is_demo?'':`<button class="button button-outline button-small" type="button" data-flag-type="item-donation" data-flag-id="${safe(item.id)}" data-flag-title="${safe(item.title)}">Report</button>`;
  return `<article class="request-card item-donation-card">${item.image_data?`<img src="${safe(item.image_data)}" alt="Photo of ${safe(item.title)}">`:'<div class="request-card-placeholder">♧</div>'}<div class="request-card-body"><span class="request-kind">${safe(itemCategoryLabels[item.category]||'Other')}</span>${sampleTag}<h3>${safe(item.title)}</h3><p><b>Condition:</b> ${safe(item.item_condition)} · <b>Quantity:</b> ${safe(item.quantity)}</p><p>${safe(item.description)}</p><p class="request-location">📍 ${safe(item.location)}</p>${action}${reportButton}</div></article>`
 }).join(''):'<div class="empty-state">No available items match your search. Try another category or check back later.</div>';
 itemDonationGrid.querySelectorAll('[data-claim-item]').forEach(button=>button.addEventListener('click',async()=>{
  button.disabled=true;
  try{
   const result=await sendJson(`/api/item-donations/${button.dataset.claimItem}/claim`,{});
   availableItems=availableItems.filter(item=>String(item.id)!==button.dataset.claimItem);
   renderItemDonations();
   toast(result.message);
  }catch(error){button.disabled=false;toast(error.message)}
 }));
}
if(itemDonationGrid){
 itemDonationGrid.innerHTML='<div class="empty-state">Loading available items…</div>';
 fetch('/api/item-donations').then(response=>{if(!response.ok)throw new Error('Item donations could not be loaded. Please try again.');return response.json()}).then(items=>{availableItems=[...items,...demoItemDonations];renderItemDonations()}).catch(error=>{availableItems=demoItemDonations;renderItemDonations();toast(error.message)});
 document.querySelector('#item-category-filter')?.addEventListener('change',renderItemDonations);
 document.querySelector('#item-search')?.addEventListener('input',renderItemDonations);
 document.querySelector('#clear-item-filters')?.addEventListener('click',()=>{document.querySelector('#item-category-filter').value='';document.querySelector('#item-search').value='';renderItemDonations()});
}
document.querySelector('#item-donation-form')?.addEventListener('submit',async event=>{
 event.preventDefault();
 const form=event.currentTarget;
 if(!form.reportValidity())return;
 try{
  const payload=Object.fromEntries(new FormData(form));
  payload.quantity=Number(payload.quantity);
  payload.imageData=await imageAsData(document.querySelector('#item-donation-image')?.files[0]);
  const result=await sendJson('/api/item-donations',payload);
  form.reset();
  toast(result.message);
 }catch(error){toast(error.message)}
});
const medicalCampaignList=document.querySelector('#medical-campaign-list');
const medicalContributionDialog=document.querySelector('#medical-contribution-dialog');
const demoMedicalCampaigns=[
 {id:'sample-medical-a',patient_display_name:'Sample patient A',treatment_info:'Example surgery and recovery care',hospital_info:'Example Community Hospital (fictional)',required_amount:100000,raised_amount:25000,description:'Illustrative campaign details only. This is not a real patient, medical need, or fundraising campaign.',medical_document:'',supporting_image:'',is_demo:true},
 {id:'sample-medical-b',patient_display_name:'Sample patient B',treatment_info:'Example rehabilitation support',hospital_info:'Demonstration Medical Centre (fictional)',required_amount:50000,raised_amount:10000,description:'This sample demonstrates how a rehabilitation campaign could appear. No real person or funds are represented.',medical_document:'',supporting_image:'',is_demo:true},
 {id:'sample-medical-c',patient_display_name:'Sample patient C',treatment_info:'Example diagnostic and treatment costs',hospital_info:'Fictional Regional Clinic',required_amount:75000,raised_amount:0,description:'Fictional example for previewing the campaign layout; it does not represent a real request for help.',medical_document:'',supporting_image:'',is_demo:true}
];
function renderMedicalCampaigns(campaigns){
 if(!medicalCampaignList)return;
 medicalCampaignList.innerHTML=campaigns.length?campaigns.map(item=>{
  const goal=Number(item.required_amount)||0,raised=Number(item.raised_amount)||0,remaining=Math.max(0,goal-raised);
  const progress=goal?Math.min(100,Math.round(raised/goal*100)):0;
  const image=item.supporting_image?`<img src="${safe(item.supporting_image)}" alt="Supporting image for ${safe(item.patient_display_name)}'s campaign">`:'<div class="request-card-placeholder" aria-hidden="true">♡</div>';
  const documentLink=item.medical_document?`<a class="medical-document-link" href="${safe(item.medical_document)}" download="medical-document-${safe(item.id)}">View medical document</a>`:'';
  const badge=item.is_demo?'<span class="sample-listing-tag">SAMPLE</span>':'<span class="request-kind">Administrator approved</span>';
  const action=item.is_demo?'<p class="privacy-note">Example only; not a real patient, campaign, or support total. Sample campaigns cannot receive contributions.</p>':item.is_owner?'<p class="privacy-note">Your campaign</p>':remaining?`<button class="button button-small" type="button" data-medical-support="${safe(item.id)}" data-medical-patient="${safe(item.patient_display_name)}">Simulate contribution</button>`:'<p class="privacy-note">The simulated campaign goal has been reached.</p>';
  const progressNote=item.is_demo?'Illustrative progress only; no funds have been received.':`Simulated support: ৳${safe(raised)} of ৳${safe(goal)}. No money received.`;
  return `<article class="request-card">${image}<div class="request-card-body">${badge}<h3>Support ${safe(item.patient_display_name)}</h3><p><b>Treatment:</b> ${safe(item.treatment_info)}</p><p><b>Hospital:</b> ${safe(item.hospital_info)}</p><p>${safe(item.description)}</p>${documentLink}<div class="request-progress" role="progressbar" aria-label="${item.is_demo?'Example':'Simulated'} support progress" aria-valuemin="0" aria-valuemax="${goal}" aria-valuenow="${Math.min(raised,goal)}"><span style="width:${progress}%"></span></div><p class="progress-note">${progressNote}</p>${action}</div></article>`;
 }).join(''):'<div class="empty-state">No approved medical campaigns are available yet.</div>';
}
if(medicalCampaignList){
 medicalCampaignList.innerHTML='<div class="empty-state">Loading reviewed campaigns…</div>';
 fetch('/api/medical-campaigns').then(response=>{if(!response.ok)throw new Error('Medical campaigns could not be loaded. Please try again.');return response.json()}).then(campaigns=>renderMedicalCampaigns([...campaigns,...demoMedicalCampaigns])).catch(error=>{renderMedicalCampaigns(demoMedicalCampaigns);toast(error.message)});
}
document.querySelector('#medical-campaign-form')?.addEventListener('submit',async event=>{
 event.preventDefault();
 const form=event.currentTarget;
 if(!form.reportValidity())return;
 try{
  const formData=new FormData(form),payload=Object.fromEntries(formData);
  payload.requiredAmount=Number(payload.requiredAmount);
  payload.publicConsent=formData.get('publicConsent')==='on';
  payload.medicalDocument=await imageAsData(document.querySelector('#medical-document')?.files[0]);
  payload.supportingImage=await imageAsData(document.querySelector('#medical-image')?.files[0]);
  const result=await sendJson('/api/medical-campaigns',payload);
  form.reset();
  toast(result.message);
 }catch(error){toast(error.message)}
});
medicalCampaignList?.addEventListener('click',event=>{
 if(!(event.target instanceof Element))return;
 const button=event.target.closest('[data-medical-support]');
 if(!button)return;
 document.querySelector('#medical-contribution-campaign-id').value=button.dataset.medicalSupport;
 document.querySelector('#medical-contribution-title').textContent=`Support ${button.dataset.medicalPatient}'s campaign`;
 medicalContributionDialog?.showModal();
});
document.querySelector('#medical-contribution-form')?.addEventListener('submit',async event=>{
 event.preventDefault();
 const form=event.currentTarget;
 if(!form.reportValidity())return;
 const campaignId=document.querySelector('#medical-contribution-campaign-id').value;
 try{
  const result=await sendJson(`/api/medical-campaigns/${campaignId}/contributions`,{amount:Number(new FormData(form).get('amount'))});
  form.reset();
  medicalContributionDialog?.close();
  toast(result.message);
  const response=await fetch('/api/medical-campaigns');
  if(!response.ok)throw new Error('The campaign progress could not be refreshed.');
  renderMedicalCampaigns([...(await response.json()),...demoMedicalCampaigns]);
 }catch(error){toast(error.message)}
});
const contributionDonations=document.querySelector('#contribution-donations'),contributionGoals=document.querySelector('#contribution-goals'),contributionItems=document.querySelector('#contribution-items'),contributionFound=document.querySelector('#contribution-found');
if(contributionDonations||contributionGoals||contributionItems||contributionFound)fetch('/api/contributions').then(response=>{if(!response.ok)throw new Error('Contributions could not be loaded. Please try again.');return response.json()}).then(data=>{
 const empty=message=>`<div class="empty-state">${message}</div>`;
 if(contributionDonations)contributionDonations.innerHTML=data.donations.length?data.donations.map(item=>`<article class="contribution-card">${item.image_data?`<img src="${safe(item.image_data)}" alt="Member contribution">`:'<div class="contribution-icon">♡</div>'}<div><span class="request-kind">${safe(item.donation_type)}</span><h3>${item.donation_type==='materials'?safe(item.material_description):`৳${safe(item.amount)} offered`}</h3><p>Shared by <b>${safe(item.member_name)}</b></p></div></article>`).join(''):empty('No accepted support offers have been shared yet.');
 if(contributionGoals)contributionGoals.innerHTML=data.fulfilledRequests.length?data.fulfilledRequests.map(item=>`<article class="contribution-card">${item.image_data?`<img src="${safe(item.image_data)}" alt="Request at its offer target">`:'<div class="contribution-icon">✓</div>'}<div><span class="request-kind">Offer target met</span><h3>${safe(item.title)}</h3><p>৳${safe(item.target_amount)} in reviewed offers for ${safe(item.requester_name)}.</p></div></article>`).join(''):empty('No requests have reached their target in reviewed offers yet.');
 if(contributionItems)contributionItems.innerHTML=data.items.length?data.items.map(item=>`<article class="contribution-card"><div class="contribution-icon">♧</div><div><span class="request-kind">${safe(itemCategoryLabels[item.category]||'Other')} · Quantity ${safe(item.quantity)}</span><h3>${safe(item.title)}</h3><p>${safe(item.location)}</p></div></article>`).join(''):empty('No donated items have been marked as given yet.');
 if(contributionFound)contributionFound.innerHTML=data.foundReports.length?data.foundReports.map(item=>`<article class="contribution-card"><div class="contribution-icon">⌕</div><div><span class="request-kind">Found item</span><h3>${safe(item.title)}</h3><p>${safe(item.location)} · ${safe(item.description)}</p></div></article>`).join(''):empty('No found-item reports have been shared yet.');
}).catch(error=>{const message=`<div class="empty-state">${safe(error.message)}</div>`;[contributionDonations,contributionGoals,contributionItems,contributionFound].filter(Boolean).forEach(node=>node.innerHTML=message)});
fetch('/api/session').then(response=>response.ok?response.json():null).then(user=>{if(!user?.authenticated||user.accountType==='Admin')return;const nav=document.querySelector('.nav-links');if(nav&&!nav.querySelector('a[href="/messages"]'))nav.insertAdjacentHTML('beforeend',`<a href="/messages" class="${page==='messages'?'active':''}">Messages${user.unreadMessages?` <span class="message-unread">${safe(user.unreadMessages)}</span>`:''}</a>`)}).catch(()=>{});
function openPrivateMessage(button){
 let dialog=document.querySelector('#private-message-dialog');
 if(!dialog){
  dialog=document.createElement('dialog');
  dialog.id='private-message-dialog';
  dialog.className='modal';
  dialog.innerHTML='<form id="private-message-form" method="dialog"><div class="modal-head"><div><p class="eyebrow">PRIVATE MESSAGE</p><h2 id="private-message-title">Contact post owner</h2></div><button class="icon-button" type="button" data-close-dialog aria-label="Close">×</button></div><p class="privacy-note">Your message is visible only to you and the post owner. Do not include passwords or payment credentials.</p><div class="form-stack"><label>Message<textarea name="body" rows="5" maxlength="2000" required placeholder="Write a private message…"></textarea></label><button class="button button-green button-full" type="submit">Send message</button></div></form>';
  document.body.append(dialog);
  dialog.addEventListener('click',event=>{if(event.target===dialog)dialog.close()});
  dialog.querySelector('[data-close-dialog]').addEventListener('click',()=>dialog.close());
  dialog.querySelector('form').addEventListener('submit',async event=>{
   event.preventDefault();
   const form=event.currentTarget;
   if(!form.reportValidity())return;
   try{
    await sendJson('/api/messages',{targetType:form.dataset.targetType,targetId:form.dataset.targetId,body:new FormData(form).get('body')});
    location.href='/messages';
   }catch(error){toast(error.message)}
  });
 }
 const form=dialog.querySelector('form');
 form.dataset.targetType=button.dataset.messageType;
 form.dataset.targetId=button.dataset.messageId;
 dialog.querySelector('#private-message-title').textContent=`Message about: ${button.dataset.messageTitle}`;
 form.reset();
 dialog.showModal();
}
document.addEventListener('click',event=>{if(!(event.target instanceof Element))return;const button=event.target.closest('[data-message-type]');if(button)openPrivateMessage(button)});
document.querySelectorAll('[data-reply-form]').forEach(form=>form.addEventListener('submit',async event=>{
 event.preventDefault();
 if(!form.reportValidity())return;
 const payload=Object.fromEntries(new FormData(form));
 try{await sendJson('/api/messages',payload);location.reload()}catch(error){toast(error.message)}
}));
