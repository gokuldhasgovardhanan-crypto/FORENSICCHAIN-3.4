import {useState} from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import {BarChart,Bar,Cell,LabelList,XAxis,YAxis,CartesianGrid,ResponsiveContainer} from 'recharts';
import {FlaskConical, X, ArrowUpRight} from 'lucide-react';
import data from './study.json';
import './study.css';

const series = [
 {name:'Original',color:'#ffba66',...data.original},
 {name:'Recalibrated',color:'#8dbaff',...data.recalibrated},
 {name:'Expanded',color:'#62e2bd',...data.candidate}
];
export function Study(){
 const [mode,choose]=useState<'alarms'|'misses'>('alarms');
 const limit=mode==='alarms'?data.original.intact:data.original.altered;
 return <section className="panel study34">
  <div className="panel-head">
    <div><div className="over34"><FlaskConical size={15}/> SYNTHETIC STUDY · 3.4</div><h2>Seal inspection results</h2></div>
    <Dialog.Root><Dialog.Trigger asChild><button type="button" className="secondary">Study details <ArrowUpRight size={15}/></button></Dialog.Trigger>
      <Dialog.Portal><Dialog.Overlay className="shade34"/><Dialog.Content className="detail34">
       <Dialog.Title>How we tested the detector</Dialog.Title>
       <Dialog.Description>{data.views} generated views of 150 mock packages. Each package belongs to just one group.</Dialog.Description>
       <div className="key34">{Object.entries(data.items).map(([name,n])=><div key={name}>{name}<b>{n}</b></div>)}</div>
       <p>Only {data.intact_training_views} intact training views were used for the expanded memory bank. Validation counted missed changes twice as heavily as false alarms. The held-out test includes lighting shifts, repeat views, cuts, covers and peeling.</p>
       <p>These labels come from one image generator. The study does not measure performance on real seals. Both readings are advisory. A supervisor still reviews exceptions.</p>
       <h3>Local Fabric benchmark</h3><p>Caliper submitted independent registration transactions from the police and laboratory identities. These measurements are from the three-organisation lab.</p>
       <div className="scroll34"><table><thead><tr><th>Target</th><th>Success</th><th>Failed</th><th>Mean</th><th>Actual</th></tr></thead>
       <tbody>{data.bench.map(x=><tr key={x.target}><td>{x.target} TPS</td><td>{x.passed}</td><td>{x.failed}</td><td>{x.mean} s</td><td>{x.rate} TPS</td></tr>)}</tbody></table></div>
       <small>Expanded model · SHA-256</small><code>{data.artifact_sha256}</code>
       <Dialog.Close className="quiet close34" aria-label="Close study details"><X size={19}/></Dialog.Close>
      </Dialog.Content></Dialog.Portal>
    </Dialog.Root>
  </div>
  <div className="pair34"><div>
    <div className="switch34" role="group" aria-label="Error measure">{(['alarms','misses'] as const).map(k=><button key={k} type="button" aria-pressed={mode===k} onClick={()=>choose(k)}>{k==='alarms'?'False alarms':'Missed changes'}</button>)}</div>
    <div className="graph34" aria-hidden="true"><ResponsiveContainer width="100%" height={136}>
    <BarChart layout="vertical" data={series} margin={{top:6,bottom:4,right:30,left:0}}>
    <CartesianGrid stroke="#274449" horizontal={false} strokeDasharray="4 5"/>
    <XAxis type="number" domain={[0,limit]} hide/><YAxis dataKey="name" type="category" tickLine={false} axisLine={false} width={100} tick={{fill:'#b9cdd1',fontSize:12}}/>
    <Bar isAnimationActive={false} dataKey={mode} radius={[0,4,4,0]} barSize={15}>{series.map(s=><Cell key={s.name} fill={s.color}/>)}<LabelList dataKey={mode} position="right" fill="#fff" fontSize={13}/></Bar></BarChart>
    </ResponsiveContainer></div>
    <small aria-live="polite">Out of {limit} {mode==='alarms'?'intact':'changed'} test views. Lower is better.</small>
  </div><div className="scroll34"><table><thead><tr><th>Detector</th><th>False alarms</th><th>Missed</th><th>F1</th></tr></thead>
    <tbody>{series.map(s=><tr key={s.name}><td>{s.name}</td><td>{s.alarms}</td><td>{s.misses}</td><td>{s.f1.toFixed(3)}</td></tr>)}</tbody>
  </table><small>180 held-out views across 30 packages. Real-world accuracy is unknown.</small></div></div>
 </section>
}
