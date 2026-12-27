import {Recovery,onRecoveryPage} from './Recovery';
import React,{useEffect,useState,FormEvent,ReactNode} from 'react';
import {createRoot} from 'react-dom/client';
import {ShieldCheck,LayoutDashboard,FolderOpen,FileLock2,Fingerprint,GitCommitHorizontal,Bell,TriangleAlert,Layers,Menu,Box,Settings2,ArrowRight,ArrowLeft,Plus,Search,LogOut,Activity,ScanLine,FileText,Users,Lock,Download,Eye,EyeOff,CircleAlert,CircleCheck,Clock3,Info,BookOpen,X,Sparkles,Copy,Check,Mail} from 'lucide-react';
import './style.css';
import './tactical.css';
import guide from './guide.json';
import './guide.css';
const Study=React.lazy(()=>import("./Study").then(m=>({default:m.Study})));
import {Tour} from './Tour';

const base='/api/v1';
type RecordData=Record<string,any>;
async function api(path:string,opt?:RequestInit){
 const r=await fetch(base+path,{credentials:'same-origin',...opt});
 if(r.status===204) return null;
 if(!r.ok){const b=await r.json().catch(()=>({}));throw new Error(b.detail||'Request could not be completed.');}
 return r.json();
}
const post=(path:string,body:unknown,method='POST')=>api(path,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
const fmt=(v:string)=>v?new Intl.DateTimeFormat(undefined,{dateStyle:'medium',timeStyle:'short'}).format(new Date(v)):'—';
const pretty=(v:string)=>v?.replaceAll('_',' ').toLowerCase().replace(/^./,x=>x.toUpperCase())||'—';
const categories=['document','photo','audio','video','electronics','jewellery','keys','wallet','other'];
const draft=()=>({});

function useData(path:string|null,tick=0){
 const [data,set]=useState<any>(null),[error,err]=useState('');
 useEffect(()=>{let done=false;set(null);err('');if(path)api(path).then(v=>{if(!done)set(v)}).catch(e=>{if(!done)err(e.message)});return()=>{done=true}},[path,tick]);
 return {data,error};
}
function Alert({children}:{children:ReactNode}){return <div role="alert" className="alert"><CircleAlert aria-hidden size={18}/><div>{children}</div></div>}
function statusTone(value:string){
 const key=value.trim().toUpperCase().replace(/[ -]+/g,'_');
 if(/MISMATCH|CRITICAL|FAILED|ERROR|REJECTED|UPHELD|INVALID|CORRUPT|HEAD_CHANGED|DENIED|HIGH/.test(key))return 'danger';
 if(/PENDING|QUEUED|PROCESSING|RUNNING|REQUESTED|IN_PROGRESS/.test(key))return 'pending';
 if(/WARN|UNAVAILABLE|NOT_|UNVERIFIED|REVIEW|MEDIUM|RECAPTURE|FLAGGED|RETAKE|INCOMPLETE|SUSPECT/.test(key))return 'warning';
 if(['VERIFIED','READY','PASS','PASSED','COMMITTED','RESOLVED','MATCH','COMPLETE','COMPLETED','LOADED','ACCEPTED'].includes(key))return 'good';
 return 'neutral';
}
function State({value}:{value:string}){
 const s=value||'Unknown',tone=statusTone(s);
 const Icon={good:CircleCheck,danger:CircleAlert,pending:Clock3,warning:TriangleAlert,neutral:null}[tone];
 return <span className={'pill '+tone}>{Icon&&<Icon aria-hidden size={13}/>}{pretty(s)}</span>
}
function Loading({error,data}:{error:string,data:any}){return error?<Alert>{error}</Alert>:data===null?<p className="muted">Loading workspace…</p>:null}
function Head({crumb,title,note,action}:{crumb:string,title:string,note:string,action?:ReactNode}){return <div className="heading"><div><p className="crumb">Workspace <span>/</span> {crumb}</p><h1>{title}</h1><p className="muted">{note}</p></div>{action}</div>}
function Empty({text}:{text:string}){return <div className="empty"><Layers size={22}/><p>{text}</p></div>}
function Field({label,name,type='text',required=true,placeholder,value,children}:{label:string,name:string,type?:string,required?:boolean,placeholder?:string,value?:string,children?:ReactNode}){
 return <label>{label}{children||<input name={name} type={type} required={required} placeholder={placeholder} defaultValue={value} maxLength={type==='password'?128:500}/>}</label>
}
function Fields({name,options,placeholder='Choose…',required=true,label}:{name:string,options:(string|[string,string])[],placeholder?:string,required?:boolean,label:string}){
 return <label>{label}<select name={name} defaultValue="" required={required}><option value="">{placeholder}</option>{options.map(v=>typeof v==='string'?[v,pretty(v)]:v).map(([k,t])=><option key={k} value={k}>{t}</option>)}</select></label>
}
function Upload({name,label,required=true,photo=false}:{name:string,label:string,required?:boolean,photo?:boolean}){
 return <label>{label}<input name={name} type="file" required={required} accept={photo?'image/png,image/jpeg,image/webp':undefined}/></label>
}
function Form({children,label,fn,changed,confirmSave=true}:{confirmSave?:boolean,children?:ReactNode,label:string,fn:(f:FormData)=>Promise<unknown>,changed?:(v:any)=>void}){
 const [busy,b]=useState(false),[error,e]=useState(''),[result,s]=useState(false);
 async function submit(v:FormEvent<HTMLFormElement>){v.preventDefault();if(busy)return; b(true);e('');s(false);const form=v.currentTarget;
  try{const val=await fn(new FormData(form));s(true);changed?.(val)}catch(err){e((err as Error).message)}finally{b(false)}}
 return <form className="stack" onSubmit={submit}>{children}{error&&<Alert>{error}</Alert>}{confirmSave&&result&&<p className="success" role="status"><CircleCheck aria-hidden size={15}/> Saved.</p>}<button className="primary" disabled={busy}>{busy?'Working…':label}</button></form>
}
function Fold({title,children}:{title:string,children:ReactNode}){return <details className="fold"><summary>{title}</summary>{children}</details>}
function js(f:FormData){return Object.fromEntries(f.entries())}
function uploadForm(path:string,f:FormData){for(const [key,value] of [...f.entries()])if(value instanceof File&&!value.size)f.delete(key);return api(path,{method:'POST',body:f})}
function timestamps(r:RecordData){return r.happened_at||r.created_at||r.opened_at||r.registered_at}

const nav=[
 ['overview','Overview',LayoutDashboard],['cases','Case management',FolderOpen],['digital','Digital vault',FileLock2],
 ['physical','PEPTDS 2.0',Fingerprint],['custody','Chain of custody',GitCommitHorizontal],['review','Exceptions & review',TriangleAlert],
 ['storage','Storage locations',Box],['ledger','Fabric explorer',Layers],['models','Model registry',ScanLine],
 ['notices','Notifications',Bell],['settings','Profile & access',Settings2],['guide','Application guide',BookOpen]
] as const;
type Page=typeof nav[number][0];
type Route={page:Page,eid?:string,cid?:string};
function decode():Route{const seg=location.hash.replace(/^#\/?/,'').split('/');const page=nav.find(n=>n[0]===seg[0])?.[0]||'overview';return {page,eid:['digital','physical','custody','review'].includes(page)?seg[1]:undefined,cid:page==='cases'?seg[1]:undefined};}
const route=(page:Page,id='')=>'#/'+page+(id?'/'+id:'');
const desks:Record<string,[string,Page,string]>={
 officer:['Police officer','cases','View cases'],investigator:['Investigator','digital','Open digital vault'],
 custodian:['Evidence custodian','custody','Review transfers'],expert:['Forensic expert','physical','Inspect physical items'],
 supervisor:['Supervisor','review','Review exceptions'],judicial:['Judicial reviewer','ledger','Explore transactions'],
 administrator:['Administrator','settings','Manage accounts']
};
function PrintArt(){
 return <svg className="print25" viewBox="0 0 440 350" fill="none" aria-hidden="true">
 <defs><linearGradient id="ink" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#82fff0"/><stop offset=".56" stopColor="#54c9ff"/><stop offset="1" stopColor="#7571ff"/></linearGradient></defs>
 <path stroke="#629daf" d="M80 72V38H114 M326 38H360V72 M80 278V312H114 M326 312H360V278"/>
 <g transform="rotate(22 220 175)" stroke="url(#ink)" strokeWidth="3.4" strokeLinecap="round">
 {Array.from({length:17},(_,i)=>{const r=6+i*6.6,y=158-r*1.19;return <path key={i} strokeDasharray={i%3===0?'50 8 128 5 94 8 100':'132 5 70 6 148'} d={`M${220-r-27} ${227-i*2} Q${220-r} 212 ${220-r} 156 C${220-r} ${y-10} ${220+r} ${y-10} ${220+r} 156 Q${220+r} ${254-i*2} ${190+r} ${290-i*2}`}/>})}
 </g><path stroke="#94fff2" strokeWidth="1.5" d="M64 177H376"/><circle cx="296" cy="177" r="5" fill="#b5fff7"/><circle cx="296" cy="177" r="12" stroke="#9fffea"/>
 </svg>
}
function Login({signed}:{signed:(u:RecordData)=>void}){
 const [reset,show]=useState(onRecoveryPage),[visible,reveal]=useState(false);
 const [canReset,canRecover]=useState<boolean|null>(null);
 const [available,allow]=useState(false),[mode,change]=useState<'password'|'email'|'verify'>('password');
 const [role,pick]=useState(''),[email,setMail]=useState(''),[wait,count]=useState(0);
 const [busy,setBusy]=useState(false),[error,fail]=useState('');
 useEffect(()=>{api('/auth/methods').then(x=>{allow(x.email_code===true);canRecover(x.password_reset===true)}).catch(()=>{allow(false);canRecover(null)})},[]);
 useEffect(()=>{if(!wait)return;const id=setTimeout(()=>count(wait-1),1000);return()=>clearTimeout(id)},[wait]);
 function switchTo(next:typeof mode){change(next);fail('');show(false);reveal(false)}
 async function submit(f:HTMLFormElement,resend=false){
  if(busy)return;
  setBusy(true);fail('');
  const data={role,email:email.trim()};
  try{
   if(mode==='email'||resend){
    await post('/auth/email/request',data);
    if(resend)f.reset();
    switchTo('verify');count(60);
   }else{
    const fields=new FormData(f);
    const identity=mode==='verify'?await post('/auth/email/verify',{...data,code:fields.get('code')}):await post('/auth/login',{...data,password:fields.get('password')});
    signed(identity)
   }
  }catch(err){fail((err as Error).message)}finally{setBusy(false)}
 }
 return <main className="entry25"><div className="gate25">
 <div className="art25"><div className="brand"><div className="brand-icon"><ShieldCheck size={24}/></div><div><b>FORENSICCHAIN</b><small>EVIDENCE OPERATIONS</small></div></div>
 <PrintArt/><div><h1>Trace every handoff.</h1><p>One record for digital files, physical evidence and the people responsible for them.</p></div></div>
 {reset&&(onRecoveryPage||canReset)?<Recovery email={email} post={post} back={()=>{if(onRecoveryPage)location.replace('/');else show(false)}}/>:<section className="access25"><span className="eyebrow"><Lock size={13}/> RESTRICTED ACCESS</span><h2>Sign in</h2><p className="muted">Choose the role assigned to your account.</p>
 {available&&<div className="methods32" role="group" aria-label="Sign-in method">
 <button disabled={busy} type="button" aria-pressed={mode==='password'} onClick={()=>switchTo('password')}><Lock size={15}/> Password</button>
 <button disabled={busy} type="button" aria-pressed={mode!=='password'} onClick={()=>{if(mode==='password')switchTo('email')}}><Mail size={15}/> Email code</button></div>}
 <form className="stack" onSubmit={e=>{e.preventDefault();submit(e.currentTarget)}}>
 {mode!=='verify'?<>
 <label>Workspace role<select required name="role" value={role} disabled={busy} onChange={e=>pick(e.target.value)}><option disabled value="">Select your role</option>{Object.entries(desks).map(([key,[title]])=><option value={key} key={key}>{title}</option>)}</select></label>
 <label>Email address<input required name="email" type="email" autoComplete="username" disabled={busy} value={email} onChange={e=>setMail(e.target.value)} placeholder="name@organization.org"/></label>
 {mode==='password'?<div className="pass25"><label htmlFor="secret25">Password</label><input id="secret25" name="password" autoComplete="current-password" required type={visible?'text':'password'} placeholder="Enter your password"/><button type="button" aria-label={visible?'Hide password':'Show password'} onClick={()=>reveal(!visible)}>{visible?<EyeOff size={18}/>:<Eye size={18}/>}</button></div>:<p className="muted">Use the email linked to your existing workspace account.</p>}
 </>:<>
 <div className="notice32" role="status"><b>{desks[role][0]}</b><p>If the account is eligible, a one-time code will arrive at {email}. Check your spam folder too.</p></div>
 <label>One-time code<input key="otp32" className="otp32" autoFocus required type="text" name="code" inputMode="numeric" pattern="[0-9]{6,10}" maxLength={10} autoComplete="one-time-code" placeholder="Enter code"/></label>
 </>}
 {error&&<Alert>{error}</Alert>}
 <button className="primary" disabled={busy||(mode==='email'&&wait>0)}>{busy?'Working…':mode==='email'?wait?'Send again in '+wait+'s':'Send code':mode==='verify'?'Verify and sign in':'Sign in'}</button>
 {mode==='verify'&&<div className="actions32"><button className="quiet" type="button" disabled={busy} onClick={()=>switchTo('email')}>Change email or role</button><button className="quiet" disabled={busy||wait>0} type="button" onClick={e=>submit(e.currentTarget.form!,true)}>{wait?'Resend in '+wait+'s':'Resend code'}</button></div>}
 </form>
 {mode==='password'&&<button className="quiet" aria-expanded={reset} onClick={()=>{fail('');show(!reset)}}>Forgot password?</button>}
 {reset&&<p className="muted">{canReset===null?'Checking recovery availability. Reload if this message persists.':'Ask your workspace administrator for a private reset.'}</p>}
 <a className="login29" href={manual} download><BookOpen size={15}/> Application guide (PDF)</a><p className="fine">Research edition · Use fictional evidence only</p></section>}</div></main>
}
const manual='/FORENSICCHAIN-Guide.pdf';
function Guide({role,context='overview',popup=false}:{role:string,context?:Page,popup?:boolean}){
 const [q,setQ]=useState(''),[group,setGroup]=useState('All tasks');
 const [name,task,entry]=guide.roles[role as keyof typeof guide.roles];
 const matches=guide.topics.filter(t=>(group==='All tasks'||t[1]===group)&&q.toLowerCase().trim().split(/\s+/).every(w=>t.join(' ').toLowerCase().includes(w)));
 const priority=popup?context:entry;
 matches.sort((a,b)=>Number(b[0]===priority)-Number(a[0]===priority));
 return <section className="manual29">
 <div className="mh29"><div><p className="crumb">FORENSICCHAIN / 3.4</p><h1>Application guide</h1></div><a className="secondary" href={manual} download><Download size={16}/> Download PDF</a></div>
 <div className="tip29"><BookOpen size={22}/><div><b>{name}</b><p>{task}</p></div></div>
 <div className="shortcut31"><span><kbd>?</kbd> AI tour</span>{role!=='administrator'&&<span><kbd>/</kbd> Find evidence</span>}<span><kbd>←</kbd> <kbd>→</kbd> Tour steps</span><span><kbd>Esc</kbd> Pause tour</span></div>
 <label className="ms29"><Search size={17}/><input type="search" aria-label="Search the guide" placeholder="Search steps, alerts or tools…" value={q} onChange={e=>setQ(e.target.value)}/></label>
 <div className="tabs">{['All tasks',...new Set(guide.topics.map(t=>t[1]))].map(g=><button key={g} aria-pressed={g===group} className={group===g?'selected':''} onClick={()=>setGroup(g)}>{g}</button>)}</div>
 <p className="fine" role="status">{matches.length} {matches.length===1?'task':'tasks'} · Fictional evidence only</p>
 {!matches.length&&<button className="secondary" onClick={()=>{setGroup('All tasks');setQ('')}}>Clear search and filters</button>}
 {matches.map(([page,g,title,a,b,c,tip],idx)=>{
 const destination=nav.find(n=>n[0]===page)!;
 const canLink=role==='administrator'?['settings','notices'].includes(page):page!=='storage'||['custodian','supervisor'].includes(role);
 return <details key={group+q+title} open={idx===0}><summary><span>{g}</span>{title}</summary><ol>{[a,b,c].map(step=><li key={step}>{step}</li>)}</ol>
 <div className="note"><Info size={16}/><span>{tip}</span></div>
 {!popup&&canLink&&<a href={route(destination[0])}>Open {destination[1]} <ArrowRight size={14}/></a>}
 </details>})}
 </section>
}
function GuideButton({role,page}:{role:string,page:Page}){
 const ref=React.useRef<HTMLDialogElement>(null);
 const [shown,setShown]=useState(false);
 return <><button type="button" className="icon" aria-label="Open quick help" title="Application guide" onClick={()=>{setShown(true);ref.current?.showModal()}}><BookOpen size={18}/></button>
 <dialog className="help29" aria-label="Quick help" ref={ref} onClose={()=>setShown(false)}><button className="secondary close29" onClick={()=>ref.current?.close()}>Close help <X size={16}/></button>
 {shown&&<Guide role={role} context={page==='guide'?'overview':page} popup/>}</dialog></>
}

function CopyValue({value,label}:{value:string,label:string}){
 const [status,set]=useState<'idle'|'done'|'manual'>('idle');
 useEffect(()=>{set('idle')},[value]);
 useEffect(()=>{if(status==='done'){const id=setTimeout(()=>set('idle'),2300);return ()=>clearTimeout(id)}},[status]);
 async function copy(){try{await navigator.clipboard.writeText(value);set('done')}catch{set('manual')}}
 return <span className="copy31"><button type="button" className="secondary" onClick={copy} aria-label={'Copy '+label}>
 {status==='done'?<Check size={14}/>:<Copy size={14}/>}<span role="status">{status==='done'?'Copied':'Copy '+label}</span></button>
 {status==='manual'&&<input readOnly aria-label={'Select '+label} value={value} autoFocus onFocus={e=>e.target.select()} onClick={e=>e.currentTarget.select()}/>}</span>
}
function App(){
 const [tour,setTour]=useState(false);
 const [u,user]=useState<RecordData|null|undefined>(undefined),[r,setRoute]=useState<Route>(decode),[small,menu]=useState(false),[q,search]=useState(''),[global,gs]=useState(''),[tick,bump]=useState(0);
 const refresh=()=>bump(v=>v+1);
 useEffect(()=>{api('/auth/me').then(user).catch(()=>user(null));const h=()=>{setRoute(decode());setTour(false);menu(false)};window.addEventListener('hashchange',h);return()=>window.removeEventListener('hashchange',h)},[]);
 useEffect(()=>{if(r.page!=='custody')gs('')},[r.page]);
 useEffect(()=>{
  if(!u)return;
  function hotkey(e:KeyboardEvent){
   if(e.defaultPrevented||e.repeat||e.metaKey||e.altKey||e.ctrlKey||e.isComposing||document.querySelector('dialog[open]')||(e.target instanceof Element&&e.target.closest('input,textarea,select,[contenteditable]')))return;
   if(e.key==='?'){e.preventDefault();menu(false);setTour(true)}
   if(e.key==='/'){const field=document.querySelector<HTMLInputElement>('.search input');if(field){e.preventDefault();menu(false);field.focus()}}
  }
  window.addEventListener('keydown',hotkey);return ()=>window.removeEventListener('keydown',hotkey)
 },[u]);
 if(u===undefined)return <main className="login"><p>Loading FORENSICCHAIN…</p></main>;
 if(!u)return <Login signed={v=>{search('');gs('');menu(false);setTour(false);user(v);location.hash=v.role==='administrator'?'/settings':'/overview'}}/>;
 const signout=()=>post('/auth/logout',{}).finally(()=>user(null));
 const allowed=(page:Page)=>u.role==='administrator'?['settings','notices','guide'].includes(page):page!=='storage'||['custodian','supervisor'].includes(u.role);
 const main=!allowed(r.page)?<Settings u={u} tick={tick} refresh={refresh} signedOut={()=>user(null)}/>:r.eid?<Evidence key={r.page+r.eid} eid={r.eid} u={u} tick={tick} refresh={refresh} back={r.page}/>:
  r.page==='guide'?<Guide role={u.role}/>:
  r.page==='overview'?<Dashboard tick={tick} role={u.role}/>:
  r.page==='cases'?<Cases cid={r.cid} u={u} tick={tick} refresh={refresh}/>:
  ['digital','physical','custody'].includes(r.page)?<List page={r.page} u={u} tick={tick} refresh={refresh} global={global}/>:
  r.page==='review'?<ReviewList tick={tick}/>:
  r.page==='storage'?<Storage u={u} tick={tick} refresh={refresh}/>:
  r.page==='ledger'?<Ledger tick={tick}/>:
  r.page==='models'?<Models u={u} tick={tick} refresh={refresh}/>:
  r.page==='notices'?<Notices tick={tick} refresh={refresh}/>:
  <Settings u={u} tick={tick} refresh={refresh} signedOut={()=>user(null)}/>;
 return <div className={'shell '+(small?'sidebar-on':'')}><aside><div className="brand side-brand"><div className="brand-icon"><ShieldCheck size={22}/></div><div><b>FORENSICCHAIN</b><small>{desks[u.role][0].toUpperCase()}</small></div></div>
 <button className="start30" title="Start or resume tour (?)" aria-keyshortcuts="?" onClick={()=>{menu(false);setTour(true)}}><Sparkles size={17}/>AI tour<ArrowRight size={15}/></button>
 <p className="nav-caption">OPERATIONS</p><nav aria-label="Workspace">{nav.filter(([p])=>allowed(p)).map(([p,label,Icon])=><a key={p} href={route(p)} aria-current={r.page===p?'page':undefined}><Icon size={17}/>{label}</a>)}</nav>
 <div className="side-bottom"><span className="dot"></span> Research edition · 3.4</div></aside>
 <div className="workspace"><header><button type="button" className="icon mobile-menu" aria-label="Toggle navigation" aria-expanded={small} onClick={()=>menu(!small)}><Menu size={19}/></button>
 {u.role==='administrator'?<strong>Administration</strong>:<form className="search" role="search" onSubmit={e=>{e.preventDefault();gs(q.trim());if(r.eid||r.page!=='custody')location.hash='/custody'}}><Search size={17}/><input aria-label="Search evidence" aria-keyshortcuts="/" placeholder="Find evidence by title or ID…" value={q} onChange={e=>search(e.target.value)}/></form>}
 <div className="header-tools"><GuideButton page={r.page} role={u.role}/><a className="icon" href={route('notices')} aria-label="Notifications"><Bell size={18}/></a><div><strong>{u.name}</strong><small>{desks[u.role][0]}</small></div><button className="icon" onClick={signout} aria-label="Sign out" title="Sign out"><LogOut size={17}/></button></div></header>
 <main className="content" key={r.page+(r.eid||r.cid||'')}>{main}</main></div>{tour&&<Tour userId={u.id} role={u.role} page={allowed(r.page)?r.page:'settings'} close={()=>setTour(false)}/>}</div>
}
const tiles=[
 ['open_cases','Open cases',FolderOpen],['digital','Digital originals',FileLock2],['physical','Physical items',Fingerprint],
 ['open_exceptions','Open exceptions',TriangleAlert],['active_transfers','Pending transfers',GitCommitHorizontal],['fabric_commits','Confirmed anchors',Layers]
] as const;
function Processing({eid,canRetry=false}:{eid?:string,canRetry?:boolean}){
 const [v,update]=useState(0);
 const p=useData(eid?'/processing/'+eid:'/processing',v);
 return <section className="panel stack">
 <div className="panel-head"><h2>{eid?'File checks and private copies':'Evidence processing'}</h2><button className="secondary" onClick={()=>update(x=>x+1)}>Refresh status</button></div>
 <Loading {...p}/>
 {p.data&&!eid&&<><div className="meta-grid">
 <div>Files in scope<b>{p.data.total}</b></div><div>Integrity verified<b>{p.data.verified}</b></div><div>Image retakes flagged<b>{p.data.recapture}</b></div><div>Private copies verified<b>{p.data.archived}</b></div><div>Failed jobs<b>{p.data.failed}</b></div></div>
 <progress max={p.data.total||1} value={p.data.verified}/><small>{(p.data.encrypted_bytes/1048576).toFixed(2)} MiB of encrypted files in scope · {p.data.total-p.data.archived} without a verified private copy. Database totals include other records.</small></>}
 {p.data&&eid&&p.data.map((r:RecordData)=><Fold key={r.blob_id} title={r.filename+' · '+pretty(r.state)+' · Archive '+pretty(r.archive_state)}>
 <div className="stack"><div>Integrity <State value={r.state}/> · {fmt(r.checked_at)}</div>
 {r.details&&<><div>{r.details.type} · {r.details.bytes} bytes</div><code>{r.details.sha256}</code></>}
 {r.details?.classifier?.category&&<p>MobileNetV3 research suggestion · {pretty(r.details.classifier.category.suggestion)} · synthetic model</p>}
 {r.details?.quality&&<div>Image quality <State value={r.details.quality.state}/> {r.details.quality.issues.join(' · ')}</div>}
 <div>Private archive <State value={r.archive_state}/> {r.archived_at&&fmt(r.archived_at)}</div>
 {r.archive_sha256&&<code>{r.archive_sha256}</code>}
 {(r.error_code||r.archive_error)&&<Alert>{r.error_code||r.archive_error}</Alert>}
 {canRetry&&(r.state==='failed'||r.archive_state==='failed')&&<Form label="Retry failed job" fn={()=>post('/processing/'+eid+'/'+r.blob_id+'/retry',{})} changed={()=>update(x=>x+1)}/>}
 </div></Fold>)}
 </section>
}
function Dashboard({tick,role}:{tick:number,role:string}){
 const [title,target,action]=desks[role];
 const m=useData('/metrics',tick),e=useData('/evidence?limit=6',tick);
 return <><Head crumb={title} title="Evidence Operations" note="Review active cases, evidence records and custody activity." action={<a className="primary" href={route(target)}>{action} <ArrowRight size={16}/></a>}/>
 <div className="note"><Info aria-hidden size={16}/><strong>Research environment</strong><span>Use fictional evidence only. Check Fabric explorer for confirmed transactions.</span></div>
 <Loading {...m}/>{m.data&&<div className="tiles">{tiles.map(([key,label,Icon])=><div className={'tile '+(m.data[key]>0&&key==='open_exceptions'?'attention':m.data[key]>0&&key==='active_transfers'?'waiting':'')} key={key}><span><Icon size={18}/>{label}</span><b>{m.data[key]}</b></div>)}</div>}
 <div className="dashboard-grid"><section className="panel"><div className="panel-head"><h2>Recently registered</h2><a href={route('custody')}>All evidence <ArrowRight size={14}/></a></div><Loading {...e}/>{e.data&&<EvidenceTable data={e.data} page="custody"/>}</section>
 <section className="panel"><div className="panel-head"><h2>Evidence mix</h2><Activity size={19}/></div>{m.data&&<><div className="ring25"><svg viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="60" r="50" stroke={m.data.physical?"#a995ff":"#283952"}/><circle cx="60" cy="60" r="50" pathLength="100" stroke="#50d9da" strokeDasharray={100*m.data.digital/Math.max(1,m.data.physical+m.data.digital)+" 100"}/></svg><div><b>{m.data.digital+m.data.physical}</b>items</div></div><p className="bar-label">Digital <b>{m.data.digital}</b></p><progress max={Math.max(1,m.data.digital+m.data.physical)} value={m.data.digital}/><p className="bar-label">Physical <b>{m.data.physical}</b></p><progress className="physical" max={Math.max(1,m.data.digital+m.data.physical)} value={m.data.physical}/></>}<p className="fine">Counts include only the cases and records you can access.</p></section></div><div className="process25"><Processing/></div></>
}
function Cases({cid,u,tick,refresh}:{cid?:string,u:RecordData,tick:number,refresh:()=>void}){
 const [query,Q]=useState(''),[make,M]=useState(false);
 const l=useData('/cases?q='+encodeURIComponent(query),tick),d=useData(cid?'/cases/'+cid:null,tick),e=useData(cid?'/evidence?case_id='+cid:null,tick);
 const who=useData(cid?'/cases/'+cid+'/members':null,tick);
 if(cid)return <><Head crumb="Cases / Case file" title={d.data?.reference||'Case file'} note={d.data?.title||'Case details'} action={<a className="secondary" href={route('cases')}><ArrowLeft size={16}/> All cases</a>}/>
 <Loading {...d}/>{d.data&&<div className="panel stack"><div className="panel-head"><h2>Investigation overview</h2><State value={d.data.status}/></div>
 <p>{d.data.description||'No description recorded.'}</p><div className="meta-grid"><div>Location<b>{d.data.location}</b></div><div>Department<b>{d.data.department}</b></div><div>Incident<b>{fmt(d.data.incident_at)}</b></div><div>Priority<b>{pretty(d.data.priority)}</b></div></div>
 {['officer','investigator','supervisor'].includes(u.role)&&d.data.status==='open'&&<Fold title="Edit case"><Form label="Save case changes" fn={f=>post('/cases/'+cid,js(f),'PATCH')} changed={refresh}><Field label="Title" name="title" value={d.data.title}/><Field label="Description" name="description" value={d.data.description} required={false}/><Fields name="priority" label="Priority" options={['normal','high','urgent']}/></Form></Fold>}
 {['supervisor','officer'].includes(u.role)&&d.data.status==='open'&&<Fold title="Assign case member"><Form label="Assign access" fn={f=>post('/cases/'+cid+'/members',{user_id:f.get('user_id'),restricted:f.get('restricted')==='on'})} changed={refresh}><Field label="User UUID from account administrator" name="user_id"/><label className="check"><input type="checkbox" name="restricted"/> Grant restricted evidence clearance</label></Form></Fold>}
 {u.role==='supervisor'&&d.data.status!=='archived'&&<Fold title={d.data.status==='open'?'Close case':'Archive case'}><Form label="Confirm status change" fn={f=>post('/cases/'+cid+'/status',{status:d.data.status==='open'?'closed':'archived',reason:f.get('reason')})} changed={refresh}><Field label="Reason" name="reason"/></Form></Fold>}
 {['supervisor','judicial'].includes(u.role)&&d.data.restricted&&<Fold title="Case audit log"><Audit cid={cid}/></Fold>}
 </div>}
 <section className="panel"><h2>Assigned members</h2><Loading {...who}/>{who.data?.map((m:RecordData)=><p className="row-line" key={m.id}>{m.name}<State value={m.role}/></p>)}</section>
 <section className="panel"><h2>Case evidence</h2><Loading {...e}/>{e.data&&<EvidenceTable data={e.data} page="custody"/>}</section></>;
 return <><Head crumb="Cases" title="Case management" note="Create and search investigations you are assigned to." action={['officer','investigator','supervisor'].includes(u.role)&&<button className="primary" onClick={()=>M(!make)}><Plus size={16}/> {make?'Close form':'New case'}</button>}/>
 {make&&<section className="panel"><h2>Register a case</h2><Form label="Create case" fn={f=>{const b=js(f);return post('/cases',{...b,incident_at:new Date(String(b.incident_at)).toISOString()})}} changed={v=>{M(false);refresh();location.hash=route('cases',v.id)}}><div className="form-grid"><Field name="reference" label="Case ID" placeholder="CASE-DEMO-001"/><Field name="title" label="Title"/><Field name="category" label="Incident category"/><Field name="incident_at" label="Incident date" type="datetime-local"/><Field name="location" label="Location"/><Field name="department" label="Department"/><Fields name="priority" label="Priority" options={['normal','high','urgent']}/></div><Field label="Description" name="description" required={false}/></Form></section>}
 <section className="panel"><label>Search cases <input value={query} onChange={e=>Q(e.target.value)} placeholder="Case ID or title"/></label><Loading {...l}/>{l.data?.length===0&&<Empty text="No cases match your search."/>}{l.data?.map((c:RecordData)=><a className="table-row" href={route('cases',c.id)} key={c.id}><span className="item-icon"><FolderOpen size={18}/></span><span className="item-title"><b>{c.title}</b><small>{c.reference} · {c.evidence_count} evidence records</small></span><State value={c.status}/><ArrowRight size={16}/></a>)}</section></>
}
function Audit({cid}:{cid:string}){const {data,error}=useData('/audit/'+cid);return <><Loading data={data} error={error}/>{data?.map((r:RecordData)=><div className="row-line" key={r.id}>{pretty(r.action)} <small>{fmt(r.created_at)}</small></div>)}</>}
function EvidenceTable({data,page}:{data:any[],page:Page}){return data.length?<div>{data.map(e=><a className="table-row" href={route(page,e.id)} key={e.id}><span className="item-icon">{e.kind==='physical'?<Fingerprint size={18}/>:<FileLock2 size={18}/>}</span><span className="item-title"><b>{e.title}</b><small>{e.reference} · {e.case_reference||pretty(e.category)}</small></span><State value={e.kind}/><ArrowRight size={15}/></a>)}</div>:<Empty text="No accessible evidence matches this view."/>}
function List({page,u,tick,refresh,global}:{page:string,u:RecordData,tick:number,refresh:()=>void,global:string}){
 const [q,Q]=useState(global),[show,S]=useState(false);
 useEffect(()=>{Q(global)},[global]);
 const d=useData('/evidence?q='+encodeURIComponent(q)+(page==='custody'?'':'&kind='+page),tick),c=useData('/cases?status=open',tick);
 const physical=page==='physical';
 const title=physical?'PEPTDS 2.0':page==='digital'?'Digital evidence vault':'Chain of custody';
 return <><Head crumb={title} title={title} note={physical?'Keep serialized seals, baseline photographs and inspection decisions together.':page==='digital'?'Encrypt originals and verify working copies against the registered SHA-256.':'Review event histories and initiate authorised two-person handoffs.'} action={page!=='custody'&&['officer','investigator','custodian'].includes(u.role)&&<button className="primary" onClick={()=>S(!show)}><Plus size={16}/>{show?'Close form':'Register evidence'}</button>}/>
 {show&&<section className="panel"><h2>{physical?'Register physical evidence':'Upload encrypted original'}</h2><Loading {...c}/>{c.data&&<Form label="Register evidence" fn={f=>uploadForm(physical?'/physical-evidence':'/digital-evidence',f)} changed={v=>{S(false);refresh();location.hash=route(page as Page,v.id)}}><div className="form-grid"><Fields label="Open case" name="case_id" options={c.data.map((r:RecordData)=>[r.id,r.reference+' · '+r.title])}/><Field name="title" label="Evidence title"/><Fields label="Human-confirmed category" name="category" options={categories}/><Fields label="Sensitivity" name="sensitivity" options={['standard','restricted']}/></div><Field name="description" label="Description" required={false}/>
 {physical?<><Field name="seal_serial" label="Serialized seal ID" placeholder="FC-DEMO01"/><Upload name="seal_photo" label="Baseline seal photo" photo/><div className="form-grid"><Upload name="object_front" label="Authorized front view (optional)" required={false} photo/><Upload name="object_back" label="Authorized back view (optional)" required={false} photo/></div></>:<Upload name="file" label="Original file"/>}</Form>}</section>}
 <section className="panel"><label>Find evidence <input value={q} onChange={e=>Q(e.target.value)} placeholder="Evidence ID or title"/></label><Loading {...d}/>{d.data&&<EvidenceTable data={d.data} page={page as Page}/>}</section></>
}
const holdNotes:Record<string,string>={
 review:'An open or upheld high-priority finding needs supervisor attention.',
 waiting:'An inspection is still processing. Refresh after the worker finishes.',
 failed:'An inspection failed. Retry it from Verification before handing over this item.'
};
function TransferHold({holds,go,refresh}:{holds:string[],go:(page:string)=>void,refresh:()=>void}){
 if(!holds.length)return null;
 return <section className="hold33" role="status" aria-label="Custody checks">
  <div className="hold33-head"><Lock size={17} aria-hidden/><strong>Transfer on hold</strong></div>
  {holds.map(h=><p key={h}>{holdNotes[h]||'Review the evidence before proceeding.'}</p>)}
  <div className="hold33-actions">
   {holds.includes('review')&&<button className="secondary" onClick={()=>go('exceptions')}>View findings <ArrowRight size={15}/></button>}
   {holds.some(h=>h!=='review')&&<button className="secondary" onClick={()=>go('verification')}>Inspect results</button>}
   <button className="quiet" onClick={refresh}>Refresh checks</button>
  </div>
 </section>
}
function Evidence({eid,u,tick,refresh,back}:{eid:string,u:RecordData,tick:number,refresh:()=>void,back:Page}){
 const d=useData('/evidence/'+eid,tick),e=d.data?.evidence;
 const members=useData(e?'/cases/'+e.case_id+'/members':null,tick),pack=useData(e?.kind==='physical'?'/packaging/'+eid:null,tick);
 const locations=useData(e?.kind==='physical'&&u.role==='custodian'?'/storage':null,tick);
 const [result,setResult]=useState<RecordData|null>(null);
 const canwork=e&&(e.custodian===u.id||['expert','supervisor'].includes(u.role))&&!['judicial','administrator'].includes(u.role);
 const [show,setShow]=useState(back==='review'?'exceptions':'history');
 if(!e)return <><Head crumb="Evidence" title="Evidence record" note="Review the case-scoped record."/><Loading {...d}/></>;
 const holds:string[]=d.data.custody_holds;
 const eligible=(members.data||[]).filter((m:RecordData)=>m.id!==u.id&&!['judicial','administrator'].includes(m.role)&&(e.sensitivity==='standard'||m.restricted));
 const writable=d.data.case_status==='open';
 const available=writable&&!holds.length;
 const current=d.data.seals.find((s:RecordData)=>!s.replaced_at);
 const open=d.data.transfers.find((t:RecordData)=>['requested','pending_ledger'].includes(t.state));
 const decision=async (accept:boolean,f:FormData)=>post('/custody/'+eid+'/transfers/'+open.id+'/decision',{accept,reason:f.get('reason')});
 return <><Head crumb={e.kind==='physical'?'PEPTDS 2.0':'Digital vault'} title={e.title} note={e.reference+' · Registered '+fmt(e.registered_at)} action={<a className="secondary" href={route(back)}><ArrowLeft size={16}/> Back</a>}/>
 <div className="meta-grid panel"><div>Evidence type<b>{pretty(e.kind)}</b></div><div>Category<b>{pretty(e.category)}</b></div><div>Sensitivity<b>{pretty(e.sensitivity)}</b></div><div>Local event chain<b>{d.data.local_chain_valid?'Verified':'Check failed'}</b></div>{current&&<div>Active seal<b>{current.serial}</b></div>}</div>
 <div className="tabs" aria-label="Evidence sections">{['history','verification','custody','exceptions'].map(k=><button key={k} className={show===k?'selected':''} onClick={()=>setShow(k)}>{pretty(k)}</button>)}
 <CopyValue label="evidence ID" value={e.reference}/><a className="secondary right" href={base+'/reports/'+eid}><Download size={16}/> PDF report</a></div>
 <TransferHold holds={holds} go={setShow} refresh={refresh}/>
 {!writable&&<p className="note">The case is {d.data.case_status}. Verification is read-only and cannot open a finding.</p>}
 {show==='history'&&<Processing eid={eid} canRetry={canwork}/>}{show==='history'&&<section className="panel"><h2>Evidence timeline</h2><VerifyLedger id={eid}/>{e.description&&<p className="muted">{e.description}</p>}<Timeline rows={d.data.timeline}/></section>}
 {show==='verification'&&e.kind==='digital'&&<section className="panel stack"><h2>Digital integrity</h2><div className="hash"><span>Registered SHA-256</span><code>{e.reference_sha256}</code><CopyValue label="registered hash" value={e.reference_sha256}/></div>
 {writable&&u.role!=='judicial'&&<small>A mismatch opens a supervisor review and pauses transfers. The comparison file is not retained.</small>}
 {writable&&u.role!=='judicial'&&members.data&&!eligible.some((m:RecordData)=>m.role==='supervisor')&&<p className="note">No other supervisor has access to this item. A mismatch will stay on hold until a different supervisor with clearance reviews it.</p>}
 <Form label="Verify SHA-256" confirmSave={false} fn={f=>{setResult(null);return uploadForm('/verification/'+eid,f)}} changed={v=>{setResult(v);refresh()}}><Upload required={false} name="file" label="Optional working copy. Leave empty to verify the encrypted original."/></Form>
 {result&&<div className={'hash feedback '+statusTone(result.state)} role={statusTone(result.state)==='danger'?'alert':'status'}><State value={result.state}/><span>{statusTone(result.state)==='good'?'The observed hash matches the registered original.':statusTone(result.state)==='danger'?'The hashes differ. Preserve both files and check the selected copy.':'Check the result before continuing.'}</span><small>Observed SHA-256</small><code>{result.observed_sha256}</code><CopyValue label="observed hash" value={result.observed_sha256}/></div>}<a className="secondary" href={base+'/evidence/'+eid+'/original'}><Download size={16}/> Download original</a></section>}
 {show==='verification'&&e.kind==='physical'&&<><div className="note"><Fingerprint size={17}/> Baseline image comparison measures visible appearance only. It cannot prove authenticity.</div>
 <section className="panel stack"><div className="panel-head"><h2>Seal and object inspection</h2><button className="secondary" onClick={refresh}>Refresh results</button></div>
 {canwork&&<Fold title="Submit authorized inspection"><Form label="Queue inspection" fn={f=>uploadForm('/inspections/'+eid,f)} changed={refresh}><Upload name="seal_photo" label="Current seal photo" photo required={false}/><Field required={false} name="manually_observed" label="Manually observed seal serial"/>{['expert','supervisor'].includes(u.role)&&<><Upload name="object_photo" label="Authorized object photo" photo required={false}/><label>View <select name="object_view"><option value="front">Front</option><option value="back">Back</option></select></label></>}<Field required={false} name="note" label="Observation or authorized change"/><p className="fine">Do not open an evidence package solely for a photograph.</p></Form></Fold>}
 {u.role==='supervisor'&&current&&<Fold title="Authorize replacement seal"><Form label="Record replacement" fn={f=>uploadForm('/seals/'+eid+'/replacement',f)} changed={refresh}><Field name="new_serial" label="New serialized seal"/><Field name="reason" label="Reason for replacement"/><Upload name="reference" label="New seal baseline" photo/></Form></Fold>}
 <div><h3>Seal history</h3>{d.data.seals.map((s:RecordData)=><p className="row-line" key={s.id}>{s.serial} <State value={s.replaced_at?'replaced':'active'}/> <small>{s.replacement_reason}</small></p>)}</div>
 {!d.data.inspections.length&&<Empty text="No inspections are recorded yet."/>}{d.data.inspections.map((i:RecordData)=><Inspection key={i.id} i={i} eid={eid} retry={canwork} refresh={refresh}/>)}</section>
 <section className="panel"><h2>Packaging advisor</h2><Loading {...pack}/>{pack.data&&<><State value={pack.data.state}/>{pack.data.rule?<p>{pack.data.rule.container} · {pack.data.rule.handling} · {pack.data.rule.storage} <b>{pack.data.rule.guideline_ref}</b></p>:<p className="muted">No case-approved rule is recorded for this category.</p>}</>}
 {u.role==='supervisor'&&<Fold title="Record an approved case guideline"><Form label="Save approved rule" fn={f=>post('/packaging/'+e.case_id+'/rules',{...js(f),category:e.category})} changed={refresh}><Field name="container" label="Container"/><Field name="handling" label="Approved handling guidance"/><Field name="storage" label="Approved storage guidance"/><Field name="guideline_ref" label="Guideline reference"/></Form></Fold>}</section></>}
 {show==='custody'&&<section className="panel stack"><h2>Custody transfer</h2><p className="muted">Sender and recipient act separately. When configured, custody changes only after a Fabric commitment.</p>
 {!open&&available&&e.custodian===u.id&&members.error&&<Alert>{members.error}</Alert>}
 {!open&&available&&e.custodian===u.id&&members.data&&!eligible.length&&<p className="note">No eligible recipient. Ask the case owner to assign a second active member with the required clearance.</p>}
 {!open&&available&&canwork&&e.custodian===u.id&&eligible.length>0&&<Form label="Request transfer" fn={f=>post('/custody/'+eid+'/transfers',js(f))} changed={refresh}><Fields name="recipient" label="Assigned recipient" options={eligible.map((m:RecordData)=>[m.id,m.name+' · '+pretty(m.role)])}/><Field name="purpose" label="Purpose of handoff"/></Form>}
 {open&&open.recipient===u.id&&open.state==='requested'&&writable&&<>{available&&<Fold title="Accept this handoff"><Form label="Confirm acceptance" fn={f=>decision(true,f)} changed={refresh}><Field name="reason" label="Acceptance note"/></Form></Fold>}<Fold title="Decline this handoff"><Form label="Decline transfer" fn={f=>decision(false,f)} changed={refresh}><Field name="reason" label="Reason for declining"/></Form></Fold></>}
 {d.data.transfers.length===0&&<Empty text="No custody handoffs have been recorded."/>}
 {d.data.transfers.map((t:RecordData)=><div className="row-line" key={t.id}><span>{t.sender_name} → {t.recipient_name}<small>{t.purpose}</small></span><State value={t.state}/></div>)}
 {locations.data&&e.custodian===u.id&&<Fold title="Log storage movement"><Form label="Record storage movement" fn={f=>post('/storage/'+eid+'/movement',{location_id:f.get('location_id')||null,reason:f.get('reason')})} changed={refresh}><Fields name="location_id" label="Destination" options={locations.data.map((l:RecordData)=>[l.id,l.code])} placeholder="No destination (record exit)" required={false}/><Field name="reason" label="Reason"/></Form></Fold>}</section>}
 {show==='exceptions'&&<section className="panel stack"><h2>Exceptions and human review</h2>{d.data.exceptions.length===0&&<Empty text="No discrepancies have been recorded."/>}
 {d.data.exceptions.map((x:RecordData)=><div className="exception" key={x.id}><div className="panel-head"><State value={x.severity}/><State value={x.status}/></div><ul>{x.reasons.map((r:RecordData)=><li key={r.code}>{r.explanation}</li>)}</ul>
 <small>Opened {fmt(x.opened_at)}</small>
 {x.reasons[0]?.code==='HASH_MISMATCH'&&<div className="hash compare33">
  <span>Registered SHA-256</span><code>{e.reference_sha256}</code>
  <span>Observed SHA-256</span><code>{x.reasons[0].observed_sha256}</code>
  <small>Resolution rechecks the encrypted original. A matching original does not explain the difference in the supplied file.</small>
 </div>}
 {x.finding&&<div className="finding33"><b>{x.reviewer_name}</b> · {fmt(x.reviewed_at)}<p>{x.finding}</p></div>}
 {x.status==='open'&&u.role==='supervisor'&&x.reporter===u.id&&<p className="note">Another supervisor must review your finding.</p>}
 {x.status==='open'&&u.role==='supervisor'&&writable&&x.reporter!==u.id&&<Form label="Record supervisor decision" fn={f=>post('/reviews/'+eid+'/'+x.id,js(f))} changed={()=>{setResult(null);refresh()}}><Fields name="decision" label="Decision" options={['resolve','uphold']}/><Field name="reason" label="Qualified review finding"/></Form>}</div>)}</section>}</>
}
function Inspection({i,eid,retry,refresh}:{i:RecordData,eid:string,retry:boolean,refresh:()=>void}){
 const r=i.result;
 const path=(name:string)=>base+'/inspections/'+eid+'/image/'+name+'?inspection_id='+i.id+'&view='+i.object_view;
 return <Fold title={fmt(i.created_at)+' · '+pretty(r?.risk||i.status)}>
 {i.status==='failed'&&retry&&<Form label="Retry failed inspection" fn={()=>post('/inspections/'+eid+'/'+i.id+'/retry',{})} changed={refresh}/>}
 {i.has_seal_photo&&<div className="photopair"><figure><img loading="lazy" src={path('baseline-seal')} alt="Enrolled seal reference"/><figcaption>Seal reference</figcaption></figure><figure><img loading="lazy" src={path('inspection-seal')} alt="Submitted seal"/><figcaption>Current inspection</figcaption></figure></div>}
 {i.has_object_photo&&<div className="photopair"><figure><img loading="lazy" src={path('baseline-object')} alt="Enrolled object reference"/><figcaption>Enrolled {i.object_view} view</figcaption></figure><figure><img loading="lazy" src={path('inspection-object')} alt="Submitted object view"/><figcaption>Current object</figcaption></figure></div>}
 {r&&<><div className="meta-grid"><div>Risk<b>{pretty(r.risk)}</b></div><div>Seal serial<b>{pretty(r.seal_serial.outcome)}</b></div><div>Seal view<b>{pretty(r.seal_comparison.state)}</b></div><div>Object view<b>{pretty(r.object_comparison.state)}</b></div></div>
 <div className="photopair">{[['seal',r.seal_comparison],['object',r.condition]].filter(([,v])=>v?.regions_in_reference?.length).map(([kind])=><figure key={kind}><img loading="lazy" src={base+'/inspections/'+eid+'/'+i.id+'/regions?view='+kind} alt={'Measured differences on '+kind+' baseline'}/><figcaption>{pretty(kind)} baseline: change regions, not a model heatmap</figcaption></figure>)}</div>
 {r.timing&&<section className="panel stack"><h3>Custody timing · experimental</h3><State value={r.timing.state}/>{r.timing.minutes!=null&&<p>Latest decision took {r.timing.minutes} min. Requests in the 24 hours ending at that request included this one and totalled {r.timing.requests}.</p>}<small>Synthetic Isolation Forest screening only. This result does not change custody or the inspection risk level.</small></section>}
 <Analysis r={r} eid={eid} iid={i.id}/>
 {r.seal_quality?.issues?.length>0&&<p>Seal photo quality: {r.seal_quality.issues.map(pretty).join(', ')}</p>}
 {r.reasons.length>0&&<ul>{r.reasons.map((s:RecordData)=><li key={s.code}>{s.explanation}</li>)}</ul>}
 <Fold title="Measurements and provenance"><pre>{JSON.stringify({algorithm:r.engine_version,code_sha256:r.artifact_sha256,input_sha256:r.input_sha256,serial:r.seal_serial,research:{...r.research,maps:undefined},seal:{...r.seal_comparison,difference_grid:undefined},object:{...r.object_comparison,difference_grid:undefined}},null,2)}</pre></Fold></>}
 </Fold>
}
function Timeline({rows}:{rows:any[]}){return rows.length?<ol className="timeline">{rows.map(r=><li key={r.event_id}><div className="panel-head"><strong>{pretty(r.event_type)}</strong><State value={r.ledger_status}/></div>
 {r.event_type==='DIGITAL_VERIFICATION'&&r.data?.state&&<p><State value={r.data.state}/> {pretty(r.data.source)}</p>}
 <div className="fine">{fmt(r.happened_at)}</div>{r.tx_id&&<code>{r.tx_id}</code>}{r.data?.reason&&<p>{r.data.reason}</p>}</li>)}</ol>:<Empty text="No events recorded."/>}
function ReviewList({tick}:{tick:number}){const data=useData('/exceptions',tick);return <><Head crumb="Review" title="Exceptions & review" note="Look into discrepancies and record qualified decisions."/><section className="panel"><Loading {...data}/>{data.data?.length===0&&<Empty text="No exceptions in your accessible cases."/>}{data.data?.map((r:RecordData)=><a className="table-row" href={route('review',r.evidence_id)} key={r.id}><span className="item-icon"><TriangleAlert size={17}/></span><span className="item-title"><b>{r.title}</b><small>{r.reference} · {fmt(r.opened_at)}</small></span><State value={r.severity}/><State value={r.status}/></a>)}</section></>}
function Storage({u,tick,refresh}:{u:RecordData,tick:number,refresh:()=>void}){const l=useData('/storage',tick);return <><Head crumb="Storage" title="Storage locations" note="Document location and capacity. No equipment is controlled by this app."/><section className="panel"><Loading {...l}/>
 {u.role==='supervisor'&&<Fold title="Register storage location"><Form label="Register location" fn={f=>post('/storage',{...js(f),capacity:Number(f.get('capacity'))})} changed={refresh}><div className="form-grid">{['code','room','section','shelf','compartment','custodian'].map(x=><Field key={x} name={x} label={x==='custodian'?'Assigned custodian UUID':pretty(x)}/>)}<Field name="capacity" label="Capacity" type="number"/></div></Form></Fold>}
 {l.data?.length===0&&<Empty text="No assigned locations recorded."/>}{l.data?.map((a:RecordData)=><div className="table-row" key={a.id}><span className="item-icon"><Box size={17}/></span><span className="item-title"><b>{a.code}</b><small>{a.room} · {a.section} · {a.shelf} · {a.compartment}</small></span><span>{a.visible_occupancy} visible / {a.capacity} capacity</span></div>)}</section></>}
function VerifyLedger({id}:{id:string}){
 const [result,set]=useState<RecordData|null>(null),[busy,working]=useState(false);
 async function verify(){
  working(true);set(null);
  try{set(await post('/blockchain/'+id+'/verify',{}))}catch{set({status:'UNAVAILABLE'})}finally{working(false)}
 }
 return <div className="row-line"><button className="secondary" disabled={busy} onClick={verify}>{busy?'Checking three peers…':'Verify evidence history'}</button>
 {result&&<span className={'feedback '+statusTone(result.status)} role={statusTone(result.status)==='danger'?'alert':'status'}><State value={result.status}/> {result.events!=null&&<small>{result.verified} of {result.events} events matched{result.replicas===3?' · Police, lab and judiciary':''}</small>}</span>}</div>
}
function Ledger({tick}:{tick:number}){
 const [query,search]=useState(''),[offset,move]=useState(0),[counter,update]=useState(0);
 const b=useData('/blockchain?q='+encodeURIComponent(query)+'&offset='+offset,tick+counter);
 const d=b.data;
 return <><Head crumb="Ledger" title="Fabric explorer" note="Check transaction receipts against three organizations." action={<button className="secondary" onClick={()=>update(counter+1)}>Refresh</button>}/>
 <section className="panel stack">
 <form className="ledgersearch" onSubmit={e=>{e.preventDefault();move(0);search(String(new FormData(e.currentTarget).get('query')||''))}}>
 <input type="search" name="query" aria-label="Search transaction records" maxLength={100} placeholder="Evidence ID, transaction ID, SHA-256 or event type"/><button className="primary">Search</button></form>
 <Loading {...b}/>
 {d&&<><div className="row-line"><b>{d.total} matching events</b><State value={d.status}/></div>
 <p className="muted">Records reflect the last saved receipt. Verify a history to compare the local hash chain and every receipt with the current peer records.</p>
 {d.events.length===0&&<Empty text="No matching events in your assigned cases."/>}
 {d.events.map((r:RecordData)=><article key={r.event_id} className="anchor24">
 <div className="panel-head"><a href={route('custody',r.evidence_id)}>{r.reference} · #{r.seq}</a><State value={r.state}/></div>
 <b>{pretty(r.event_type)}</b><small>{fmt(r.happened_at)} · {r.tries} submission attempts</small>
 <small>{r.tx_id?'Fabric transaction ID':'Local event SHA-256'}</small><code>{r.tx_id||r.digest}</code><CopyValue label={r.tx_id?'transaction ID':'event hash'} value={r.tx_id||r.digest}/>
 <Fold title="Receipt and hash chain"><div className="stack"><small>Event ID</small><code>{r.event_id}</code>
 <small>Previous SHA-256</small><code>{r.prev_hash}</code><small>Event SHA-256</small><code>{r.digest}</code>
 <p>Proposal time · {fmt(r.ledger_time)}</p>{r.last_error&&<Alert>{pretty(r.last_error)}</Alert>}</div></Fold>
 <VerifyLedger id={r.evidence_id}/></article>)}
 <div className="row-line"><button className="secondary" disabled={!offset} onClick={()=>move(offset-25)}>Previous</button><span>Page {offset/25+1}</span><button className="secondary" disabled={offset+25>=d.total} onClick={()=>move(offset+25)}>Next</button></div></>}
 </section></>
}
const pct=(x:number)=>(100*x).toFixed(1)+'%';
function Eval({m}:{m:RecordData}){
 const max=Math.max(...m.loss,0.01);
 const scores=[['MobileNetV3','Macro F1',m.classification.macro_f1,m.classification.n+' object views'],['Siamese','Pair F1',m.siamese.f1,m.siamese.n+' pairs'],['PatchCore','Anomaly F1',m.patchcore.f1,m.patchcore.n+' seal views'],['PP-OCRv4','Exact match',m.ocr.exact/m.ocr.n,m.ocr.n+' clean labels']];
 return <div className="stack">
 <div className="expgrid">{scores.map(([name,label,value,unit])=><div className="expstat" key={name}><small>{name}</small><strong>{pct(value)}</strong><span>{label} · {unit}</span><progress value={value} max={1}/></div>)}</div>
 <div className="note caution"><TriangleAlert size={18}/><span>PatchCore flagged {m.patchcore.confusion[0][1]} of {m.patchcore.confusion[0][0]+m.patchcore.confusion[0][1]} unchanged seals and missed {m.patchcore.confusion[1][0]} of {m.patchcore.confusion[1][0]+m.patchcore.confusion[1][1]} altered seals. Review the images before interpreting an alert.</span></div>
 <div className="trainingchart"><div><h3>Training loss</h3><p>{m.epochs} epochs · every fifth epoch shown</p><b>{m.loss[0].toFixed(3)} → {m.loss.at(-1).toFixed(3)}</b><small>Cross-entropy + contrastive loss</small></div>
 <svg viewBox="0 0 340 112" role="img" aria-label="Training loss over epochs">{[10,45,80].map(y=><path d={'M10 '+y+' H330'} stroke="#d6e0e9" key={y}/>)}<polyline fill="none" stroke="#147c84" strokeWidth="3" points={m.loss.map((v:number,k:number)=>(10+320*k/(m.loss.length-1))+','+(80-v*70/max)).join(' ')}/>{m.loss.map((v:number,k:number)=><circle key={k} cx={10+320*k/(m.loss.length-1)} cy={80-v*70/max} r="3.2" fill="#147c84"><title>Epoch {(k+1)*5} · {v}</title></circle>)}<text x="8" y="104">5</text><text x="308" y="104">60</text></svg></div>
 <Fold title="Confusion matrices and thresholds">
 <p>Rows are actual labels. Columns are model predictions.</p>
 {[[m.classification,m.labels,'Category'],[m.siamese,['different','same'],'Object pair'],[m.patchcore,['unchanged','altered'],'Seal']].map(([model,labels,title])=><div className="matrix" key={title}><h3>{title}</h3><table><thead><tr><th>Actual</th>{labels.map((l:string)=><th key={l}>{pretty(l)}</th>)}</tr></thead><tbody>{model.confusion.map((row:number[],i:number)=><tr key={i}><th>{pretty(labels[i])}</th>{row.map((v,j)=><td key={j} className={i===j?'correct':''}>{v}</td>)}</tr>)}</tbody></table></div>)}
 <p>Pair cosine threshold {m.pair_threshold.toFixed(4)} · Seal distance threshold {m.patch_threshold.toFixed(4)}</p>
 <p>OCR · {m.ocr.exact} exact, {m.ocr.incorrect} incorrect, {m.ocr.unresolved} unresolved.</p>
 <small>Model SHA-256</small><code>{m.artifact}</code>
 </Fold></div>
}
function Experiments({supervisor}:{supervisor:boolean}){
 const [state,set]=useState<RecordData|null>(null),[error,fail]=useState(''),[busy,working]=useState(false);
 async function load(){try{set(await api('/experiments'));fail('')}catch(e){fail((e as Error).message)}}
 useEffect(()=>{load()},[]);
 const running=state?.runs?.some((r:RecordData)=>['running','queued'].includes(r.state));
 useEffect(()=>{if(!running)return;const timer=setInterval(load,2000);return()=>clearInterval(timer)},[running]);
 async function start(){working(true);try{await post('/experiments',{});await load()}catch(e){fail((e as Error).message)}finally{working(false)}}
 return <section className="panel stack"><div className="panel-head"><h2>Training and evaluation</h2><button className="secondary" onClick={load}>Refresh runs</button></div>
 <p>These results are from synthetic shapes and printed labels. They do not estimate accuracy on forensic photographs.</p>
 {error&&<Alert>{error}</Alert>}
 {state?.served?<Eval m={state.served}/>:<p>{state?'No model bundle loaded here. Use the laptop dashboard for training.':'Checking artifacts…'}</p>}
 {supervisor&&<><div className="row-line"><div><strong>Repeat the synthetic experiment</strong><small>CPU · 60 epochs · 80 training identities · no case files. New weights stay separate from the active model.</small></div>
 <button className="primary" disabled={busy||running} onClick={start}>{running?'Training…':busy?'Starting…':'Train and evaluate'}</button></div></>}
 {state?.runs?.map((r:RecordData)=><div key={r.id}><div className="row-line"><div><b>{r.phase}</b><small>{fmt(r.started)} · {r.id.slice(0,8)}</small></div><State value={r.state}/></div>{r.metrics&&<Fold title="View experiment results"><Eval m={r.metrics}/></Fold>}</div>)}
 </section>
}
function Analysis({r,eid,iid}:{r:RecordData,eid:string,iid:string}){
 const a=r.research,reading=r.seal_serial?.independent_ocr||r.seal_serial;
 const plots=[['expanded','Expanded seal study','Greater distance from intact synthetic examples appears brighter.'],['patchcore','Seal anomaly distance','Brighter areas are farther from the synthetic intact-seal examples.'],['classification','Class activation','Brighter areas contributed more to the suggested category.'],['seal','Seal appearance change','Aligned structural differences on the reference seal.'],['object','Object condition change','Aligned structural differences on the reference object.']];
 return <section className="stack">
 {reading?.serial&&<p><b>{reading.source}</b> · {reading.serial} {reading.confidence!=null?' · OCR score '+reading.confidence+'%':''}</p>}
 {a?.scope==='UNAVAILABLE'&&<Alert>Neural analysis unavailable for this inspection.</Alert>}
 {a?.scope==='SYNTHETIC_RESEARCH_ONLY'&&<><h3>Experimental model readings</h3><small>Trained on synthetic patterns. Scores do not prove identity or tampering and do not change custody.</small>
 <div className="meta-grid">{a.category&&<div>Suggested category<b>{pretty(a.category.suggestion)}</b><small>Softmax {pct(a.category.softmax)} · uncalibrated</small></div>}
 {a.siamese&&<div>Pair cosine<b>{a.siamese.cosine.toFixed(3)}</b><small>{a.siamese.below_threshold?'Below':'At or above'} {a.siamese.threshold.toFixed(3)} test threshold</small></div>}
 {a.expanded&&<div>Expanded seal study<b>{a.expanded.maximum_distance.toFixed(3)}</b><small>{a.expanded.outlier?'Above':'Within'} {a.expanded.threshold.toFixed(3)} test threshold</small></div>}
 {a.expanded_error&&<div>{a.expanded_error}</div>}
 {a.patchcore&&<div>PatchCore distance<b>{a.patchcore.maximum_distance.toFixed(3)}</b><small>{a.patchcore.outlier?'Above':'Within'} {a.patchcore.threshold.toFixed(3)} test threshold</small></div>}
 {r.condition?.changed_fraction!=null&&<div>Changed object area<b>{pct(r.condition.changed_fraction)}</b><small>{r.condition.region_count} regions · {pct(r.condition.observable_fraction)} overlap</small></div>}</div></>}
 <div className="photopair">{plots.filter(([k])=>a?.maps?.[k]||(k==='object'&&r.condition?.difference_grid)||(k==='seal'&&r.seal_comparison?.difference_grid)).map(([k,title,note])=><figure key={k}><img loading="lazy" alt={title} src={base+'/inspections/'+eid+'/'+iid+'/heatmap/'+k}/><figcaption><b>{title}</b><br/>{note}</figcaption></figure>)}</div>
 </section>
}

function Models({u,tick,refresh}:{u:RecordData,tick:number,refresh:()=>void}){const d=useData('/models',tick);return <><Head crumb="AI operations" title="Model registry" note="Inspect validation results, repeat training and check loaded models."/><React.Suspense fallback={<p>Loading seal study…</p>}><Study/></React.Suspense><Experiments supervisor={u.role==='supervisor'}/><section className="panel"><Loading {...d}/>
 {d.data&&Object.entries(d.data.runtime).map(([k,raw])=>{const v=raw as RecordData;return <div className="row-line" key={k}><span><b>{k}</b><small>{v.method}</small></span><State value={v.status}/></div>})}
 {u.role==='supervisor'&&<Fold title="Register model artifact metadata"><Form label="Register metadata" fn={f=>post('/models',js(f))} changed={refresh}><Fields name="model_key" label="Model" options={['MobileNet','YOLO','PatchCore','Siamese','PaddleOCR','IsolationForest','Whisper']}/><Field label="Version" name="version"/><Field label="Artifact SHA-256" name="sha256"/><Field label="Validation note" name="validation_note"/></Form></Fold>}
 {d.data?.registered_artifacts?.map((r:RecordData)=><div key={r.sha256+r.version} className="row-line"><span>{r.model_key} · {r.version}</span><State value="REGISTERED_NOT_LOADED"/></div>)}</section></>}
function Notices({tick,refresh}:{tick:number,refresh:()=>void}){const d=useData('/notifications',tick);return <><Head crumb="Inbox" title="Notifications" note="See updates from inspections, reviews and custody actions." action={<button className="secondary" onClick={refresh}>Refresh</button>}/><section className="panel"><Loading {...d}/>{d.data?.length===0&&<Empty text="No notifications."/>}{d.data?.map((n:RecordData)=><div className="row-line" key={n.id}><a href={route(['DIGITAL_HASH_MISMATCH','INSPECTION_EXCEPTION'].includes(n.kind)?'review':'custody',n.evidence_id)}>{pretty(n.kind)}<small>{fmt(timestamps(n))}</small></a>{!n.read_at&&<button className="secondary" onClick={()=>post('/notifications/'+n.id+'/read',{}).then(refresh).catch(()=>refresh())}>Mark read</button>}</div>)}</section></>}
function Settings({u,tick,refresh,signedOut}:{u:RecordData,tick:number,refresh:()=>void,signedOut:()=>void}){
 const d=useData(u.role==='administrator'?'/users':null,tick),h=useData('/health',tick);
 return <><Head crumb="Settings" title="Profile & access" note="Manage your password and see the workspace status."/><section className="panel stack"><p><b>{u.name}</b> · {u.email}</p><State value={u.role}/>{u.provider==="supabase"?<p>Identity managed through Supabase Auth.</p>:<Fold title="Change my password"><Form label="Change password and sign out" fn={f=>post('/auth/change-password',js(f))} changed={signedOut}><Field type="password" name="old" label="Current password"/><Field type="password" name="new" label="New password (at least 16 characters)"/></Form></Fold>}<div className="row-line"><a href={base+'/docs'}>Swagger API documentation</a><State value={h.data?.state||'setup status unavailable'}/></div></section>
 {u.role==='administrator'&&<section className="panel stack"><h2><Users size={17}/> Account administration</h2><Loaders {...d}/>{u.provider==="supabase"?<p>Identity managed through Supabase Auth.</p>:<Fold title="Create user account"><Form label="Create account" fn={f=>post('/users',js(f))} changed={refresh}><Field name="name" label="Name"/><Field name="email" label="Email" type="email"/><Field name="password" label="Temporary password (16+ characters)" type="password"/><Fields name="role" label="Role" options={['administrator','officer','investigator','custodian','expert','supervisor','judicial']}/></Form></Fold>}
 {d.data?.map((r:RecordData)=><Fold key={r.id} title={r.name+' · '+r.email+(r.active?'':' · inactive')}><div className="row-line"><State value={r.role}/><code>{r.id}</code></div>{r.id!==u.id&&!r.email.endsWith('@example.invalid')&&<><Form label={r.active?'Deactivate account':'Activate account'} fn={()=>post('/users/'+r.id,{active:!r.active},'PATCH')} changed={refresh}/>{u.provider!=="supabase"&&<Form label="Reset password" fn={f=>post('/users/'+r.id+'/reset-password',js(f))} changed={refresh}><Field name="new" type="password" label="New temporary password"/></Form>}</>}</Fold>)}</section>}</>
}
const Loaders=Loading;
createRoot(document.getElementById('root')!).render(onRecoveryPage?<Login signed={()=>location.replace('/')}/>:<App/>);
