'use strict';
const {WorkloadModuleBase}=require('@hyperledger/caliper-core');
const {randomUUID,createHash}=require('node:crypto');
class Register extends WorkloadModuleBase {
  constructor(){super();this.n=0;}
  async submitTransaction(){
    const id=randomUUID(), org=(this.n++%2===0)?'police':'lab';
    const request={contractId:'fc2_anchors',contractFunction:'AnchorEvent',
      invokerIdentity:org,invokerMspId:org==='police'?'PoliceMSP':'LabMSP',
      contractArguments:[id,randomUUID(),'1','0'.repeat(64),createHash('sha256').update(id).digest('hex'),'REGISTER','0'.repeat(64)],readOnly:false};
    return this.sutAdapter.sendRequests(request);
  }
}
module.exports.createWorkloadModule=()=>new Register();
