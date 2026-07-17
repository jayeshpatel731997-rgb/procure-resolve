import { useApp } from "@modelcontextprotocol/ext-apps/react";
import type { App as McpApp } from "@modelcontextprotocol/ext-apps";
import { useRef, useState } from "react";
import type { CaseItem, CaseSnapshot, ToolCaller, ToolEnvelope } from "./types";

const money = new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0});
const label=(value:string)=>value.replaceAll("_"," ");

function Status({children}:{children:string}) { return <span className={`status status-${children}`}>{label(children)}</span>; }

export function App({initialData,toolCaller}:{initialData?:ToolEnvelope;toolCaller?:ToolCaller}) {
  const [result,setResult]=useState<ToolEnvelope|null>(initialData??null);
  const [busy,setBusy]=useState<string|null>(null);
  const [error,setError]=useState<string|null>(null);
  const [confirm,setConfirm]=useState<{title:string;body:string;run:()=>Promise<void>}|null>(null);
  const confirmationOrigin=useRef<HTMLElement|null>(null);
  const {app,error:bridgeError}=useApp({appInfo:{name:"ProcureResolve",version:"0.2.0"},capabilities:{},onAppCreated:(created:McpApp)=>{created.ontoolresult=(toolResult)=>{const envelope=toolResult.structuredContent as ToolEnvelope;const widgetData=(toolResult as any)._meta?.["procureResolve/widgetData"];setResult(widgetData?{...envelope,data:widgetData}:envelope)}}});

  const call:ToolCaller=toolCaller??(async(name,args)=>{
    if(!app) throw new Error("The ChatGPT tool bridge is not available.");
    const response=await app.callServerTool({name,arguments:args});
    if(response.isError) throw new Error(response.content?.find(x=>x.type==="text")?.text??"Tool call failed safely.");
    const envelope=response.structuredContent as ToolEnvelope;const widgetData=(response as any)._meta?.["procureResolve/widgetData"];return widgetData?{...envelope,data:widgetData}:envelope;
  });
  const invoke=async(name:string,args:Record<string,unknown>)=>{setBusy(name);setError(null);try{const next=await call(name,args);setResult(next)}catch(err){setError(err instanceof Error?err.message:"Request failed safely.")}finally{setBusy(null)}};
  const closeConfirm=()=>{setConfirm(null);queueMicrotask(()=>confirmationOrigin.current?.focus())};
  const guarded=(title:string,body:string,run:()=>Promise<void>)=>{confirmationOrigin.current=document.activeElement as HTMLElement;setConfirm({title,body,run})};
  const bridgeMessage=bridgeError?.message;

  if(!result) return <main className="shell"><header><Brand/></header><section className="state" aria-live="polite"><div className="spinner"/><h1>Connecting to ProcureResolve</h1><p>{bridgeMessage?`Connection unavailable: ${bridgeMessage}`:"Waiting for a procurement tool result…"}</p></section></main>;
  const snapshot:CaseSnapshot|undefined=result.data?.case?result.data:undefined;

  return <main className="shell">
    <header><Brand/><div className="demo"><span/>PRIVATE DEMO · SIMULATED</div></header>
    {error&&<div role="alert" className="alert"><strong>Action not completed.</strong> {error}<button onClick={()=>setError(null)} aria-label="Dismiss error">×</button></div>}
    {result.view==="results"&&<Results data={result.data} onOpen={(id)=>invoke("get_case",{case_id:id})} busy={busy}/>} 
    {snapshot&&<CaseView snapshot={snapshot} invoke={invoke} guarded={guarded} busy={busy}/>} 
    {result.view==="timeline"&&<Timeline data={result.data}/>} 
    {confirm&&<div className="modal-backdrop"><section role="alertdialog" aria-modal="true" aria-labelledby="confirm-title" className="modal" onKeyDown={event=>{if(event.key==="Escape")closeConfirm();if(event.key==="Tab"){const controls=Array.from(event.currentTarget.querySelectorAll<HTMLElement>("button:not(:disabled)"));const first=controls[0],last=controls.at(-1);if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus()}else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first?.focus()}}}}><p className="eyebrow">Explicit confirmation required</p><h2 id="confirm-title">{confirm.title}</h2><p>{confirm.body}</p><div className="actions"><button className="secondary" onClick={closeConfirm}>Go back</button><button autoFocus className="danger" disabled={!!busy} onClick={async()=>{const run=confirm.run;closeConfirm();await run()}}>Confirm action</button></div></section></div>}
  </main>;
}

function Brand(){return <div className="brand"><div className="mark">PR</div><div><strong>ProcureResolve</strong><small>Agent gateway</small></div></div>}

function Results({data,onOpen,busy}:{data:{items:CaseItem[];total:number};onOpen:(id:string)=>void;busy:string|null}){
 return <section><div className="section-head"><div><p className="eyebrow">Exception results</p><h1>{data.total} procurement exceptions</h1></div><p className="muted">Sorted by business exposure</p></div>{data.items.length===0?<div className="empty"><h2>No exceptions found</h2><p>Adjust the requested filters and search again.</p></div>:<div className="case-list">{data.items.map(item=><button className="case-card" key={item.id} onClick={()=>onOpen(item.id)} disabled={!!busy} aria-label={`Open ${item.title}`}><div><Status children={item.severity}/><h2>{item.title}</h2><p>{item.supplier_name} · {label(item.exception_type)} · {item.reference}</p></div><div className="case-metrics"><strong>{money.format(item.dollars_at_risk)}</strong><span>{label(item.workflow_state)}</span><b aria-hidden>→</b></div></button>)}</div>}</section>
}

function CaseView({snapshot,invoke,guarded,busy}:{snapshot:CaseSnapshot;invoke:(n:string,a:Record<string,unknown>)=>Promise<void>;guarded:(t:string,b:string,r:()=>Promise<void>)=>void;busy:string|null}){
 const c=snapshot.case,rec=snapshot.recommendation,approval=snapshot.approval,action=snapshot.approved_actions.find(x=>x.status!=="succeeded")??snapshot.approved_actions[0];
 const run=()=>invoke("run_investigation",{case_id:c.id});
 return <section><div className="section-head"><div><p className="eyebrow">Case brief · {c.reference}</p><h1>{c.title}</h1><p className="lede">{c.summary}</p></div><div className="exposure"><span>Production exposure</span><strong>{money.format(c.dollars_at_risk)}</strong><Status children={c.severity}/></div></div>
 <div className="grid"><article className="panel"><h2>Business context</h2><dl><div><dt>Supplier</dt><dd>{snapshot.supplier.name}</dd></div><div><dt>Exception</dt><dd>{label(c.exception_type)}</dd></div><div><dt>Workflow</dt><dd><Status children={c.workflow_state}/></dd></div><div><dt>Confidence</dt><dd>{Math.round(c.confidence*100)}%</dd></div></dl></article><article className="panel"><h2>Evidence <span className="untrusted">Untrusted content</span></h2><div className="evidence">{snapshot.evidence.map(e=><div key={e.id}><strong>{e.title}</strong><p>{e.content}</p><small>{e.source} · {e.status}</small></div>)}</div></article></div>
 {!rec?<article className="callout"><div><p className="eyebrow">Controlled investigation</p><h2>Policy-backed recommendation not generated</h2><p>Runs Intake, Triage, Resolution Planner, and Communication. It cannot approve or execute.</p></div><button className="primary" disabled={!!busy} onClick={run}>{busy?"Investigating…":"Run investigation"}</button></article>:<RecommendationReview rec={rec} approval={approval} c={c} invoke={invoke} guarded={guarded} busy={busy}/>} 
 {action&&<Execution action={action} invoke={invoke} guarded={guarded} busy={busy}/>} 
 <button className="text-button" onClick={()=>invoke("get_case_timeline",{case_id:c.id})} disabled={!!busy}>View correlated audit timeline →</button>
 </section>
}

function RecommendationReview({rec,approval,c,invoke,guarded,busy}:{rec:CaseSnapshot["recommendation"]&{};approval:CaseSnapshot["approval"];c:CaseItem;invoke:any;guarded:any;busy:string|null}){
 if(!rec)return null; const request=()=>invoke("request_case_approval",{case_id:c.id,recommendation_id:rec.id,recommendation_version:rec.version,payload_hash:rec.payload_hash});
 const decide=(decision:"approve"|"reject")=>invoke("decide_case_approval",{approval_id:approval?.id,recommendation_id:rec.id,recommendation_version:rec.version,payload_hash:rec.payload_hash,decision,buyer_email:"maya.chen@procure-resolve.demo",...(decision==="reject"?{rejection_reason:"Buyer rejected after exact payload review"}:{})});
 return <article className="recommendation"><div className="section-head compact"><div><p className="eyebrow">Policy-backed recommendation · Version {rec.version}</p><h2>{rec.summary}</h2></div>{approval&&<Status children={approval.status}/>}</div><div className="payload"><div><h3>Exact proposed actions</h3>{rec.actions.map((a,i)=><pre key={i}>{JSON.stringify(a,null,2)}</pre>)}</div><div><h3>Drafted communication <span className="untrusted">Untrusted content</span></h3><p><strong>{rec.communication.subject}</strong></p><p className="draft">{rec.communication.body}</p></div></div><p className="consequence">Approval binds Maya Chen to this exact version and payload. Any edit creates a new recommendation version.</p><div className="actions">{!approval&&<button className="primary" disabled={!!busy} onClick={()=>guarded("Request approval for this payload?","This creates a pending approval request. It does not execute any action.",request)}>Request human approval</button>}{approval?.status==="pending"&&<><button className="secondary" disabled={!!busy} onClick={()=>guarded("Reject this recommendation?","The recommendation remains in history and the rejection reason is audited.",()=>decide("reject"))}>Reject</button><button className="primary" disabled={!!busy} onClick={()=>guarded("Approve this exact payload?",`Maya Chen will approve recommendation version ${rec.version}. Execution remains a separate confirmed step.`,()=>decide("approve"))}>Approve as Maya Chen</button></>}</div></article>
}

function Execution({action,invoke,guarded,busy}:{action:CaseSnapshot["approved_actions"][number];invoke:any;guarded:any;busy:string|null}){
 const failed=action.status==="failed"; const tool=failed?"retry_failed_action":"execute_approved_action"; const run=()=>invoke(tool,{approved_action_id:action.id,recommendation_version:action.version,payload_hash:action.payload_hash,payload:action.payload,idempotency_key:`widget-${action.id}-${failed?"retry":"execute"}`});
 return <article className="execution"><div><p className="eyebrow">Execution & audit</p><h2>{failed?"Retryable simulated failure":action.status==="succeeded"?"Simulated action completed":"Approved action ready"}</h2><p>{action.failure_information??"External email and ERP writes remain simulated in Phase 2."}</p></div><div><Status children={action.status}/>{action.status!=="succeeded"&&<button className="danger" disabled={!!busy} onClick={()=>guarded(failed?"Retry this failed action?":"Execute this approved action?",`Only the exact approved ${action.action_type} payload will be sent to the simulated adapter.`,run)}>{failed?"Retry safely":"Execute simulated action"}</button>}</div></article>
}

function Timeline({data}:{data:any}){return <section><div className="section-head"><div><p className="eyebrow">Correlated audit timeline</p><h1>Case activity</h1></div><code>{data.correlation_id}</code></div><ol className="timeline">{data.events.map((e:any)=><li key={e.id}><span/><div><strong>{label(e.event_type)}</strong><p>{e.actor} · {new Date(e.created_at).toLocaleString()}</p></div></li>)}</ol></section>}
