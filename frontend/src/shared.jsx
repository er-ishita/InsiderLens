import React, {useEffect, useState} from 'react'
import {ResponsiveContainer, AreaChart, Area, Tooltip, XAxis, YAxis, CartesianGrid} from 'recharts'

export const colors = {Low:'#6bdcc4', Moderate:'#f2d480', High:'#ffa372', Critical:'#ff8092'}
export const time = value => new Date(value).toLocaleTimeString('en-GB')
export const stamp = value => new Date(value).toLocaleString('en-GB')
export const words = value => value.replaceAll('_',' ')
export const statuses = ['Open','Investigating','Reviewed','False positive','Resolved']
export const scenarios = {normal:'Normal activity', midnight:'Midnight login', compromise:'Account compromise', exfiltration:'Data exfiltration', backup:'Authorised bulk backup'}

export async function api(path, body, method = body === undefined ? 'GET' : 'POST') {
  const response = await fetch('/api/' + path, {method, headers:{'Content-Type':'application/json','X-InsiderLens':'dashboard'}, body:JSON.stringify(body)})
  const result = await response.json()
  if (!response.ok) throw Error(Array.isArray(result.detail) ? result.detail.map(item=>item.msg).join('; ') : result.detail || 'API unavailable')
  return result
}

export function useData(path, revision) {
  const [result, set] = useState({})
  useEffect(()=>{
    let current = true
    if(path) api(path).then(data=>current && set({path,data})).catch(error=>current && set({path,error:error.message}))
    return ()=>{current=false}
  },[path,revision])
  return result.path === path ? result : {}
}

export function Panel({title, action, children, className=''}) {
  return <section className={className}><header><h3>{title}</h3>{action}</header>{children}</section>
}

export function Risk({row}) {
  return <span className="risk" style={{color:colors[row.risk_level]}}>{row.risk_score} · {row.risk_level}</span>
}

export function Chart({rows, field, axis, color='#85caff'}) {
  const fillId = React.useId()
  return <ResponsiveContainer width="100%" height={185}><AreaChart data={rows} margin={{right:14,top:10}}>
    <defs><linearGradient id={fillId} x1="0" x2="0" y1="0" y2="1"><stop stopColor={color} stopOpacity={.36}/><stop offset="100%" stopColor={color} stopOpacity={0}/></linearGradient></defs>
    <CartesianGrid vertical={false} stroke="#ffffff19" strokeDasharray="3 5"/><XAxis axisLine={false} tickLine={false} tickMargin={9} dataKey={axis} minTickGap={22}/><YAxis axisLine={false} tickLine={false} width={32} allowDecimals={false}/>
    <Tooltip contentStyle={{background:'#14212f',borderColor:'#ffffff26',borderRadius:10}}/>
    <Area name={words(field)} type="monotone" dataKey={field} stroke={color} fill={`url(#${fillId})`} fillOpacity={1} strokeWidth={2.4} isAnimationActive={false} dot={rows.length===1}/>
  </AreaChart></ResponsiveContainer>
}

export function Feed({rows, open}) {
  return <div className="scroll"><table><thead><tr>{['Local time','Employee','Department','Activity','Device','Resource','Daily MB','Priority'].map(label=><th key={label}>{label}</th>)}</tr></thead>
    <tbody>{rows.map(row=><tr key={row.id} className={row.incident_id?'flag':''}>
      <td title={stamp(row.timestamp)}>{time(row.timestamp)}</td><td><button className="link" onClick={()=>open(row)}>{row.user_id}</button></td>
      <td>{row.department}</td><td>{words(row.activity_type)}</td><td>{row.device_id}</td><td>{row.resource}</td><td>{row.download_mb}</td><td><Risk row={row}/></td>
    </tr>)}</tbody></table>{!rows.length && <p>No matching snapshots.</p>}</div>
}

export function Evidence({row}) {
  const model = row.v2
  return <Panel title="Model evidence" action={<Risk row={row}/>}>
    <h3>{row.threat_type}</h3><p>V1 · {row.recommended_action}</p>
    <p>Observed: {row.device_id} · {row.new_device?'unfamiliar':'reported known'} · {row.failed_logins} failed logins · {row.approved_activity?'approved maintenance':'no approval'}{row.usb_connected?' · USB connected':''}{row.permission_violation?' · permission violation':''}</p>
    {row.risk_factors.map(reason=><div className="line" key={reason}>{words(reason)}</div>)}
    <p>XGBoost · {model.review?'Review':'Below threshold'} · {model.classifier_score.toFixed(4)} / cutoff {model.threshold.toFixed(4)}</p>
    <details><summary>SHAP contributions · log-odds</summary><p>Base {model.base_log_odds.toFixed(3)} · positive values increase the classifier output.</p>
      {Object.entries(model.shap_log_odds).sort((left,right)=>Math.abs(right[1])-Math.abs(left[1])).map(([key,value])=><div className="line" key={key}>{words(key)}<b>{value.toFixed(3)}</b></div>)}
    </details><p>Historical device peers: {model.historical_device_peers.join(', ') || 'None'}</p>
  </Panel>
}
