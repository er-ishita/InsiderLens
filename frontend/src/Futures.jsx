import React, {useState} from 'react'
import {motion} from 'framer-motion'
import {LineChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis, CartesianGrid} from 'recharts'
import {Panel, Risk} from './shared'

const defaults = {minutes:30,delay:1,remaining_mb:20000,security:70,rate:''}
const palette = ['#fc7893','#ffc86b','#32dcdc','#9886ff']
const fields = [['minutes','Horizon · min',1,120],['delay','Delay · min',0,120],['remaining_mb','Remaining · MB',0,1e9],['rate','Rate · MB/min',0,1e8]]

export default function Futures({incident, act, saved}) {
  const [run,setRun] = useState(saved)
  const [config,set] = useState(saved?{...saved.data.config,rate:saved.data.config.rate??''}:defaults)
  const [busy,wait] = useState(false)
  const result = run?.data
  const row = result?.snapshot || incident.snapshot
  async function submit(event) {
    event.preventDefault()
    wait(true)
    const response = await act('simulate',{...config,incident_id:incident.id,rate:config.rate===''?null:config.rate})
    if(response)setRun(response)
    wait(false)
  }
  function change(key,value) {
    set({...config,[key]:value})
    setRun(null)
  }
  return <>
    <Panel title={`Observed · ${row.user_id} / ${row.download_mb} MB already downloaded`} action={<Risk row={row}/>}>
      <form onSubmit={submit}><div className="tools">{fields.map(([key,label,min,max])=><label key={key}>{label}<input type="number" step={['minutes','delay'].includes(key)?1:'any'} min={min} max={max} disabled={busy} required={key!=='rate'} placeholder={String(row.download_mb/10)} value={config[key]} onChange={event=>change(key,event.target.value===''?'':Number(event.target.value))}/></label>)}
        <label className="grow">Continuity ↔ Security · {config.security}%<input type="range" min="0" max="100" disabled={busy} value={config.security} onChange={event=>change('security',Number(event.target.value))}/></label>
        <button type="button" disabled={busy} onClick={()=>{set(defaults);setRun(null)}}>Reset</button><button className="primary" disabled={busy}>{run?'Rerun':'Simulate Futures'}</button></div></form>
      <p>What-if only · Shared constant rate (default: observed MB ÷ 10 minutes), capped by remaining data. Set a hypothetical rate for login-only cases. Controls take effect after delay + 2 / 1 / 0 minutes for B / C / D. Containment means control onset, not guaranteed prevention.</p>
    </Panel>
    {result && <div key={run.id} className="stack"><section className="recommend"><small>RECOMMENDATION · RUN #{run.id}</small><h2>{result.recommendation}</h2><p>{result.reason}</p></section>
      <Panel title="Additional exposure · MB" action={<small>Shared future · {result.rate.toFixed(2)} MB/min</small>}>
        <ResponsiveContainer width="100%" height={245}><LineChart data={result.outcomes[0].timeline.map((_,minute)=>({minute,...Object.fromEntries(result.outcomes.map(item=>[item.name,item.timeline[minute]]))}))}>
          <CartesianGrid stroke="#26364a" vertical={false}/><XAxis dataKey="minute" unit="m"/><YAxis width={65}/><Tooltip contentStyle={{background:'#0b1728'}}/>
          {result.outcomes.map((item,index)=><Line key={item.name} dataKey={item.name} stroke={palette[index]} dot={false} strokeWidth={3}/>)}</LineChart></ResponsiveContainer>
      </Panel>
      <div className="branches">{result.outcomes.map((item,index)=><motion.section key={item.name} initial={{opacity:0,y:12}} animate={{opacity:1,y:0}} transition={{delay:index*.12}} style={{borderTop:`3px solid ${palette[index]}`}}>
        <small style={{color:palette[index]}}>UNIVERSE {'ABCD'[index]} {result.recommendation===item.name?'· BEST FIT':''}</small><h3>{item.name}</h3><strong>{item.exposure.toLocaleString()} MB</strong>
        {[['Prevented',item.prevented+'%'],['Containment',item.containment===null?'None':item.containment+' min'],['Effectiveness',item.effectiveness+'%'],['Residual risk',item.residual],['Disruption',item.disruption],['Weighted loss',item.loss]].map(([label,value])=><div className="line" key={label}>{label}<b>{value}</b></div>)}
        <button disabled={!!run.selected || busy} onClick={async()=>{wait(true);const response=await act(`simulations/${run.id}/select`,{index});if(response)setRun(response);wait(false)}}>{run.selected===item.name?'✓ Recorded':'Record simulated choice'}</button>
      </motion.section>)}</div>
      <section><details><summary>Compare all outcomes</summary><div className="scroll"><table>
        <thead><tr>{['Response','Additional MB','Prevented','Control onset','Residual risk','Disruption','Loss'].map(label=><th key={label}>{label}</th>)}</tr></thead>
        <tbody>{result.outcomes.map(item=><tr key={item.name}><td>{item.name}</td><td>{item.exposure}</td><td>{item.prevented}%</td><td>{item.containment===null?'None':item.containment+' min'}</td><td>{item.residual}</td><td>{item.disruption}</td><td>{item.loss}</td></tr>)}</tbody>
      </table></div><p>Lower loss is better. Security combines residual risk and the fraction of additional exposure left, weighted by sensitive file share. Continuity penalises disruption for the fraction of time a control is active.</p></details></section>
    </div>}
  </>
}
