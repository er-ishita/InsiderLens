import React, {useState} from 'react'
import {Users, Radio, ShieldAlert, Siren, TriangleAlert, Gauge, ArrowUpRight, ShieldCheck} from 'lucide-react'
import {Chart, Panel, Risk, Feed, colors, stamp, statuses, time} from './shared'

export function Cases({rows, open, compact=false, go}) {
  const [query, search] = useState('')
  const [status, filter] = useState('')
  const matches = rows.filter(row=>(!status || status===row.status) && [row.id,row.user_id,row.category,row.decision,row.snapshot.risk_level].join(' ').toLowerCase().includes(query.toLowerCase()))
  return <Panel title={compact?'Recent incidents':'Incident register'} action={compact?<button className="link" onClick={()=>go(6)}>View history <ArrowUpRight/></button>:<small>{matches.length} cases</small>}>
    {!compact && <div className="tools"><input placeholder="Search cases or decisions" value={query} onChange={event=>search(event.target.value)}/><select value={status} onChange={event=>filter(event.target.value)}><option value="">All statuses</option>{statuses.map(value=><option key={value}>{value}</option>)}</select></div>}
    {matches.slice(0,compact?3:undefined).map(row=><button key={row.id} className="line case" onClick={()=>open(row.snapshot)}>
      <ShieldAlert style={{color:colors[row.snapshot.risk_level]}}/><span className="grow"><b>{row.category}</b><small>#{row.id} · {row.user_id} · {stamp(row.updated)} · {row.status} {row.decision && ` · ${row.decision}`}</small></span><Risk row={row.snapshot}/></button>)}
    {!matches.length && <div className="empty"><ShieldCheck/><span>{rows.length?'No matches. Try a different filter.':'No incidents recorded yet.'}</span></div>}
  </Panel>
}

export function Monitoring({data, open}) {
  const [query, search] = useState('')
  const [level, filter] = useState('')
  return <Panel title="Snapshot stream" action={<small>Latest 200 · newest first</small>}>
    <div className="tools"><input placeholder="Employee, device, resource…" value={query} onChange={event=>search(event.target.value)}/><select value={level} onChange={event=>filter(event.target.value)}><option value="">All priorities</option>{Object.keys(colors).map(value=><option key={value}>{value}</option>)}</select></div>
    <Feed open={open} rows={data.activities.filter(row=>(!level || level===row.risk_level) && [row.user_id,row.department,row.device_id,row.resource,row.activity_type,row.threat_type].join(' ').toLowerCase().includes(query.toLowerCase()))}/>
  </Panel>
}

function ActivityVolume({rows}) {
  const [seconds, setSeconds] = useState(30)
  const buckets = new Map()
  for(const row of rows) {
    const interval = seconds*1000
    const start = Math.floor(Date.parse(row.timestamp)/interval)*interval
    buckets.set(start,(buckets.get(start)||0)+1)
  }
  const volume = [...buckets].sort(([left],[right])=>left-right).map(([start,count])=>({interval:time(start).slice(0,seconds<60?8:5),count}))
  return <Panel title="Activity volume" action={<div className="segmented" aria-label="Bucket size">
    {[30,60,300].map(size=><button key={size} aria-pressed={seconds===size} onClick={()=>setSeconds(size)}>{size<60?'30s':`${size/60}m`}</button>)}
  </div>}>
    <small className="chart-caption">{rows.length} recent snapshots · active intervals only</small>
    <Chart rows={volume} field="count" axis="interval"/>
  </Panel>
}

function Distribution({rows}) {
  const [focus, setFocus] = useState(null)
  const levels = Object.entries(colors).map(([name,color])=>({name,color,count:rows.filter(row=>row.risk_level===name).length}))
  const selected = levels.find(level=>level.name===focus)
  return <Panel title="Risk distribution" className="distribution">
    <div className="breakdown">
      <div className="dial">
        <svg viewBox="0 0 180 180" aria-hidden="true">
          <circle cx="90" cy="90" r="83" stroke="#ffffff42" strokeDasharray="1 4.215" strokeWidth="5"/>
          <circle cx="90" cy="90" r="68" stroke="#ffffff12" strokeWidth="13"/>
          {levels.map(({name,count,color},index)=>{
            const start = levels.slice(0,index).reduce((total,item)=>total+item.count,0)
            return count>0 && <circle key={name} cx="90" cy="90" r="68" pathLength={rows.length} transform="rotate(-90 90 90)" stroke={color} strokeWidth="13" strokeDasharray={`${count} ${rows.length}`} strokeDashoffset={-start} opacity={focus && focus!==name ? .2 : 1}/>
          })}
        </svg>
        <div><strong>{selected?.count??rows.length}</strong><small>{selected?.name??'Active users'}</small></div>
      </div>
      <div className="levels">{levels.map(level=><button key={level.name} aria-pressed={focus===level.name} onClick={()=>setFocus(level.name===focus?null:level.name)}>
        <i style={{background:level.color}}/>{level.name}<b>{level.count}</b>
      </button>)}</div>
    </div>
  </Panel>
}

export function Overview({data, open, go}) {
  const metrics = [['employees','Monitored',Users],['active','Active users',Radio],['incidents','Incidents',ShieldAlert],['critical','Open critical',Siren],['high','High or critical',TriangleAlert],['average','Avg. risk',Gauge]]
  return <>
    <section className="metrics">{metrics.map(([key,label,Icon])=><div key={key} data-metric={key}><span><Icon size={16}/>{label}</span><strong>{data.statistics[key]}{key==='average'&&<small>/ 100</small>}</strong></div>)}</section>
    <div className="split wide"><ActivityVolume rows={data.activities}/><Distribution rows={data.latest}/></div>
    <div className="split wide"><Cases rows={data.incidents} compact open={open} go={go}/><Panel title="Highest priority" action={<small>By account</small>}>
      {[...data.latest].sort((left,right)=>right.risk_score-left.risk_score).slice(0,3).map(row=><button className="line account" key={row.id} onClick={()=>open(row)}><b>{row.user_id}</b><small className="grow">{row.department}</small><Risk row={row}/></button>)}
    </Panel></div>
    <Panel title="Department risk" action={<small>Average of active accounts</small>}><div className="heat">{[...new Set(data.users.map(user=>user.department))].map(team=>{
      const rows = data.latest.filter(row=>row.department===team)
      const average = rows.length ? Math.round(rows.reduce((sum,row)=>sum+row.risk_score,0)/rows.length) : null
      return <div key={team} style={{background:`hsla(${160-1.6*average},80%,50%,.12)`}}>{team}<b>{average??'—'}</b></div>
    })}</div></Panel>
    <Panel title="Live activity" action={<button className="link" onClick={()=>go(1)}>View stream →</button>}><Feed rows={data.activities.slice(0,6)} open={open}/></Panel>
  </>
}
