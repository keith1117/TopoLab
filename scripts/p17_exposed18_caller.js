// Loaded into the tools-owning caller. File platform originals verbatim before any successor.
async function e2Dispatch(tools, {author, role, action, commit, onDecision}) {
  const first=Date.now();
  const cwd='/private/tmp/topolab-exposed18-run-e2';
  const contract='76f42976df70502dbb1d91f52e80c456b3f96ea5b686425cba02fde1bf027605';
  const producer='scientific-producer', auditor='scientific-auditor', preflight='resource-preflight';
  const allowed={ [producer]:['reserve','run','ack'], [auditor]:['reserve','run','ack','verify','gate'],
    [preflight]:['run','verify','gate'] };
  if(!allowed[role]?.includes(action)||author!==(role===producer?'/root':'/root/e2_numerical')||
     !/^[\da-f]{40}$/.test(commit)) throw Error('unregistered E2 caller, command or commit');
  // Synchronous delivery to the tool owner is the final caller endpoint. Copying the
  // already-delivered verdict into the append-only journal is a subsequent filing step.
  const receiver=onDecision??(typeof store==='function' ? (d=>store('e2-gate-'+d.role,d)) : null);
  if(action==='gate'&&typeof receiver!=='function') throw Error('caller verdict receiver required');
  const quote=s=>/^[a-zA-Z0-9_@%+=:,./-]+$/.test(s)?s:"'"+s.replaceAll("'","'\"'\"'")+"'";
  const command=words=>words.map(quote).join(' ');
  const python=cwd+'/.venv/bin/python';
  const cmd='exec '+command(['env',...['MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS',
    'OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'].map(k=>k+'=1'),python,'-I','-B',
    cwd+'/scripts/p17_exposed18_runtime.py',role,action]);
  const file=async(key,value)=>{
    const input={cmd:'exec '+command([python,'-I','-B',cwd+'/scripts/p17_exposed18_journal.py',
      role,action,key,JSON.stringify(value)]),workdir:cwd,max_output_tokens:512,yield_time_ms:1000};
    let r=await tools.exec_command(input);
    while(r.session_id!=null&&r.exit_code==null) r=await tools.write_stdin({
      session_id:r.session_id,chars:'',yield_time_ms:1000,max_output_tokens:512});
    if(r.exit_code!==0) throw Error('journal '+key+' failed: '+r.output);
  };
  await file('start',{contract_sha256:contract,role,action,author,commit,cmd,cwd,first_ms:first});
  const named={reserve:'预约',run:'执行',ack:'核验返回并交回本轮租约',verify:'独立核验原始返回',gate:'完成独立原始回放并判定'};
  const label=role===preflight?'仅用公开夹具的正式 B':role===producer?'完整面板科学生产':'完整面板独立数值审查';
  let args={cmd,workdir:cwd,sandbox_permissions:'require_escalated',
    justification:'是否允许依 E2 合同'+named[action]+label+'，保留外层实际退出、资源和时钟？',
    yield_time_ms:1000,max_output_tokens:8000};
  let tool='exec_command', index=0, session=null, r, last_ms, combined='', failedAt=null;
  let transportError=false;
  try{
    for(;index<4096;index++){
      const prefix=String(index).padStart(4,'0');
      await file(prefix+'-intent',{tool,arguments:args,ms:Date.now()});
      const request_ms=Date.now();
      try { r=await tools[tool](args); }
      catch(err){ failedAt=Date.now(); transportError=true; throw err; }
      last_ms=Date.now();
      await file(prefix+'-returned',{tool,arguments:args,requested_ms:request_ms,returned_ms:last_ms,result:r});
      combined+=r.output;
      if(r.exit_code!=null||r.session_id==null) break;
      session=r.session_id;
      tool='write_stdin';args={session_id:session,chars:'',yield_time_ms:30000,max_output_tokens:8000};
    }
    if(index===4096) throw Error('E2 polling bound reached');
    await file('terminal',{count:index+1,returned_ms:last_ms});
    if(r.exit_code!==0||r.session_id!=null) throw Error('E2 original exit='+r.exit_code+' '+combined);
    const packet=JSON.parse(combined);
    if(packet.commit!==commit||packet.contract_sha256!==contract||packet.role!==role||
       packet.action!==action) throw Error('E2 original binding differs');
    let decision=null;
    if(action==='gate'){
      if(packet.bound_status!=='PENDING_NATIVE_GATE_RETURN_AND_CALLER_CLOCK'||
         !Number.isSafeInteger(packet.deadline_ms)||!Number.isSafeInteger(packet.preceding_terminal_ms)||
         packet.preceding_terminal_ms>first) throw Error('independent gate start or bound differs');
      const status=role===preflight?'PASS_PREFLIGHT_RSS_EXIT_EMPIRICAL':'COMPLETE_EXPOSED_C_NUMERICAL_REVIEW';
      if(packet.status!==status) throw Error('independent gate verdict differs');
      const nativeFits=role===preflight || (Number.isFinite(packet.preceding_shared_native_seconds)&&
        Number.isFinite(packet.helper_native_seconds)&&Number.isFinite(packet.preceding_helper_charges)&&
        packet.preceding_shared_native_seconds+packet.helper_native_seconds+14<=240&&
        packet.preceding_helper_charges+10<=240);
      const received=Date.now();
      const okay=received>=last_ms&&received<=packet.deadline_ms&&nativeFits;
      decision={status:okay?'ACCEPT':'REJECT',reason:okay?'COMPLETE':'FINAL_CALLER_CLOCK_OR_RESOURCE',
        contract_sha256:contract,commit,author,role,action,original:packet,terminal_ms:last_ms,
        received_ms:received,deadline_ms:packet.deadline_ms};
      receiver(decision);
      await file('decision',decision);
      if(!okay) throw Error('late or over-budget independent gate original');
    }
    return {original:packet,decision,first_ms:first,returned_ms:last_ms,count:index+1,raw_stdout:combined,
      exit_code:r.exit_code};
  }catch(err){
    await file('exception',{error:String(err),observed_ms:failedAt??Date.now(),session,step:index,
      contract_sha256:contract,commit,role,action,author,
      error_kind:transportError?'PLATFORM_EXCEPTION':'CALLER_STOP',
      last_exit:r?.exit_code??null,last_result:r??null});
    throw err;
  }
}
