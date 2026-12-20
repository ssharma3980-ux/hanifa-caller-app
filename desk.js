
const $=id=>document.getElementById(id),box=$('box'),states=['All','Review','Approved','Returned','Paid'],money=n=>'₹'+Number(n).toLocaleString('en-IN'),esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');

let records=[],filter=0,query='',totals=[],actor={},busy=false;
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
    records=data.records;totals=data.totals;actor=data.actor;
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
$('filters').innerHTML=states.map((s,i)=>'<button class="'+(filter===i?'on':'')+'" onclick="filter='+i+';render()">'+s+'</button>').join('')+'<input class=push type=search aria-label="Search student or class" placeholder="Search student or class" value="'+esc(query)+'" oninput="query=this.value;rows()">';rows()}
function rows(){
let items=records.map((r,i)=>filter&&r.status!==filter||!(r.name+' '+r.grade).toLowerCase().includes(query.trim().toLowerCase())?'':`<article class=entry><div class=name><span class=avatar style="background:${['#e1efe7','#faebd9','#e8e9fa'][i%3]}">${esc(r.name.split(/\s+/).map(x=>x[0]).join('').slice(0,2))}</span><b>${esc(r.name)}<small>Class ${esc(r.grade)} ${r.photo?' · Photo attached':''}</small></b></div><b>${money(r.amount)}</b><small>${new Date(r.date+'T12:00').toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'numeric'})}</small><span class="tag ${states[r.status]}">${states[r.status]}</span><button onclick="show(${i})">${['','Review','Reminder','Correct','View'][r.status]} →</button></article>`).join('');
$('list').innerHTML=items?'<div class=head><span>Student</span><span>Fee amount</span><span>Due date</span><span>Status</span><span>Action</span></div>'+items:'<p class=empty>No matching records</p>'}
function modal(title,body){stopVoice();box.innerHTML='<button style="float:right" aria-label="Close" onclick="box.close()">×</button><h2>'+title+'</h2>'+body;if(!box.open)box.showModal();box.scrollTop=0}

function edit(i=-1){
let r=records[i]||{};modal(i<0?'Add fee record':'Correct record',`<small>Enter the details and attach a fee slip if needed.</small><form id=form><label>Student name<input required pattern=".*\\S.*" maxlength=60 name=student value="${esc(r.name||'')}"></label><label>Class and section<input required pattern=".*\\S.*" name=grade maxlength=12 placeholder="8 A" value="${esc(r.grade||'')}"></label><label>Fee amount (₹)<input type=number min=1 max=9999999 required name=amount value="${r.amount||''}"></label><label>Due date<input type=date min=2000-01-01 max=2100-12-31 required name=date value="${r.date||''}"></label><label>Fee slip photo · optional<input type=file accept="image/jpeg,image/png,image/webp" id=photo></label><img alt="Slip preview" id=preview style="display:none"><small id=err></small><div class=row><button class=primary id=save>Submit for review</button><button type=button onclick="box.close()">Cancel</button></div></form>`);
let photo=r.photo||'',preview=$('preview'),save=$('save'),err=$('err');if(photo){preview.src=photo;preview.style.display='block'}
$('photo').onchange=async e=>{let f=e.target.files[0];if(!f)return;save.disabled=true;err.textContent='';try{if(f.size>8000000||!['image/jpeg','image/png','image/webp'].includes(f.type))throw Error();let img=await createImageBitmap(f),c=document.createElement('canvas'),scale=Math.min(1,1400/Math.max(img.width,img.height));c.width=img.width*scale;c.height=img.height*scale;c.getContext('2d').drawImage(img,0,0,c.width,c.height);img.close();photo=c.toDataURL('image/jpeg',.86);preview.src=photo;preview.style.display='block'}catch{err.textContent='Choose a valid JPG, PNG or WebP under 8 MB.';e.target.value=''}finally{save.disabled=false}};
$('form').onsubmit=e=>{e.preventDefault();if(save.disabled)return;let f=new FormData(e.target),data={name:f.get('student').trim(),grade:f.get('grade').trim(),amount:+f.get('amount'),date:f.get('date'),photo,status:1};commit({...data,id:r.id,revision:r.revision,keepPhoto:!!photo&&photo===r.photo})}}
function change(i,status){let r=records[i];if(status===3){let reason=prompt('What needs correcting?');if(!reason?.trim())return;r.reason=reason.trim()}if(status===4&&!confirm('Mark this fee as paid and stop reminders?'))return;commit({id:r.id,revision:r.revision,status,reason:r.reason})}
function show(i){let r=records[i];modal(states[r.status]+' • '+money(r.amount),`<p><b>${esc(r.name)}</b> · Class ${esc(r.grade)}<br>Due ${esc(r.date)}</p>${r.photo?'<img alt="Fee slip" src="'+r.photo+'">':'<small>No photo attached</small>'}`+[
'',`<p>Check the name, amount and date against the fee record before approving.</p><div class=row><button class=primary onclick="change(${i},2)">Approve</button><button onclick="change(${i},3)">Return for correction</button></div>`,
`<label>Reminder language<select id=lang onchange="draft(${i})"><option value=en-IN>English</option><option value=hi-IN>हिन्दी</option><option value=gu-IN>ગુજરાતી</option></select></label><label>WhatsApp draft<textarea id=msg></textarea></label><small>Copy the draft into WhatsApp. No messages or calls are sent automatically.</small><div class=row><button class=primary onclick="copyText()">Copy draft</button></div><p id=notice role=status></p>
<hr><b>ElevenLabs · Hindi voice reminder</b>
<small id=voiceName></small><p id=scriptText lang=hi></p>
<button id=listen onclick="speak(${r.id})">▶ Play school recording</button>
<audio controls hidden id=player style="width:100%"></audio>
<small id=voiceStatus role=status>The same Hindi recording plays for every approved record, independent of the WhatsApp language.</small><div class=row><button onclick="change(${i},4)">Mark paid</button><button onclick="edit(${i})">Edit & resubmit</button></div>`,
`<p>${esc(r.reason)}</p><button class=primary onclick="edit(${i})">Correct details</button>`,'<p>This fee is settled. Reminders are off.</p>'][r.status]);if(r.status===2){
  draft(i);
  const script=$('scriptText'), name=$('voiceName');
  api('/voice').then(v=>{script.textContent=v.prompt;name.textContent=v.voice_name})
    .catch(e=>script.textContent=e.message)
}
if(actor.role!=='reviewer'){
  box.querySelectorAll('button[onclick^="change"]').forEach(b=>b.remove());
  if(r.status===1)box.querySelector('p:last-of-type').textContent='Awaiting reviewer approval.'
}}
function draft(i){let r=records[i],d=new Date(r.date+'T12:00').toLocaleDateString($('lang').value,{dateStyle:'long'}),a=money(r.amount);$('msg').value=[`Assalamu Alaikum, this is a reminder from Hanifa School. The fee for ${r.name} is ${a}, due on ${d}. If already paid, please disregard this message. Thank you.`,`अस्सलामु अलैकुम। हनीफा स्कूल से फीस का रिमाइंडर है। ${r.name} की फीस ${a} है। भुगतान की अंतिम तारीख ${d} है। यदि भुगतान हो चुका है तो कृपया इस संदेश को अनदेखा करें। धन्यवाद।`,`અસ્સલામુ અલૈકુમ, હનીફા સ્કૂલ તરફથી યાદ અપાવીએ છીએ કે ${r.name}ની ફી ${a} છે. ફી ભરવાની છેલ્લી તારીખ ${d} છે. જો ફી ભરી દીધી હોય તો આ સંદેશ અવગણશો. આભાર.`][$('lang').selectedIndex]}
async function copyText(){let m=$('msg'),n=$('notice');try{await navigator.clipboard.writeText(m.value);n.textContent='Draft copied.'}catch{m.select();n.textContent='Text selected. Choose Copy on your device.'}}
let audioURL;
function stopVoice(){
  const player=$('player');
  if(player){player.pause();player.removeAttribute('src')}
  if(audioURL)URL.revokeObjectURL(audioURL);
  audioURL=null;
}
box.onclose=stopVoice;
async function speak(id){
  const player=$('player'),button=$('listen'),status=$('voiceStatus');
  button.disabled=true;
  try{
    const res=await fetch('/voice/'+id);
    if(res.status===401){signedOut();return}
    if(!res.ok)throw Error((await res.json()).detail);
    const blob=await res.blob();
    if(!box.open||player!==$('player'))return;
    audioURL=URL.createObjectURL(blob);
    player.src=audioURL;
    player.hidden=false;button.hidden=true;
    status.textContent='Saved school recording · No call placed';
    player.onerror=()=>{status.textContent='Unable to play this MP3. Check the installed recording.'};
    try{await player.play()}catch{status.textContent='Press play in the audio controls.'}
  }catch(e){status.textContent=e.message;button.disabled=false}
}
refresh()
