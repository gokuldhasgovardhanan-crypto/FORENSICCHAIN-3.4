import {FormEvent,useEffect,useState} from 'react'
import {ArrowLeft,CheckCircle2,LockKeyhole,Mail,ShieldAlert} from 'lucide-react'

type Stage='request'|'sent'|'change'|'expired'|'done'

// Capture the single-use code before normal routing and keep it out of history and persistent storage.
export const onRecoveryPage=location.pathname==='/reset-password'
let recoveryCode=''
if(onRecoveryPage){
 const params=new URLSearchParams(location.search)
 const code=params.get('code')||''
 if(!params.has('error')&&!location.hash.includes('error=')&&/^[\w.-]{16,1024}$/.test(code)) recoveryCode=code
 history.replaceState(null,'',location.pathname)
 window.addEventListener('pagehide',()=>{recoveryCode=''})
 window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
}

export function Recovery({email,back,post}:{email:string,back:()=>void,post:(path:string,body:unknown)=>Promise<unknown>}){
 const [stage,setStage]=useState<Stage>(onRecoveryPage?(recoveryCode?'change':'expired'):'request')
 const [mail,setMail]=useState(email)
 const [busy,setBusy]=useState(false)
 const [wait,setWait]=useState(0)
 const [error,setError]=useState('')
 useEffect(()=>{if(wait>0){const id=setTimeout(()=>setWait(v=>v-1),1000);return()=>clearTimeout(id)}},[wait])
 const change=stage==='change',sent=stage==='sent',done=stage==='done',expired=stage==='expired'
 async function submit(e:FormEvent<HTMLFormElement>){
  e.preventDefault()
  if(busy||wait>0)return
  const form=e.currentTarget
  const fields=new FormData(form)
  const address=mail.trim().toLowerCase()
  setError('')
  setBusy(true)
  try{
   if(change){
    const password=String(fields.get('password')||'')
    if(password!==fields.get('confirm')){setError('The passwords do not match. Please enter them again.');return}
    if(Array.from(password).length<16){setError('Use at least 16 characters.');return}
    await post('/auth/recovery/complete',{email:address,password,code:recoveryCode})
    recoveryCode=''
    form.reset()
    setStage('done')
   }else{
    await post('/auth/recovery/request',{email:address})
    setWait(90)
    setStage('sent')
   }
  }catch(ex){
   const detail=ex instanceof Error?ex.message:'Please try again.'
   setError(detail)
   if(change&&detail.includes('Request a new link')){recoveryCode='';setStage('expired')}
  }finally{setBusy(false)}
 }
 const title=done?'Password changed':expired?'Link unavailable':sent?'Check your email':change?'Set a new password':'Reset password'
 return <section className="access25 recovery">
  <span className="eyebrow"><LockKeyhole size={13}/> ACCOUNT RECOVERY</span>
  <h2 aria-live="polite">{title}</h2>
  {done?<div className="notice32" role="status"><CheckCircle2 size={20}/><p>Previous workspace sessions have ended. Sign in with your assigned role and new password.</p></div>
  :expired?<><p className="muted">Open the latest link in your reset email. If you already used it or it expired, request another.</p>
   {error&&<p role="alert" className="alert">{error}</p>}<button className="primary" onClick={()=>{setError('');setStage('request')}}>Request a new link</button></>
  :<><p className="muted">{change?'Enter the address that received the link. Use a new password of 16–128 characters.':sent?'If this email belongs to an active account, a link will arrive shortly. Check spam and use the latest link.':'Enter your workspace email. We’ll send a single-use link to choose a new password.'}</p>
  <form className="stack" onSubmit={submit} method="post">
   <label>Email address<input type="email" required name="email" autoComplete="username" maxLength={254} placeholder="name@organization.org" value={mail} onChange={e=>setMail(e.target.value)} readOnly={sent||busy}/></label>
   {change&&<>
    <label>New password<input required type="password" name="password" autoComplete="new-password" minLength={16} maxLength={128} placeholder="At least 16 characters"/></label>
    <label>Confirm new password<input required type="password" name="confirm" autoComplete="new-password" minLength={16} maxLength={128} placeholder="Repeat your new password"/></label>
   </>}
   {error&&<div role="alert" className="alert"><ShieldAlert size={18}/><div>{error}</div></div>}
   <button type="submit" className="primary" disabled={busy||wait>0}>{change?<LockKeyhole size={16}/>:<Mail size={16}/>}{busy?'Working…':change?'Update password':sent?(wait?'Resend in '+wait+'s':'Resend link'):'Send reset link'}</button>
   {change&&error&&<button type="button" className="quiet" onClick={()=>{recoveryCode='';setError('');setStage('request')}}>Request another link</button>}
  </form></>}
  <button className={done?'primary':'quiet'} type="button" disabled={busy} onClick={()=>{recoveryCode='';back()}}><ArrowLeft size={15}/> Back to sign in</button>
  <p className="fine">Never share a reset link or password.</p>
 </section>
}
