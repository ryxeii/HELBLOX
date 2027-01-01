const $=s=>document.querySelector(s),all=s=>document.querySelectorAll(s)
const lang=document.documentElement.lang,fr=lang==='fr'
let pref
try{pref=localStorage.getItem('hb-language')}catch{}
if(!fr && !location.search.includes('lang=en') && (pref==='fr'||(!pref&&navigator.language.startsWith('fr'))))location.replace(new URL('fr/'+location.hash,document.baseURI))
all('.langs a').forEach(a=>a.onclick=()=>{
 try{localStorage.setItem('hb-language',a.lang)}catch{}
 if(a.lang==="en")a.search="?lang=en"
 a.hash=location.hash
})
const menu=$('#menu'),links=$('#links')
function toggle(on){links.classList.toggle('open',on);menu.setAttribute('aria-expanded',on)}
menu.onclick=()=>toggle(!links.classList.contains('open'))
document.addEventListener('click',e=>{if(!menu.contains(e.target))toggle(false)})
document.addEventListener('keydown',e=>{if(e.key==='Escape')toggle(false)})
for(const gallery of all('.gallery')){
 const img=gallery.lastElementChild
 for(const button of gallery.querySelectorAll('button'))button.onclick=()=>{
 gallery.querySelector('[aria-pressed=true]').setAttribute('aria-pressed',false)
 button.setAttribute('aria-pressed',true)
 img.src=button.dataset.src||'Theme-'+button.dataset.theme+'.webp'
 img.alt=button.dataset.theme?button.textContent:button.firstChild.textContent
 }
}
$('#copy').onclick=async()=>{
 const url=$('.actions a').href
 try{await navigator.clipboard.writeText(url);$('#result').textContent=fr?'Lien copié !':'Link copied!'}
 catch{prompt(fr?'Copiez ce lien':'Copy this link',url)}
}
function show(data){
 if(!data||!/^v?\d+\.\d+$/.test(data.tag_name)||data.prerelease||data.draft)return
 const size=data.assets.find(a=>a.name==='HELBLOX_Portable.zip')?.size
 if(!size||!Date.parse(data.published_at))return
 $('#ver').textContent=data.tag_name.replace(/^v/,'')
 $('#size').textContent=(size/1e6).toLocaleString(lang,{minimumFractionDigits:2,maximumFractionDigits:2})+(fr?' Mo':' MB')
 $('#size').title=size.toLocaleString(lang)+(fr?' octets':' bytes')
 $('time').dateTime=data.published_at
 $('time').textContent=new Date(data.published_at).toLocaleDateString(lang,{dateStyle:'medium',timeZone:'UTC'})
}
try{show(JSON.parse(localStorage.getItem('hb-stable')))}catch{}
fetch('https://api.github.com/repos/ryxeii/HELBLOX/releases/latest',{credentials:'omit',referrerPolicy:'no-referrer'}).then(r=>r.ok?r.json():null).then(data=>{
 if(!data)return
 show(data)
 localStorage.setItem('hb-stable',JSON.stringify({tag_name:data.tag_name,published_at:data.published_at,assets:data.assets.map(({name,size})=>({name,size}))}))
}).catch(()=>{})
