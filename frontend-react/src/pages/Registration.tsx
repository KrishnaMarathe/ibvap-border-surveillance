import { ArrowLeft, CheckCircle2, Eye, EyeOff, Shield } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../lib/api";

const roles=[['force-hq','Force HQ'],['frontier-hq','Frontier HQ'],['state-command','State Command'],['bop','BOP / Field Unit']];
const valid=(password:string)=>password.length>=8&&/[A-Z]/.test(password)&&/[0-9]/.test(password)&&/[^A-Za-z0-9]/.test(password);

export function Registration(){
  const[form,setForm]=useState({name:"",officer_id:"",password:"",confirmPassword:"",role:"bop",state:"",district:"",bop_id:""});
  const[showPassword,setShowPassword]=useState(false),[showConfirm,setShowConfirm]=useState(false),[passwordFocused,setPasswordFocused]=useState(false),[message,setMessage]=useState(""),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  const navigate=useNavigate();
  useEffect(()=>{document.body.classList.toggle("light-theme",localStorage.getItem("ssb-theme")==="light")},[]);
  const change=(key:string,value:string)=>setForm(current=>({...current,[key]:value}));
  async function submit(event:FormEvent){
    event.preventDefault(); setError("");
    if(!valid(form.password))return setError("Use at least 8 characters, including an uppercase letter, number, and special symbol.");
    if(form.password!==form.confirmPassword)return setError("Passwords do not match.");
    setBusy(true);
    try{
      const {confirmPassword,...payload}=form;
      await api("/api/auth/register",{method:"POST",body:JSON.stringify({...payload,officer_id:payload.officer_id.toUpperCase()})});
      setMessage("Registration created. Redirecting to sign in…"); setTimeout(()=>navigate("/"),900);
    }catch(cause){setError(cause instanceof Error?cause.message:"Registration failed")}finally{setBusy(false)}
  }
  const showRules=passwordFocused||Boolean(form.password);
  return <main className="registration-shell min-h-screen p-4 sm:p-8"><div className="registration-card surface mx-auto max-w-2xl rounded-[32px] p-6 sm:p-10">
    <Link to="/" className="mb-8 inline-flex items-center gap-2 text-sm font-bold text-slate-400"><ArrowLeft size={16}/>Back to sign in</Link>
    <div className="flex items-center gap-3"><span className="grid h-12 w-12 place-items-center rounded-2xl bg-teal text-ink"><Shield/></span><div><b>IBVAP</b><p className="text-xs text-slate-400">Personnel registration</p></div></div>
    <h1 className="mt-8 text-3xl font-black">Create your IBVAP account</h1><p className="mt-2 text-sm text-slate-400">Register your operational identity and assigned command scope.</p>
    <form onSubmit={submit} className="mt-8 grid gap-5 sm:grid-cols-2">
      <Field label="Full name" value={form.name} onChange={value=>change("name",value)} placeholder="Your name" autoComplete="name"/>
      <Field label="Officer ID" value={form.officer_id} onChange={value=>change("officer_id",value)} placeholder="BOP002" autoComplete="username"/>
      <label className="text-xs font-black text-slate-300">ROLE<select value={form.role} onChange={event=>change("role",event.target.value)} className="mt-2 w-full rounded-xl border border-white/15 bg-black/20 px-3 py-3.5">{roles.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
      <Password label="Password" value={form.password} set={value=>change("password",value)} show={showPassword} toggle={()=>setShowPassword(value=>!value)} onFocus={()=>setPasswordFocused(true)} onBlur={()=>setPasswordFocused(false)} autoComplete="new-password"/>
      {showRules&&<div className="password-rules sm:col-span-2" aria-live="polite"><b>Password requirements</b><span className={form.password.length>=8?"met":""}>At least 8 characters</span><span className={/[A-Z]/.test(form.password)?"met":""}>One uppercase letter</span><span className={/[0-9]/.test(form.password)?"met":""}>One number</span><span className={/[^A-Za-z0-9]/.test(form.password)?"met":""}>One special symbol</span></div>}
      <Password label="Confirm password" value={form.confirmPassword} set={value=>change("confirmPassword",value)} show={showConfirm} toggle={()=>setShowConfirm(value=>!value)} autoComplete="new-password"/>
      {form.confirmPassword&&<p className={`-mt-3 text-xs sm:col-span-2 ${form.password===form.confirmPassword?"text-teal":"text-alert"}`}>{form.password===form.confirmPassword?"Passwords match":"Passwords do not match"}</p>}
      <Field label="State" value={form.state} onChange={value=>change("state",value)} placeholder="Uttarakhand"/>
      <Field label="District" value={form.district} onChange={value=>change("district",value)} placeholder="Pithoragarh"/>
      <Field label="BOP ID" value={form.bop_id} onChange={value=>change("bop_id",value)} placeholder="BOP-02"/>
      <div className="sm:col-span-2">{error&&<p className="rounded-xl bg-alert/15 p-3 text-sm text-red-200">{error}</p>}{message&&<p className="flex items-center gap-2 rounded-xl bg-teal/10 p-3 text-sm text-teal"><CheckCircle2 size={16}/>{message}</p>}<button disabled={busy} className="mt-2 w-full rounded-xl bg-teal px-4 py-3.5 font-black text-ink disabled:opacity-60">{busy?"Creating account…":"Create registration"}</button></div>
    </form>
  </div></main>
}
function Field({label,value,onChange,placeholder,autoComplete}:{label:string;value:string;onChange:(value:string)=>void;placeholder:string;autoComplete?:string}){return <label className="text-xs font-black text-slate-300">{label.toUpperCase()}<input value={value} onChange={event=>onChange(event.target.value)} placeholder={placeholder} autoComplete={autoComplete} required className="mt-2 w-full rounded-xl border border-white/15 bg-black/20 px-3 py-3.5"/></label>}
function Password({label,value,set,show,toggle,onFocus,onBlur,autoComplete}:{label:string;value:string;set:(value:string)=>void;show:boolean;toggle:()=>void;onFocus?:()=>void;onBlur?:()=>void;autoComplete:string}){return <label className="block text-xs font-black text-slate-300">{label.toUpperCase()}<span className="relative mt-2 block"><input type={show?"text":"password"} value={value} onChange={event=>set(event.target.value)} onFocus={onFocus} onBlur={onBlur} autoComplete={autoComplete} required className="w-full rounded-xl border border-white/15 bg-black/20 px-3 py-3.5 pr-12"/><button type="button" onMouseDown={event=>event.preventDefault()} onClick={toggle} aria-label={show?"Hide password":"Show password"} className="absolute inset-y-0 right-0 grid w-12 place-items-center text-slate-400 hover:text-teal">{show?<EyeOff size={18}/>:<Eye size={18}/>}</button></span></label>}
