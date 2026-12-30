import React, {useState} from 'react'
import {ReactFlow, Background, Controls, Position} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import {Panel, Chart, Evidence, Feed, useData, words, statuses, stamp, colors} from './shared'

function Comparison({uid, row}) {
  const {data:profile,error} = useData(`users/${uid}/profile`)
  if(!profile) return <p>{error || 'Loading baseline…'}</p>
  return <Panel title={`${uid} · ${profile.department}`} action={<small>{profile.role}</small>}>
    <p>Known devices: {profile.devices.join(', ')} · 30 daily snapshots</p>
    <div className="scroll"><table><thead><tr><th>Measure</th><th>Median</th><th>Team</th><th>Observed</th></tr></thead>
      <tbody>{['login_hour','files_accessed','sensitive_files','download_mb','failed_logins'].map(key=><tr key={key}><td>{words(key)}</td><td>{+profile[key].toFixed(2)}</td><td>{+profile.team[key].toFixed(2)}</td><td>{row?.[key]??'—'}</td></tr>)}</tbody></table></div>
    <details><summary>Login hours & sensitive file history</summary>
      <Chart rows={Array.from({length:24},(_,hour)=>({hour,days:profile.history.filter(sample=>sample.login_hour===hour).length}))} axis="hour" field="days"/>
      <Chart rows={profile.history} axis="date" field="sensitive_files"/>
    </details></Panel>
}

export function Behaviour({uid, revision, open}) {
  const {data:rows,error} = useData(`users/${uid}/risk-history`, revision)
  return <><div className="split"><Comparison uid={uid} row={rows?.[0]}/>{rows?.length?<Evidence row={rows[0]}/>:<Panel title="Observed activity"><p>{error || 'No snapshots yet. Trigger a scenario for this employee.'}</p></Panel>}</div>
    {rows?.length>0 && <><Panel title="Priority history"><Chart rows={[...rows].reverse()} axis="id" field="risk_score"/></Panel><Panel title="Account timeline"><Feed rows={rows} open={open}/></Panel></>}
  </>
}

export function Investigation({caseId, revision, act, go, open, replay}) {
  const path = `incidents/${caseId}`
  const {data:record,error} = useData(path,revision)
  const [note,write] = useState('')
  if(!record) return <p>{error || 'Loading evidence…'}</p>
  const row = record.events[0]
  return <>
    <section className="tools"><div className="gauge" style={{'--score':`${row.risk_score}%`,'--tone':colors[row.risk_level]}}><b>{row.risk_score}</b></div>
      <div className="grow"><h3>#{caseId} · {record.category}</h3><small>{stamp(record.created)} · {record.decision || 'No simulated decision'}</small></div>
      <select aria-label="Status" value={record.status} onChange={event=>act(path,{status:event.target.value},'PATCH')}>{statuses.map(value=><option key={value}>{value}</option>)}</select>
      <button onClick={()=>go(4)}>Relationship graph</button><button className="primary" onClick={()=>go(5)}>Simulate Futures →</button></section>
    <div className="split"><Comparison uid={record.user_id} row={row}/><Evidence row={row}/></div>
    <Panel title="Incident timeline"><Feed rows={record.events} open={open}/></Panel>
    <div className="split"><Panel title="Investigation notes"><form onSubmit={async event=>{event.preventDefault();if(await act(path+'/notes',{text:note}))write('')}}>
      <textarea maxLength={2000} value={note} placeholder="Evidence, resolution or false positive rationale…" onChange={event=>write(event.target.value)}/><button disabled={!note.trim()}>Add note</button></form>
      {record.notes.map(item=><p key={item.id}>{item.text}<small>{stamp(item.created)}</small></p>)}</Panel>
      <Panel title="Audit & saved forecasts">{record.simulations.map(run=><button className="line" key={run.id} onClick={()=>replay(run)}>Run #{run.id} · {run.selected || 'View comparison'} →</button>)}
        {record.audit.map(item=><div className="line" key={item.id}>{item.action}<small>{stamp(item.created)}</small></div>)}</Panel></div>
  </>
}

export function Graph({uid, caseId, revision}) {
  const [selected,select] = useState(null)
  const {data,error} = useData(`graph/${uid}`+(caseId?`?incident_id=${caseId}`:''),revision)
  if(!data?.nodes.length) return <p>{error || 'No observed links for this selection.'}</p>
  const counts = [0,0,0]
  const nodes = data.nodes.map(item=>{
    const column = ['Employee','Historical peer'].includes(item.kind)?0:['Department','Device'].includes(item.kind)?1:2
    const color = item.score>=80?colors.Critical:item.score>=60?colors.High:item.score>=30?colors.Moderate:colors.Low
    return {id:item.id,position:{x:column*330,y:counts[column]++*105},sourcePosition:Position.Right,targetPosition:Position.Left,
      data:{label:<>{item.label}<small>{item.kind}</small></>},style:{background:'#102338',color:'#e3f5ff',borderColor:color,width:175}}
  })
  const edges = data.edges.map((edge,index)=>({...edge,id:String(index),animated:edge.suspicious,style:{stroke:edge.suspicious?'#ff6688':'#5481a3',strokeWidth:2},labelStyle:{fill:'#ccddee'},labelBgStyle:{fill:'#0c1727'}}))
  const detail = data.nodes.find(item=>item.id===selected)
  return <Panel title="Relationship explorer" action={<small>Dashed red · flagged link</small>}>
    <div style={{height:450}}><ReactFlow key={nodes.length} nodes={nodes} edges={edges} fitView nodesDraggable={false} nodesConnectable={false} onNodeClick={(_,node)=>select(node.id)} colorMode="dark"><Controls showInteractive={false}/><Background/></ReactFlow></div>
    <p>{detail?`${detail.kind} · ${detail.label} · ${edges.filter(edge=>[edge.source,edge.target].includes(selected)).length} links`:'Select a node for details. Drag to pan, scroll to zoom.'} · Border = highest linked activity priority, not attribution.</p>
  </Panel>
}
