import React,{useLayoutEffect,useRef,useState} from 'react';
import {ArrowRight,Sparkles,X,Search} from 'lucide-react';
import guide from './guide.json';
import './tour.css';

// TF-IDF nearest-topic retrieval over the local manual. No account data is indexed.
const aliases=['begin introduction walkthrough dashboard','create investigation assign permissions','login sign in password locked reset','verify file hash mismatch digital original upload','inspect seal photograph tamper damage heatmap OCR physical','alert exceptions resolve supervisor discrepancy','chain custody handover transfer accept reject recipient','shelf location storage movement','transaction fabric ledger blockchain receipt','processing delay retry notifications backup archive','training model performance accuracy evaluation','download export PDF report'];
const words=(s:string)=>s.toLowerCase().match(/[a-z0-9]+/g)?.filter(w=>w.length>2&&!/^(the|and|for|can|how|with|what|where|you|this|are|from|that|when|have|your|why|does|want|should|could|please|help|into|get|use|open|need)$/.test(w)).map(w=>w.replace(/s$/,''))||[];
const docs=guide.topics.map(([page,,title,...steps],i)=>words([page,title,title,aliases[i],aliases[i],...steps].join(' ')));
const idf=new Map([...new Set(docs.flat())].map(w=>[w,1+Math.log((docs.length+1)/(1+docs.filter(d=>d.includes(w)).length))]));
function vector(tokens:string[]){
 const v=new Map<string,number>();
 for(const w of tokens)if(idf.has(w))v.set(w,(v.get(w)||0)+1);
 for(const [w,n] of v)v.set(w,(1+Math.log(n))*idf.get(w)!);
 const length=Math.hypot(...v.values())||1;
 for(const [w,n] of v)v.set(w,n/length);
 return v;
}
const index=docs.map(vector);
function match(input:string){
 const q=vector(words(input));
 const ranked=index.map((v,i)=>({i,score:[...q].reduce((sum,[w,n])=>sum+n*(v.get(w)||0),0)})).sort((a,b)=>b.score-a.score);
 return ranked[0].score>=.055?ranked[0].i:-1;
}
type Step=[string,string,string];
export function Tour({userId,role,page,close}:{userId:string,role:string,page:string,close:()=>void}){
 const dialog=useRef<HTMLDialogElement>(null),card=useRef<HTMLDivElement>(null),focus=useRef<HTMLDivElement>(null);
 const key='fc31.tour.'+userId+'.'+role+'.'+page;
 function initial(){
  try{
   const n=Number(sessionStorage.getItem(key));
   return Number.isInteger(n)&&n>=0&&n<(page==='overview'?5:4)?n:0
  }catch{return 0}
 }
 const [step,setStep]=useState(initial),[topic,setTopic]=useState(-1),[q,setQ]=useState(''),[miss,setMiss]=useState(false);
 const [name,task]=guide.roles[role as keyof typeof guide.roles];
 const current=guide.topics.find(t=>t[0]===page)||guide.topics[0];
 const steps:Step[]=[
 ['.content h1',name+' tour',task+' This walkthrough only highlights controls. It never submits a form.'],
 ...(page==='overview'?[['.tiles .tile:first-child','Check your case load','Open cases counts investigations you can access. Use Case management to find an existing reference before creating a case.'],['.tiles .tile:nth-child(4)','Review exceptions','Check flagged records before requesting a handoff. An open high or critical finding can block a transfer.']] as Step[]:
 [['.content .panel,.content .manual29 .tip29',page==='guide'?'Find a task':current[2],page==='guide'?'Search the guide by task or use the filters. Open a topic to see its steps.':current[3]]] as Step[]),
 [role==='administrator'?'.header-tools a':'.search',role==='administrator'?'Check notifications':'Find an item',role==='administrator'?'Check updates here. Account administration is separate from permission to view cases.':'Search by evidence title or ID. A search opens Chain of custody, so save any unfinished work first.'],
 ['.header-tools button:first-child','Keep your place','Use the book icon for quick help while a form is open. The full Application guide also offers a printable PDF.']
 ];
 const [target,title,body]=steps[step];
 const doc=guide.topics[topic];
 const [part,setPart]=useState(0);
 const pos=doc?part:step,total=doc?4:steps.length;
 useLayoutEffect(()=>{
  const d=dialog.current!,old=window.scrollY;
  d.showModal();
  return ()=>{d.close();window.scrollTo(0,old)};
 },[]);
 useLayoutEffect(()=>{
  const box=card.current!,mark=focus.current!;
  function layout(){
   const w=window.innerWidth,h=window.innerHeight;
   const el=doc?null:document.querySelector<HTMLElement>(target);
   const r=el?.getBoundingClientRect();
   const pointer=r&&r.width>0&&r.height<220&&r.y>=5&&r.bottom<h-6;
   const below=pointer&&r.bottom+box.offsetHeight+34<h;
   const above=pointer&&r.top>box.offsetHeight+34;
   const side=pointer&&r.right+box.offsetWidth+36<w;
   const show=below||above||side;
   const left=show?(side?r.right+20:Math.max(12,Math.min(w-box.offsetWidth-12,r.left))):(w-box.offsetWidth)/2;
   const top=show?(side?Math.max(12,Math.min(h-box.offsetHeight-12,r.top-12)):below?r.bottom+18:r.top-box.offsetHeight-18):(h-box.offsetHeight)/2;
   Object.assign(box.style,{left:left+'px',top:top+'px'});
   Object.assign(mark.style,{left:show?r.left-5+'px':'-10px',top:show?r.top-5+'px':'-10px',width:show?r.width+10+'px':'0',height:show?r.height+10+'px':'0'});
  }
  layout();const observer=new ResizeObserver(layout);observer.observe(box);window.addEventListener('resize',layout);
  return ()=>{observer.disconnect();window.removeEventListener('resize',layout)};
 },[target,doc,part,miss]);
 function leave(done=false){
  try{if(done||!step)sessionStorage.removeItem(key);else sessionStorage.setItem(key,String(step))}catch{}
  close()
 }
 function restart(){dialog.current?.querySelector('button')?.focus();resume();setStep(0);try{sessionStorage.removeItem(key)}catch{}}
 function move(delta:number){setMiss(false);if(doc)setPart(pos+delta);else setStep(pos+delta)}
 function resume(){dialog.current?.querySelector('button')?.focus();setTopic(-1);setPart(0);setQ('');setMiss(false)}
 return <dialog ref={dialog} className="tour30" aria-label="AI tour" onCancel={e=>{e.preventDefault();leave()}} onKeyDown={e=>{
  if(e.target instanceof HTMLInputElement||e.altKey||e.ctrlKey||e.metaKey)return;
  if(e.key==='ArrowRight'&&pos<total-1){e.preventDefault();move(1)}
  if(e.key==='ArrowLeft'&&pos>0){e.preventDefault();move(-1)}
 }}>
 <div className="focus30" ref={focus}/><div className="panel30" ref={card}>
 <div className="bar30"><span><Sparkles size={17}/> AI TOUR</span><button type="button" className="icon" aria-label="Close tour" onClick={()=>leave()}><X size={17}/></button></div>
 <progress aria-label="Tour progress" value={pos+1} max={total}/>
 <div aria-live="polite"><h2>{doc?doc[2]:title}</h2><p>{doc?doc[3+part]:body}</p></div>
 <div className="foot30"><small>{pos+1} / {total}</small><div className="actions30">{pos>0&&<button className="secondary" onClick={()=>move(-1)}>Back</button>}<button className="primary" onClick={()=>pos===total-1?doc?resume():leave(true):move(1)}>{pos===total-1?doc?'Resume tour':'Finish':'Next'} <ArrowRight size={15}/></button></div></div>
 {doc&&part<3&&<button className="back30" onClick={resume}>Return to my tour</button>}
 {!doc&&<div className="tourKeys"><span>← → Steps · Esc Pause</span>{step>0&&<button className="back30" onClick={restart}>Restart tour</button>}</div>}
 <form className="ask30" onSubmit={e=>{e.preventDefault();const i=match(q);setMiss(i<0);if(i>=0){setTopic(i);setPart(0);setQ('')}}}><input aria-label="Ask the guide" maxLength={200} placeholder="How do I verify a file?" value={q} onChange={e=>{setQ(e.target.value);setMiss(false)}}/><button aria-label="Find a walkthrough" className="secondary"><Search size={17}/></button></form>
 {miss?<p role="status" className="fine">No matching task. Try “seal”, “password” or “PDF report”.</p>:<p className="fine">Searches the guide on this device. Access depends on your role.</p>}
 </div></dialog>
}
