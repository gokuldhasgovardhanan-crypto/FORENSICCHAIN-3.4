import * as grpc from '@grpc/grpc-js';
import {connect, signers} from '@hyperledger/fabric-gateway';
import {createHash, createPrivateKey, timingSafeEqual} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {createServer} from 'node:http';

const token=process.env.FC2_GATEWAY_TOKEN||'';
if(token.length<32)throw Error('Missing gateway token');
const hash=(s:string)=>createHash('sha256').update(s).digest();
const expected=hash('Bearer '+token);
const ids=JSON.parse(readFileSync(process.env.FC24_IDENTITIES||'identities.json','utf8'));
const deadline=(ms:number)=>()=>({deadline:Date.now()+ms});
function open(name:string,allowed:string[]){
 const id=ids[name];if(!allowed.includes(id.msp))throw Error('Invalid MSP mapping');
 const client=new grpc.Client(id.endpoint,grpc.credentials.createSsl(readFileSync(id.tls)),id.host?{'grpc.ssl_target_name_override':id.host}:{});
 const gateway=connect({client,identity:{mspId:id.msp,credentials:readFileSync(id.cert)},
 signer:signers.newPrivateKeySigner(createPrivateKey(readFileSync(id.key))),evaluateOptions:deadline(5000),endorseOptions:deadline(9000),submitOptions:deadline(9000),commitStatusOptions:deadline(16000)});
 const contract=gateway.getNetwork('fc2channel').getContract('fc2_anchors');
 return {msp:id.msp,contract,close(){gateway.close();client.close()}};
}
const orgs={police:open('police',['PoliceMSP','Org1MSP']),lab:open('lab',['LabMSP','Org2MSP']),judicial:open('judicial',['JudiciaryMSP','Org3MSP'])};
const uuid=(s:string)=>typeof s==='string'&&/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(s);
const digest=(s:string)=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
const json=(s:Uint8Array)=>JSON.parse(Buffer.from(s).toString('utf8'));
async function readAll(method:string,id:string){
 const rows=await Promise.all(Object.values(orgs).map(async o=>json(await o.contract.evaluate(method,{arguments:[id],endorsingOrganizations:[o.msp]}))));
 if(!rows.every(v=>JSON.stringify(v)===JSON.stringify(rows[0])))throw Error('Replica disagreement');
 return rows[0];
}
const server=createServer(async(req,res)=>{
 const reply=(status:number,data:unknown)=>{res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(JSON.stringify(data));};
 if(!timingSafeEqual(hash(req.headers.authorization||''),expected))return reply(401,{status:'DENIED'});
 try{
  if(req.method==='GET'&&req.url==='/ready')return reply(200,{msps:Object.values(orgs).map(o=>o.msp)});
  if(req.method==='GET'&&req.url?.startsWith('/v1/head/')){
   const id=req.url.slice(9);if(!uuid(id))return reply(422,{status:'INVALID_SUBJECT'});
   return reply(200,await readAll('GetHead',id));
  }
  if(req.method!=='POST'||!['/v1/anchors','/v1/verify'].includes(req.url||''))return reply(404,{status:'NOT_FOUND'});
  const parts:Buffer[]=[];let size=0;
  for await(const b of req){size+=b.length;if(size>4096)return reply(413,{});parts.push(b)}
  let p;try{p=JSON.parse(Buffer.concat(parts).toString())}catch{return reply(400,{})}
  if(!p||!uuid(p.event_id)||!uuid(p.subject)||!digest(p.digest)||!digest(p.previous)||!digest(p.binding)||
     !Number.isInteger(p.sequence)||p.sequence<1||!['EVENT','REGISTER','REQUEST','ACCEPT','REJECT'].includes(p.stage)||
     !['lab','police'].includes(p.org))return reply(422,{status:'INVALID_CHECKPOINT'});
  const org=p.org==='lab'?orgs.lab:orgs.police;
  const start=performance.now();
  let submitted=false;
  if(req.url==='/v1/anchors'){
   try{await org.contract.evaluateTransaction('GetAnchor',p.event_id)}
   catch{
    const proposal=org.contract.newProposal('AnchorEvent',{arguments:[p.event_id,p.subject,String(p.sequence),p.previous,p.digest,p.stage,p.binding]});
    const tx=await proposal.endorse();const commit=await tx.submit();const status=await commit.getStatus();
    if(!status.successful)return reply(409,{status:'INVALID_COMMIT'});
    submitted=true;
   }
  }
  // A valid commit may precede visibility on the other two peers. Retry only reads.
  let a:Record<string,string|number>={};
  for(let attempt=0;attempt<5;attempt++){
   try{a=await readAll('GetAnchor',p.event_id);break}
   catch(err){if(!submitted||attempt===4)throw err;await new Promise(resolve=>setTimeout(resolve,50*2**attempt))}
  }
  if(!['event_id','subject','digest','sequence','previous','stage','binding'].every(k=>p[k]===a[k])||a.msp!==org.msp||typeof a.tx_id!=="string"||!digest(a.tx_id))return reply(409,{status:'CHECKPOINT_CONFLICT'});
  return reply(200,{...a,status:'COMMITTED',submitted,replicas:3,elapsed_ms:performance.now()-start});
 }catch(err){
  if(process.env.FC24_DEBUG==='1')console.error(String(err));
  return reply(503,{status:'FABRIC_NOT_VERIFIED'});
 }
});
server.requestTimeout=50000;
server.listen(Number(process.env.PORT||8787),process.env.FC2_GATEWAY_BIND||'127.0.0.1');
process.on('SIGTERM',()=>server.close(()=>Object.values(orgs).forEach(o=>o.close())));
