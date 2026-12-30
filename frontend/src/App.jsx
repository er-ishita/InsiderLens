import React, {useEffect, useRef, useState} from 'react'
import {createRoot} from 'react-dom/client'
import {PanelsTopLeft, Radio, Fingerprint, ScanSearch, Network, GitFork, History, SlidersHorizontal, PanelLeft, Play, Pause, Cpu, Zap, CalendarDays} from 'lucide-react'
import '@fontsource-variable/manrope/index.css'
import {api, Panel, scenarios, Evidence} from './shared'
import {Overview, Monitoring, Cases} from './Overview'
import {Behaviour, Investigation, Graph} from './Analysis'
import Futures from './Futures'
import './style.css'

const pages = [['Overview',PanelsTopLeft],['Live Monitoring',Radio],['Behavioural Intelligence',Fingerprint],['Threat Investigation',ScanSearch],['Relationship Graph',Network],['Multiverse Simulator',GitFork],['Incident History',History],['Simulation Controls',SlidersHorizontal]]

function App() {
  const [page,navigate] = useState(0)
  const [collapsed,toggle] = useState(false)
  const [data,setData] = useState(null)
  const [offline,disconnect] = useState(false)
  const [error,fail] = useState('')
  const [uid,user] = useState('EMP_042')
  const [caseId,select] = useState(null)
  const [saved,save] = useState(null)
  const [kind,scenario] = useState('exfiltration')
  const [last,show] = useState(null)
  const [alert,notify] = useState(null)
  const [speed,setSpeed] = useState(1)
  const [version,bump] = useState(0)
  const sequence = useRef(0)
  const newest = useRef(null)
  async function refresh() {
    const request = ++sequence.current
    try {
      const next = await api('dashboard')
      if(request!==sequence.current)return
      const latest = Math.max(0,...next.incidents.map(item=>item.id))
      if(newest.current!==null && latest>newest.current)notify(next.incidents.find(item=>item.id===latest).snapshot)
      newest.current=latest
      setData(next)
      disconnect(false)
    } catch {if(request===sequence.current)disconnect(true)}
  }
  useEffect(()=>{refresh();const timer=setInterval(refresh,2000);return ()=>clearInterval(timer)},[])
  async function act(path,body={},method='POST') {
    fail('')
    try {
      const response=await api(path,body,method)
      await refresh()
      bump(value=>value+1)
      return response
    } catch(problem){fail(problem.message);return null}
  }
  if(!data)return <main>{offline?'Cannot reach the API. Retrying…':'Connecting to InsiderLens…'}</main>
  const incident=data.incidents.find(item=>item.id===caseId) || data.incidents[0]
  const running=data.scenario.running
  const revision=`${data.activities[0]?.id}-${version}`
  function go(index) {
    save(null)
    if(window.innerWidth<=1050)toggle(false)
    if(index===3 && incident){select(incident.id);user(incident.user_id)}
    navigate(index)
    window.scrollTo(0,0)
  }
  function open(row) {
    go(row.incident_id?3:2);user(row.user_id);select(row.incident_id);notify(null)
  }
  async function trigger() {
    const row=await act('scenario/trigger',{user_id:uid,scenario:kind})
    if(row){show(row);select(row.incident_id)}
  }
  const employee=<select aria-label="Employee" value={uid} onChange={event=>{user(event.target.value);select(null);show(null)}}>{data.users.map(item=><option key={item.id} value={item.id}>{item.id} · {item.department}</option>)}</select>
  const casePicker=<select aria-label="Incident" value={page===4?caseId??'':incident?.id??''} onChange={event=>{
    const item=data.incidents.find(item=>item.id===Number(event.target.value));select(item?.id??null);if(item)user(item.user_id);save(null)
  }}>{page===4 && <option value="">All account events</option>}{data.incidents.map(item=><option key={item.id} value={item.id}>#{item.id} · {item.user_id} · {item.category}</option>)}</select>
  const controls=<div className="tools"><div className="transport"><select aria-label="Replay speed" value={running?data.scenario.speed:speed} onChange={event=>{const value=Number(event.target.value);setSpeed(value);if(running)act('scenario/start?speed='+value)}}>{[1,2,4,6].map(value=><option key={value} value={value}>{value}×</option>)}</select>
    <button onClick={()=>act(running?'scenario/pause':'scenario/start?speed='+speed)}>{running?<Pause/>:<Play/>}{running?'Pause':'Start live'}</button></div>
    {page!==7 && <button className="primary" onClick={()=>go(7)}><Zap/>Trigger scenario</button>}</div>
  return <div className={collapsed?'shell narrow':'shell'}>
    <aside><div className="brand"><svg viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <path d="M3 18Q18 -5 33 18Q18 41 3 18Z" stroke="currentColor" strokeWidth="2.6"/>
      <circle cx="18" cy="18" r="6" stroke="currentColor" strokeWidth="3"/><circle cx="21" cy="15" r="2.7" fill="white"/>
    </svg><span>Insider<b>Lens</b></span></div>
      {Object.entries({'Monitor':[0,1,2],'Investigate':[3,4,6],'Simulate':[5,7]}).map(([group,indices])=><nav key={group} aria-label={group}>
        <small>{group}</small>{indices.map(index=>{
          const [label,Icon]=pages[index]
          return <button key={label} title={label} aria-label={label} aria-current={page===index?'page':undefined} className={page===index?'active':''} onClick={()=>go(index)}><Icon/><span>{label}</span></button>
        })}
      </nav>)}
      <footer title={offline?'ML offline':'Isolation Forest / XGBoost'}><Cpu/><span>ML engines · {data.ml.engine}<small>{offline?'Offline':'Connected'}</small></span></footer></aside>
    <div className="workspace"><div className="bar"><button aria-label="Toggle sidebar" onClick={()=>toggle(!collapsed)}><PanelLeft/></button><span>InsiderLens</span><small className="grow">/ &nbsp; Synthetic organisation</small>
      <time><CalendarDays size={15}/>{new Date().toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})}</time>
      <b className={offline?'offline':running?'live':''}>{offline?'Offline':running?'Live':'Paused'}</b></div>
      <main><div className="heading"><h1>{pages[page][0]}</h1>{controls}</div>
        {offline && <p role="alert">Disconnected · showing stale data. Retrying…</p>}
        {error && <button role="alert" onClick={()=>fail('')}>{error} ×</button>}
        {alert && <div className="tools notice"><button className="link" onClick={()=>open(alert)}>New incident #{alert.incident_id} · {alert.user_id} · {alert.threat_type} →</button><button onClick={()=>notify(null)}>Dismiss</button></div>}
        {[2,3,4,5].includes(page) && <div className="tools">{[2,4].includes(page)&&employee}{[3,4,5].includes(page)&&incident&&casePicker}</div>}
        {page===0 && <Overview {...{data,open,go}}/>}
        {page===1 && <Monitoring {...{data,open}}/>}
        {page===2 && <Behaviour {...{uid,revision,open}}/>}
        {[3,5].includes(page)&&!incident && <Panel title="No incidents yet"><button onClick={()=>go(7)}>Choose a scenario →</button></Panel>}
        {page===3 && incident && <Investigation key={incident.id} caseId={incident.id} {...{revision,act,go,open}} replay={run=>{save(run);navigate(5)}}/>}
        {page===4 && <Graph uid={caseId?incident?.user_id??uid:uid} {...{caseId,revision}}/>}
        {page===5 && incident && <Futures key={`${incident.id}-${saved?.id}`} {...{incident,act,saved}}/>}
        {page===6 && <Cases rows={data.incidents} open={open}/>}
        {page===7 && <div className="split"><Panel title="Enterprise replay"><p>Choose an independent synthetic daily snapshot. Live replay adds normal snapshots every {3/(running?data.scenario.speed:speed)} seconds.</p>
          <div className="stack">{employee}<select aria-label="Scenario" value={kind} onChange={event=>scenario(event.target.value)}>{Object.entries(scenarios).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select>
          <button className="primary" onClick={trigger}><Zap/>Trigger {scenarios[kind]}</button>
          {data.public_demo ? <small>Public demo · Reset is disabled.</small> : <button onClick={async()=>{if(confirm('Erase all demo events, cases, notes and decisions and reseed?') && await act('scenario/reset')){select(null);show(null);notify(null);setSpeed(1)}}}>Reset demo data</button>}</div>
          </Panel>{last && <div className="stack"><button onClick={()=>open(last)}>{last.user_id} · {last.activity_type} · {last.download_mb} MB · {last.incident_id?'Investigate':'View profile'} →</button><Evidence row={last}/></div>}</div>}
        <small>{data.public_demo && 'Public demo · Notes and actions are visible to everyone. '}Synthetic data only · Risk indicates review priority, not intent. No real controls are applied.</small>
      </main></div></div>
}

createRoot(document.getElementById('root')).render(<App/>)
