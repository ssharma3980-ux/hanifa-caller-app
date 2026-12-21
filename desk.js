
const $=id=>document.getElementById(id),box=$('box'),states=['All','Review','Approved','Returned','Paid'],money=n=>'₹'+Number(n).toLocaleString('en-IN'),esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');

let calling=[],records=[],filter=0,query='',totals=[],actor={},busy=false;
const main=document.querySelector('main');
function signedOut(){
  main.hidden=true;box.close();box.innerHTML='';records=[];query='';filter=0;
  ['list','stats','filters','late'].forEach(k=>$(k).replaceChildren());
  $('who').textContent='Staff portal';$('signin').hidden=false
}
async function api(url,body){
  const res=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json','X-Fee-Desk':'1'},body:JSON.stringify(body)}:{});
  if(res.status===401)signedOut();
  const data=await res.json().catch(()=>({detail:'Check the file size and server connection.'}));
  if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:'Request failed');
  return data
}
async function refresh(){
  try{
    const data=await api('/fees');
    calling=data.calling;records=data.records;totals=data.totals;actor=data.actor;$('studioButton').hidden=actor.role!=='reviewer';
    $('who').textContent=actor.login+' · '+actor.role;
    $('late').textContent=money(totals[4])+' approved and overdue';
    $('signin').hidden=true;main.hidden=false;render()
  }catch(e){if(main.hidden){signedOut();$('error').textContent=e.message}else alert(e.message)}
}
$('login').onsubmit=async e=>{
  e.preventDefault();
  try{await api('/login',Object.fromEntries(new FormData(e.target)));e.target.reset();$('error').textContent='';await refresh()}
  catch(err){$('error').textContent=err.message}
};
async function logout(){
  try{await api('/logout',{});signedOut()}catch(e){alert(e.message)}
}
async function commit(data){
  if(busy)return;
  busy=true;
  try{await api('/fees',data);box.close();query='';filter=0;await refresh()}
  catch(e){alert(e.message)}finally{busy=false}
}
function render(){
$('stats').innerHTML=['Outstanding','Awaiting review','Approved','Paid'].map((s,i)=>'<article><small>'+s+'</small><b>'+(i?totals[i]:money(totals[0]))+'</b></article>').join('');
$('filters').innerHTML=states.map((s,i)=>'<button class="'+(filter===i?'on':'')+'" onclick="filter='+i+';render()">'+s+'</button>').join('')+'<input class=push type=search aria-label="Search name, class or phone" placeholder="Search name, class or phone" value="'+esc(query)+'" oninput="query=this.value;rows()">';rows()}
function rows(){
let items=records.map((r,i)=>filter&&r.status!==filter||!(r.name+' '+r.grade+' '+r.phone).toLowerCase().includes(query.trim().toLowerCase())?'':`<article class=entry><div class=name><span class=avatar style="background:${['#e1efe7','#faebd9','#e8e9fa'][i%3]}">${esc(r.name.split(/\s+/).map(x=>x[0]).join('').slice(0,2))}</span><b>${esc(r.name)}<small>Class ${esc(r.grade)} ${r.photo?' · Photo attached':''}${r.plan||r.attempt||r.blocked?' · '+esc(callLabel(r)):''}</small>${r.phone?(r.status===2?dial(r.phone):'<small>'+esc(r.phone)+'</small>'):''}</b></div><b>${money(r.amount)}</b><small>${new Date(r.date+'T12:00').toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'numeric'})}</small><span class="tag ${states[r.status]}">${states[r.status]}</span><button onclick="show(${i})">${['','Review','Reminder','Correct','View'][r.status]} →</button></article>`).join('');
$('list').innerHTML=items?'<div class=head><span>Student</span><span>Fee amount</span><span>Due date</span><span>Status</span><span>Action</span></div>'+items:'<p class=empty>No matching records</p>'}
function modal(title,body){stopVoice();box.innerHTML='<button style="float:right" aria-label="Close" onclick="box.close()">×</button><h2>'+title+'</h2>'+body;if(!box.open)box.showModal();box.scrollTop=0}

function edit(i=-1){
let r=records[i]||{};modal(i<0?'Add fee record':'Correct record',`<small>Enter the details and attach a fee slip if needed.</small><form id=form><label>Student name<input required pattern=".*\\S.*" maxlength=60 name=student value="${esc(r.name||'')}"></label><label>Class and section<input required pattern=".*\\S.*" name=grade maxlength=12 placeholder="8 A" value="${esc(r.grade||'')}"></label>${phoneInput(r.phone)}<label>Fee amount (₹)<input type=number min=1 max=9999999 required name=amount value="${r.amount||''}"></label><label>Due date<input type=date min=2000-01-01 max=2100-12-31 required name=date value="${r.date||''}"></label><label>Fee slip photo · optional<input type=file accept="image/jpeg,image/png,image/webp" id=photo></label><img alt="Slip preview" id=preview style="display:none"><small id=err></small><div class=row><button class=primary id=save>Submit for review</button><button type=button onclick="box.close()">Cancel</button></div></form>`);
let photo=r.photo||'',preview=$('preview'),save=$('save'),err=$('err');if(photo){preview.src=photo;preview.style.display='block'}
$('photo').onchange=async e=>{let f=e.target.files[0];if(!f)return;save.disabled=true;err.textContent='';try{if(f.size>8000000||!['image/jpeg','image/png','image/webp'].includes(f.type))throw Error();let img=await createImageBitmap(f),c=document.createElement('canvas'),scale=Math.min(1,1400/Math.max(img.width,img.height));c.width=img.width*scale;c.height=img.height*scale;c.getContext('2d').drawImage(img,0,0,c.width,c.height);img.close();photo=c.toDataURL('image/jpeg',.86);preview.src=photo;preview.style.display='block'}catch{err.textContent='Choose a valid JPG, PNG or WebP under 8 MB.';e.target.value=''}finally{save.disabled=false}};
$('form').onsubmit=e=>{e.preventDefault();if(save.disabled)return;let f=new FormData(e.target),data={phone:normalized($('phone').value),name:f.get('student').trim(),grade:f.get('grade').trim(),amount:+f.get('amount'),date:f.get('date'),photo,status:1};commit({...data,id:r.id,revision:r.revision,keepPhoto:!!photo&&photo===r.photo})}}
function change(i,status){let r=records[i];if(status===3){let reason=prompt('What needs correcting?');if(!reason?.trim())return;r.reason=reason.trim()}if(status===4&&!confirm('Mark this fee as paid and stop reminders?'))return;commit({id:r.id,revision:r.revision,status,reason:r.reason})}
function callLabel(r){
  if(r.outcome)return 'Voice result · '+r.outcome.replaceAll('_',' ')+(r.blocked?' · Blocked':'');
  if(r.blocked)return 'Calls blocked';
  if(r.attempt)return 'Number on due date · '+r.attempt;
  if(!r.plan)return 'Off';
  const time=new Date().toLocaleString('sv-SE',{timeZone:'Asia/Kolkata'});
  if(time.slice(0,10)>r.date||(time.slice(0,10)===r.date&&Number(time.slice(11,13))>=17))return 'Call window ended';
  return (calling.includes(r.plan)?'Scheduled':'Paused · provider offline')+' · '+r.plan.toUpperCase()
}
function schedulePanel(i){
  const r=records[i];
  if(!/^\+91[6-9][0-9]{9}$/.test(r.phone))return '';
  const canEdit=actor.role==='reviewer'&&!r.blocked;
  const enable=canEdit&&!r.attempt&&r.status===2&&!r.plan;
  return `<div style="margin:16px 0;padding:14px;border-radius:14px;background:#edf5ee">
    <b>Due-date voice call</b><p>${esc(callLabel(r))} · ${esc(r.date)}</p>
    <small>10 AM–5 PM IST · One attempt per number on the due date. Exotel plays the school's configured greeting. This is separate from local playback.</small>
    ${enable?`<label>Call language<select id=callLanguage>${[['hi','Hindi'],['gu','Gujarati'],['en','English']].map(([l,t])=>'<option value="'+l+'">'+t+(calling.includes(l)?' · Live':' · Paused')+'</option>').join('')}</select></label>
    <label>Consent reference<input id=consentRef maxlength=100 placeholder="School consent record ID"></label>
    <label><input id=agreed type=checkbox style="width:auto"> I verified this number and the parent’s consent for automated fee reminder calls.</label>
    <button class=primary onclick="planCall(${i},'enable')">Schedule call</button>`:''}
    ${canEdit&&r.plan&&!r.attempt?`<button onclick="planCall(${i},'cancel')">Cancel scheduled call</button>`:''}
    ${canEdit?`<button style="margin-top:8px" onclick="planCall(${i},'block')">Opt out this number</button>`:''}
  </div>`
}
async function planCall(i,action){
  const r=records[i],body={id:r.id,revision:r.revision,action};
  if(action==='enable'){
    body.language=$('callLanguage').value;body.consent=$('agreed').checked;
    body.reference=$('consentRef').value.trim();
    if(!body.consent||!body.reference)return alert('Confirm consent and enter its reference.');
    const mode=calling.includes(body.language)?'A live call may start during the due-date window.':'Paused until the provider is enabled. It may then call automatically on the due date.';
    if(!confirm('Schedule '+r.phone+' for '+r.date+'? '+mode))return;
  }
  if(action==='block'&&!confirm('Block future automated reminders for '+r.phone+' across all records?'))return;
  try{await api('/schedule',body);box.close();await refresh()}catch(e){alert(e.message)}
}
function show(i){let r=records[i];modal(states[r.status]+' • '+money(r.amount),`<p><b>${esc(r.name)}</b> · Class ${esc(r.grade)}<br>Due ${esc(r.date)}<br>${r.phone?(r.status===2?dial(r.phone):'Parent · '+esc(r.phone)):'No parent number saved'}</p>${r.photo?'<img alt="Fee slip" src="'+r.photo+'">':'<small>No photo attached</small>'}`+[
'',`<p>Check the name, amount and date against the fee record before approving.</p><div class=row><button class=primary onclick="change(${i},2)">Approve</button><button onclick="change(${i},3)">Return for correction</button></div>`,
`<label>Reminder language<select id=lang onchange="draft(${i})"><option value=en-IN>English</option><option value=hi-IN>हिन्दी</option><option value=gu-IN>ગુજરાતી</option></select></label><label>WhatsApp draft<textarea id=msg></textarea></label><small>Copy the draft into WhatsApp. WhatsApp drafts are copied manually.</small><div class=row><button class=primary onclick="copyText()">Copy draft</button></div><p id=notice role=status></p>
${schedulePanel(i)}${voicePanel(r.id)}<div class=row><button onclick="change(${i},4)">Mark paid</button><button onclick="edit(${i})">Edit & resubmit</button></div>`,
`<p>${esc(r.reason)}</p><button class=primary onclick="edit(${i})">Correct details</button>`,'<p>This fee is settled. Reminders are off.</p>'+schedulePanel(i)][r.status]);if(r.status===2){
  draft(i);
}
if(actor.role!=='reviewer'){
  box.querySelectorAll('button[onclick^="change"]').forEach(b=>b.remove());
  if(r.status===1)box.querySelector('p:last-of-type').textContent='Awaiting reviewer approval.'
}}
function draft(i){voiceInfo();let r=records[i],d=new Date(r.date+'T12:00').toLocaleDateString($('lang').value,{dateStyle:'long'}),a=money(r.amount);$('msg').value=[`Assalamu Alaikum, this is a reminder from Hanifa School. The fee for ${r.name} is ${a}, due on ${d}. If already paid, please disregard this message. Thank you.`,`अस्सलामु अलैकुम। हनीफा स्कूल से फीस का रिमाइंडर है। ${r.name} की फीस ${a} है। भुगतान की अंतिम तारीख ${d} है। यदि भुगतान हो चुका है तो कृपया इस संदेश को अनदेखा करें। धन्यवाद।`,`અસ્સલામુ અલૈકુમ, હનીફા સ્કૂલ તરફથી યાદ અપાવીએ છીએ કે ${r.name}ની ફી ${a} છે. ફી ભરવાની છેલ્લી તારીખ ${d} છે. જો ફી ભરી દીધી હોય તો આ સંદેશ અવગણશો. આભાર.`][$('lang').selectedIndex]}
async function copyText(){let m=$('msg'),n=$('notice');try{await navigator.clipboard.writeText(m.value);n.textContent='Draft copied.'}catch{m.select();n.textContent='Text selected. Choose Copy on your device.'}}
function normalized(value){
  const n=value.replace(/[ ()-]/g,'');
  if(/^[6-9][0-9]{9}$/.test(n))return '+91'+n;
  if(/^0[6-9][0-9]{9}$/.test(n))return '+91'+n.slice(1);
  if(/^91[6-9][0-9]{9}$/.test(n))return '+'+n;
  return /^\+[1-9][0-9]{7,14}$/.test(n)?n:''
}
function phoneInput(value=''){
  return `<label>Parent phone number<input id=phone type=tel inputmode=tel maxlength=30 placeholder="10 digits or +country code" value="${esc(value)}" oninput="checkPhone()"></label>
  <button type=button onclick="pickNumber()">Choose from contacts</button>
  <select hidden aria-label="Select phone number" id=numbers onchange="setNumber(this.value)"></select>
  <small id=phoneHelp role=status>Check the number before dialing. Indian mobile numbers default to +91.</small>`
}
function checkPhone(){
  const phone=$('phone'), num=normalized(phone.value);
  phone.setCustomValidity(phone.value.trim()&&!num?'Enter a valid mobile number or include the country code.':'');
  if($('dialNow'))$('dialNow').innerHTML=num?dial(num):'';
  $('phoneHelp').textContent=num?'Selected number: '+num:'Use 10 Indian mobile digits or include the country code.'
}
function setNumber(number){$('phone').value=number;checkPhone()}
async function pickNumber(){
  const help=$('phoneHelp'),select=$('numbers');
  if(!navigator.contacts?.select||!window.isSecureContext){
    help.textContent='Contact access unavailable here. Paste or type the number, or try Chrome on Android over HTTPS.';return
  }
  try{
    const [person]=await navigator.contacts.select(['tel'],{multiple:false});
    if(!person||help!==$('phoneHelp'))return;
    const list=[...new Set((person.tel||[]).map(normalized).filter(Boolean))];
    select.hidden=true;select.replaceChildren();
    if(!list.length){setNumber('');help.textContent='No supported number found. Enter it manually.';return}
    if(list.length===1){setNumber(list[0]);return}
    setNumber('');select.hidden=false;
    select.add(new Option('Select a number',''));
    list.forEach(n=>select.add(new Option(n,n)));
    help.textContent='Choose the correct parent number.'
  }catch{help.textContent='No contact selected. You can enter the number manually.'}
}
function dial(number){
  const n=normalized(number);
  if(!n)return '';
  const link=`<a class="dial" href="tel:${n}" aria-label="Dial ${n}">☎ Dial ${n}</a>`;
  if(!/Android/i.test(navigator.userAgent||''))return link;
  const uri=`intent://number/${n}#Intent;scheme=hanifacaller;package=in.hanifa.feedesk;end`;
  return link+` <a class="dial" style="background:#19475a" href="${uri}" aria-label="Open Hanifa Caller for ${n}">Open Hanifa Caller</a>`;
}
function quickDial(){
  modal('Quick dial',phoneInput()+'<div id=dialNow class=row></div><p>Dial opens your phone app. On Android, choose Open Hanifa Caller if installed, then tap Call parent to speak directly. Quick dial does not save this number.</p>')
}
let audioURL,requestId=0;
function stopVoice(){
  requestId++;
  const player=$('player');
  if(player){player.pause();player.removeAttribute('src');player.hidden=true}
  if(audioURL)URL.revokeObjectURL(audioURL);
  audioURL=null;
}
box.onclose=stopVoice;
function voicePanel(key){
  return `<hr><b>School recording</b>
  <small id=voiceName></small><p id=scriptText></p>
  <button type=button id=listen onclick="speak(${key})">▶ Play recording</button>
  <audio controls hidden id=player style="width:100%"></audio>
  <small id=voiceStatus role=status></small>`
}
function studio(){
  modal('School recordings',`<label>Language<select id=lang onchange="voiceInfo()"><option value=hi-IN>हिन्दी</option><option value=gu-IN>ગુજરાતી</option><option value=en-IN>English</option></select></label>
  ${voicePanel(0)}
  <label>Replace with your recording<input id=track type=file accept=".mp3,.wav" onchange="previewTrack()"></label>
  <small>Use a recording you have permission to share. No student details. MP3 or WAV, 1–60 seconds, up to 2.9 MB.</small>
  <div class=row><button class=primary id=storeTrack disabled onclick="saveTrack()">Save for this language</button></div>`);
  voiceInfo()
}
async function voiceInfo(){
  stopVoice();
  const lang=$('lang').value.slice(0,2), script=$('scriptText'), name=$('voiceName');
  const current=requestId;
  if($('track')){$('track').value='';$('storeTrack').disabled=true}
  $('listen').hidden=false;
  $('voiceStatus').textContent='Local playback only. No call is placed.';
  script.textContent='';name.textContent='';
  try{
    const data=await api('/voice');
    if(current!==requestId)return;
    script.lang=lang;script.textContent=data[lang].prompt;name.textContent=data[lang].source
  }catch(e){name.textContent=e.message}
}
function playBlob(blob){
  const player=$('player'), status=$('voiceStatus');
  audioURL=URL.createObjectURL(blob);
  player.src=audioURL;player.hidden=false;$('listen').hidden=true;
  player.onerror=()=>{status.textContent='Audio unavailable. Check the recording.'}
}
async function speak(id){
  stopVoice();
  const current=requestId,status=$('voiceStatus'),code=$('lang').value.slice(0,2);
  status.textContent='Preparing local audio…';
  try{
    const res=await fetch('/voice/'+id+'?lang='+code);
    if(res.status===401){signedOut();return}
    if(!res.ok)throw Error((await res.json()).detail);
    const blob=await res.blob();
    if(!box.open||current!==requestId)return;
    playBlob(blob);status.textContent='Local playback only.';
    try{await $('player').play()}catch{status.textContent='Press play in the audio controls.'}
  }catch(e){if(current===requestId)status.textContent=e.message}
}
function previewTrack(){
  stopVoice();
  const file=$('track').files[0];
  $('storeTrack').disabled=true;$('listen').hidden=false;
  if(!file||file.size>2900000||!/[.](wav|mp3)$/i.test(file.name)){
    $('voiceStatus').textContent='Choose MP3 or WAV under 2.9 MB.';return
  }
  playBlob(file);$('storeTrack').disabled=false;
  $('voiceStatus').textContent='Preview the selected recording before saving.'
}
async function saveTrack(){
  const file=$('track').files[0],lang=$('lang'),code=lang.value.slice(0,2),btn=$('storeTrack'),status=$('voiceStatus'),track=$('track');
  if(!file||!confirm('Replace the '+lang.selectedOptions[0].text+' recording for all staff?'))return;
  btn.disabled=lang.disabled=track.disabled=true;
  try{
    const audio=await new Promise((resolve,reject)=>{
      const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);
      reader.onerror=()=>reject(Error('Cannot read file'));reader.readAsDataURL(file)
    });
    await api('/recording/'+code,{audio,format:file.name.split('.').pop().toLowerCase()});
    if(lang===$('lang')&&box.open){await voiceInfo();status.textContent='Saved. Play to verify.'}
  }catch(e){status.textContent=e.message;btn.disabled=false}
  finally{lang.disabled=track.disabled=false}
}
refresh()
