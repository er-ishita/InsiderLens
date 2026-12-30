import React, {useState} from 'react'
import {PieChart, Pie, Cell, Tooltip} from 'recharts'
import {Users, Radio, ShieldAlert, Siren, TriangleAlert, Gauge} from 'lucide-react'
import {Chart, Panel, Risk, Feed, colors, stamp, statuses, time} from './shared'

export function Cases({rows, open, compact=false}) {
  const [query, search] = useState('')
  const [status, filter] = useState('')
  const matches = rows.filter(row=>(!status || status===row.status) && [row.id,row.user_id,row.category,row.decision,row.snapshot.risk_level].join(' ').toLowerCase().includes(query.toLowerCase()))
  return <Panel title={compact?'Recent incidents':'Incident register'} action={<small>{matches.length} cases</small>}>
    {!compact && <div className="tools"><input placeholder="Search cases or decisions" value={query} onChange={event=>search(event.target.value)}/><select value={status} onChange={event=>filter(event.target.value)}><option value="">All statuses</option>{statuses.map(value=><option key={value}>{value}</option>)}</select></div>}
    {matches.slice(0,compact?4:undefined).map(row=><button key={row.id} className="line" onClick={()=>open(row.snapshot)}><span><b>#{row.id} · {row.user_id}</b> · {row.category}<small>{stamp(row.updated)} · {row.status} {row.decision && ` · ${row.decision}`}</small></span><Risk row={row.snapshot}/></button>)}
    {!matches.length && <p>No matching incidents. Trigger a scenario to investigate a flagged snapshot.</p>}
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

export function Overview({data, open, go}) {
  const metrics = [['employees','Monitored',Users],['active','Active users',Radio],['incidents','Incidents',ShieldAlert],['critical','Open critical',Siren],['high','High or critical',TriangleAlert],['average','Average risk',Gauge]]
  const buckets = new Map()
  for(const row of [...data.activities].reverse()) {
    const minute = Math.floor(Date.parse(row.timestamp)/60000)
    buckets.set(minute,(buckets.get(minute)||0)+1)
  }
  const volume = [...buckets].sort(([left],[right])=>left-right).map(([minute,count])=>({minute:time(minute*60000).slice(0,5),count}))
  const distribution = Object.keys(colors).map(name=>({name,value:data.latest.filter(row=>row.risk_level===name).length}))
  return <>
    <div className="metrics">{metrics.map(([key,label,Icon])=><section key={key}><Icon size={17}/>{label}<strong>{data.statistics[key]}</strong></section>)}</div>
    <div className="split wide"><Panel title="Activity volume" action={<small>Snapshots / minute · latest 200</small>}><Chart rows={volume} field="count" axis="minute"/></Panel>
      <Panel title="Risk distribution"><div className="flex items-center justify-around flex-wrap"><PieChart width={168} height={182}><Pie data={distribution} dataKey="value" innerRadius={58} outerRadius={76} stroke="none" isAnimationActive={false}>{distribution.map(item=><Cell key={item.name} fill={colors[item.name]}/>)}</Pie><Tooltip/></PieChart><div>{distribution.map(item=><div key={item.name} className="legend" style={{color:colors[item.name]}}>{item.name} · {item.value}</div>)}</div></div></Panel></div>
    <div className="split wide"><Cases rows={data.incidents} compact open={open}/><Panel title="Highest priority" action={<small>Latest per account</small>}>
      {[...data.latest].sort((left,right)=>right.risk_score-left.risk_score).slice(0,4).map(row=><button className="line" key={row.id} onClick={()=>open(row)}>{row.user_id} · {row.department}<Risk row={row}/></button>)}
    </Panel></div>
    <Panel title="Department risk" action={<small>Average of active accounts</small>}><div className="heat">{[...new Set(data.users.map(user=>user.department))].map(team=>{
      const rows = data.latest.filter(row=>row.department===team)
      const average = rows.length ? Math.round(rows.reduce((sum,row)=>sum+row.risk_score,0)/rows.length) : null
      return <div key={team} style={{background:`hsla(${160-1.6*average},80%,50%,.12)`}}>{team}<b>{average??'—'}</b></div>
    })}</div></Panel>
    <Panel title="Live activity" action={<button className="link" onClick={()=>go(1)}>View stream →</button>}><Feed rows={data.activities.slice(0,6)} open={open}/></Panel>
  </>
}
