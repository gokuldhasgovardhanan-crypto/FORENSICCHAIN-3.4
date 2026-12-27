"""Three local MSPs, Fabric CA clients, Raft orderer, mutual verification via gateways."""
import json,os,subprocess as sp,sys,time,shutil,socket,secrets,tempfile,atexit,signal,hashlib,tarfile
from pathlib import Path
import yaml
REPO=Path(__file__).resolve().parents[2]
ROOT=Path(os.environ['FC24_HOME']).resolve()
BIN=Path(shutil.which('peer')).parent
CONFIG=Path(os.getenv("FC24_CONFIG",BIN.parent/'config')).resolve()
CHANNEL='fc2channel'
CC='fc2_anchors'
NAMES=['police','lab','judicial']
MSPS=['PoliceMSP','LabMSP','JudiciaryMSP']
PORTS=[17051,18051,19051]
ADDR='127.0.0.1'
PROCESSES=[]
os.umask(0o077)
def env(**d):
    return {**os.environ,'FABRIC_LOGGING_SPEC':'WARN',**{k:str(v) for k,v in d.items()}}
def call(*args,E=None,cwd=ROOT,timeout=100):
    p=sp.run(list(map(str,args)),cwd=cwd,env=E or env(),text=True,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=timeout)
    if p.returncode:
        if 'fabric-ca' in str(args[0]):raise RuntimeError('Enrollment failed, inspect private CA logs')
        raise RuntimeError(str(args[:3])+' '+p.stdout[-1750:])
    return p.stdout
def spawn(name,*args,E=None,cwd=ROOT):
    with (ROOT/(name+'.log')).open('ab') as f:
        p=sp.Popen(list(map(str,args)),cwd=cwd,env=E or env(),stdout=f,stderr=f)
    PROCESSES.append(p);return p
def stop():
    for p in reversed(PROCESSES):
        if p.poll() is None:p.terminate()
    for p in PROCESSES:
        try:p.wait(timeout=4)
        except sp.TimeoutExpired:p.kill()
atexit.register(stop)
def ready(port,p):
    for _ in range(160):
        if p.poll()!=None:break
        try:
            with socket.create_connection((ADDR,port),timeout=.2):return
        except OSError:time.sleep(.12)
    raise RuntimeError('Service unavailable on '+str(port))
def retry(fn,n=25):
    for _ in range(n-1):
        try:return fn()
        except RuntimeError:time.sleep(.45)
    return fn()
def org(i):return ROOT/'crypto/peerOrganizations'/(NAMES[i]+'.example.test')
def peerpath(i):return org(i)/'peers'/('peer0.'+org(i).name)
def one(folder):return next(folder.glob('*'))
def local(i):
    return env(FABRIC_CFG_PATH=ROOT/NAMES[i],CORE_PEER_ADDRESS=f'{ADDR}:{PORTS[i]}',CORE_PEER_LOCALMSPID=MSPS[i],
        CORE_PEER_MSPCONFIGPATH=org(i)/'users'/('Admin@'+org(i).name)/'msp',
        CORE_PEER_TLS_ENABLED='true',CORE_PEER_TLS_ROOTCERT_FILE=peerpath(i)/'tls/ca.crt')
def yfile(name,obj):
    (ROOT/name).write_text(yaml.safe_dump(obj,sort_keys=False))
def policy(typ,rule):return {'Type':typ,'Rule':rule}
def entity(msp,folder,order=False):
    ops={'Readers':'member','Writers':'member','Admins':'admin'}
    if not order:ops['Endorsement']='peer'
    d=dict(Name=msp,ID=msp,MSPDir=str(folder/'msp'),Policies={k:policy('Signature',f"OR('{msp}.{v}')") for k,v in ops.items()})
    if order:d['OrdererEndpoints']=[ADDR+':17050']
    return d
def policies(app=False,ordering=False):
    d={'Readers':'ANY Readers','Writers':'ANY Writers','Admins':'MAJORITY Admins'}
    if app:d.update(LifecycleEndorsement='MAJORITY Endorsement',Endorsement='MAJORITY Endorsement')
    if ordering:d['BlockValidation']='ANY Writers'
    return {k:policy('ImplicitMeta',v) for k,v in d.items()}
OSORG=ROOT/'crypto/ordererOrganizations/order.example.test'
OSN=OSORG/'orderers/orderer.order.example.test'
TLS=OSN/'tls'
BLOCK=ROOT/'fc2channel.block'
def configure():
    spec=lambda name:dict(Name=name,Domain=name+'.example.test',EnableNodeOUs=True)
    yfile('crypto.yaml',dict(OrdererOrgs=[dict(**spec('order'),Specs=[dict(Hostname='orderer',SANS=[ADDR,'localhost'])])],
        PeerOrgs=[dict(**spec(name),Template=dict(Count=1,SANS=[ADDR,'localhost']),Users=dict(Count=0)) for name in NAMES]))
    call('cryptogen','generate','--config=crypto.yaml','--output=crypto')
    entities=[entity(MSPS[i],org(i)) for i in range(3)]
    for i,e in enumerate(entities):e['AnchorPeers']=[dict(Host=ADDR,Port=PORTS[i])]
    server=str(TLS/'server.crt')
    order=dict(OrdererType='etcdraft',EtcdRaft=dict(Consenters=[dict(Host=ADDR,Port=17050,ClientTLSCert=server,ServerTLSCert=server)]),
          BatchTimeout='500ms',BatchSize=dict(MaxMessageCount=10,AbsoluteMaxBytes='10 MB',PreferredMaxBytes='2 MB'),
          Organizations=[entity('OrdererMSP',OSORG,True)],Policies=policies(ordering=True),Capabilities={'V2_0':True})
    profile=dict(Policies=policies(),Capabilities={'V2_0':True},Orderer=order,
                 Application=dict(Organizations=entities,Policies=policies(app=True),Capabilities={'V2_5':True}))
    yfile('configtx.yaml',dict(Profiles=dict(FC24=profile)))
    call('configtxgen','-profile','FC24','-channelID',CHANNEL,'-outputBlock',BLOCK,E=env(FABRIC_CFG_PATH=ROOT))
    builder=ROOT/'builder/bin';builder.mkdir(parents=True)
    for name,body in {'detect':"""grep -Eq '"type" *: *"ccaas"' "$2/metadata.json" """,
      'build':'cp "$1/connection.json" "$3/connection.json"',
      'release':'mkdir -p "$2/chaincode/server"; cp "$1/connection.json" "$2/chaincode/server/connection.json"'}.items():
        path=builder/name;path.write_text('#!/bin/sh\nset -eu\n'+body+'\n');path.chmod(0o700)
    for i,name in enumerate(NAMES):
        (ROOT/name).mkdir()
        cfg=yaml.safe_load((CONFIG/'core.yaml').read_text())
        a=peerpath(i);port=PORTS[i];ep=f'{ADDR}:{port}'
        peer=cfg['peer']
        peer.update(id=name,listenAddress=ep,address=ep,addressAutoDetect=False,localMspId=MSPS[i],mspConfigPath=str(a/'msp'),
          fileSystemPath=str(ROOT/name/'ledger'),chaincodeAddress=f'{ADDR}:{port+1}',chaincodeListenAddress=f'{ADDR}:{port+1}')
        peer['tls'].update(enabled=True,cert={'file':str(a/'tls/server.crt')},key={'file':str(a/'tls/server.key')},rootcert={'file':str(a/'tls/ca.crt')})
        peer['gossip'].update(bootstrap='',externalEndpoint=ep,endpoint=ep,useLeaderElection=False,orgLeader=True)
        cfg['operations']['listenAddress']=f'{ADDR}:{port+2}'
        cfg['chaincode']['externalBuilders']=[dict(name='fc24',path=str(builder.parent))]
        cfg['vm']['endpoint']=''
        yfile(name+'/core.yaml',cfg)
    shutil.copy(CONFIG/'orderer.yaml',ROOT/'orderer.yaml')

def enroll(i):
    name=NAMES[i]; ca=org(i)/'ca';home=ROOT/('ca-'+name);home.mkdir()
    port=PORTS[i]+3;secret=secrets.token_hex(22);clientsecret=secrets.token_hex(22)
    E=env(FABRIC_CA_SERVER_HOME=home,FABRIC_CA_CLIENT_HOME=home/'registrar')
    cert=next(ca.glob('*.pem'));key=next(ca.glob('*_sk'))
    p=spawn('ca-'+name,'fabric-ca-server','start','-b','operator:'+secret,'--address',ADDR,'-p',port,
          '--ca.certfile',cert,'--ca.keyfile',key,'--tls.enabled','--tls.certfile',peerpath(i)/'tls/server.crt','--tls.keyfile',peerpath(i)/'tls/server.key',E=E,cwd=home)
    ready(port,p)
    endpoint=f'{ADDR}:{port}'
    def client(*args):
        r=sp.run(['fabric-ca-client',*map(str,args),'--tls.certfiles',str(peerpath(i)/'tls/ca.crt')],cwd=home,env=E,stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
        if r.returncode:raise RuntimeError(r.stdout.replace(secret,'***').replace(clientsecret,'***')[-650:])
    client('enroll','-u',f'https://operator:{secret}@{endpoint}')
    attr='fc2.anchor=true:ecert' if i<2 else 'fc2.audit=true:ecert'
    client('register','--id.name',name,'--id.type','client','--id.secret',clientsecret,'--id.attrs',attr,'-u','https://'+endpoint)
    path=ROOT/name/'client'
    client('enroll','-u',f'https://{name}:{clientsecret}@{endpoint}','-M',path)
    p.terminate();p.wait(timeout=8)
    return dict(msp=MSPS[i],host='localhost',endpoint=f'{ADDR}:{PORTS[i]}',tls=str(peerpath(i)/'tls/ca.crt'),
                cert=str(one(path/'signcerts')),key=str(one(path/'keystore')))

def start_orderer():
    e=env(FABRIC_CFG_PATH=ROOT,ORDERER_GENERAL_LOCALMSPID='OrdererMSP',ORDERER_GENERAL_LOCALMSPDIR=OSN/'msp',
        ORDERER_GENERAL_LISTENADDRESS=ADDR,ORDERER_GENERAL_LISTENPORT=17050,ORDERER_GENERAL_BOOTSTRAPMETHOD='none',
        ORDERER_GENERAL_TLS_ENABLED='true',ORDERER_GENERAL_TLS_PRIVATEKEY=TLS/'server.key',ORDERER_GENERAL_TLS_CERTIFICATE=TLS/'server.crt',
        ORDERER_GENERAL_TLS_ROOTCAS=f'[{TLS}/ca.crt]',ORDERER_GENERAL_CLUSTER_CLIENTCERTIFICATE=TLS/'server.crt',ORDERER_GENERAL_CLUSTER_CLIENTPRIVATEKEY=TLS/'server.key',
        ORDERER_GENERAL_CLUSTER_ROOTCAS=f'[{TLS}/ca.crt]',ORDERER_ADMIN_LISTENADDRESS=ADDR+':17054',ORDERER_ADMIN_TLS_ENABLED='true',
        ORDERER_ADMIN_TLS_CERTIFICATE=TLS/'server.crt',ORDERER_ADMIN_TLS_PRIVATEKEY=TLS/'server.key',ORDERER_ADMIN_TLS_CLIENTROOTCAS=f'[{TLS}/ca.crt]',
        ORDERER_CHANNELPARTICIPATION_ENABLED='true',ORDERER_OPERATIONS_LISTENADDRESS=ADDR+':17055',ORDERER_FILELEDGER_LOCATION=ROOT/'blocks',
        ORDERER_CONSENSUS_WALDIR=ROOT/'wal',ORDERER_CONSENSUS_SNAPDIR=ROOT/'snap')
    p=spawn('orderer','orderer',E=e);ready(17054,p)
    if (ROOT/'initialized').exists(): return
    call('osnadmin','channel','join','-o',ADDR+':17054','--ca-file',TLS/'ca.crt','--client-cert',TLS/'server.crt',
        '--client-key',TLS/'server.key','--channelID',CHANNEL,'--config-block',BLOCK)
def deploy():
    start_orderer()
    for i in range(3):
        p=spawn(NAMES[i],os.getenv('FC24_PEER_BIN','peer'),'node','start',E=env(FABRIC_CFG_PATH=ROOT/NAMES[i]))
        ready(PORTS[i],p)
        if (ROOT/'initialized').exists():continue
        call('peer','channel','join','-b',BLOCK,E=local(i))
    if (ROOT/'initialized').exists():
        ccid='fc24:'+hashlib.sha256((ROOT/'contract.tar.gz').read_bytes()).hexdigest()
        ready(12999,spawn('contract',ROOT/'fc24cc',E=env(FC24_CC_ID=ccid)))
        for i in range(3):
            retry(lambda:call('peer','lifecycle','chaincode','querycommitted','-C',CHANNEL,'-n',CC,E=local(i)))
        print('Existing ledgers reopened',flush=True)
        return
    print('All three peers joined',flush=True)
    (ROOT/'metadata.json').write_text(json.dumps(dict(type='ccaas',label='fc24',path='')))
    (ROOT/'connection.json').write_text(json.dumps(dict(address=ADDR+':12999',dial_timeout='8s',tls_required=False)))
    def tar(label,names):
        with tarfile.open(ROOT/label,'w:gz') as f:
            for name in names:f.add(ROOT/name,arcname=name)
    tar('code.tar.gz',['connection.json']);tar('contract.tar.gz',['metadata.json','code.tar.gz'])
    prefix=['peer','lifecycle','chaincode']
    ccid='fc24:'+hashlib.sha256((ROOT/'contract.tar.gz').read_bytes()).hexdigest()
    cc=spawn('contract',ROOT/'fc24cc',E=env(FC24_CC_ID=ccid));ready(12999,cc)
    common=['-o',ADDR+':17050','--tls','--cafile',TLS/'ca.crt','--channelID',CHANNEL,'--name',CC,'--version','2.4','--sequence','1',
        '--signature-policy',"OutOf(2,'PoliceMSP.peer','LabMSP.peer','JudiciaryMSP.peer')"]
    peers=[]
    for i in range(3):
        call(*prefix,'install','contract.tar.gz',E=local(i))
        retry(lambda:call(*prefix,'approveformyorg',*common,'--package-id',ccid,E=local(i)),4)
        peers+=['--peerAddresses',f'{ADDR}:{PORTS[i]}','--tlsRootCertFiles',str(peerpath(i)/'tls/ca.crt')]
    call(*prefix,'commit',*common,*peers,E=local(0))
    for i in range(3):
        print(NAMES[i],call(*prefix,'querycommitted','-C',CHANNEL,'-n',CC,E=local(i))[-230:],flush=True)

def main():
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(0))
    print('Working directory',ROOT,flush=True)
    if not (ROOT/'initialized').exists():
        ROOT.mkdir(parents=True,exist_ok=False)
        if os.getenv('FC24_PREBUILT'):
            shutil.copy(os.environ['FC24_PREBUILT'],ROOT/'fc24cc')
        else:
            call('go','build','-buildvcs=false','-o',ROOT/'fc24cc','.',cwd=REPO/'blockchain/chaincode',timeout=420)
        configure()
        identities={name:enroll(i) for i,name in enumerate(NAMES)}
        (ROOT/'identities.json').write_text(json.dumps(identities))
        print('Three enrollment certificates created',flush=True)
    deploy()
    (ROOT/'initialized').write_text('2.4')
    os.environ.update(FC24_IDENTITIES=str(ROOT/'identities.json'),FC2_FABRIC_URL='http://127.0.0.1:8787',
                     FC2_GATEWAY_TOKEN=os.getenv('FC2_GATEWAY_TOKEN') or secrets.token_hex(32),FC2_ALLOW_LOCAL_CUSTODY='0',FC2_LOCAL_HTTP='1')
    node=spawn('gateway','node','dist/server.js',cwd=REPO/'blockchain/gateway')
    ready(8787,node)
    time.sleep(4)
    print("Gateway ready",flush=True)
    if len(sys.argv)>1:call_cmd=sys.argv[1:]
    else:call_cmd=None
    if call_cmd:sp.run(call_cmd,cwd=REPO,check=True)
    else:
        while True:
            time.sleep(3)
            if any(p.poll() is not None for p in PROCESSES if p is node or p.args[0] not in ('fabric-ca-server',)):
                raise RuntimeError('Network process stopped')
if __name__=='__main__':main()
