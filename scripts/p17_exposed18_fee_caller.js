// Executed by the independent tools-owning caller on the reviewed revision.
async function publicFeeRelease(tools, {stage, commit, author}) {
  const attempt = 'p17-y-midplane-exposed18-20261204-e3';
  const contract = 'f46fc0113f4c6857d991599872569f57fff6e5b69f56f2d89d044fbdefb6c36b';
  const admin = '/private/tmp/topolab-exposed18-admin-e3';
  if (!['candidate', 'exact'].includes(stage) || !/^[a-f0-9]{40}$/.test(commit) ||
      author !== '/root/e3_independent') throw Error('Unregistered public release');
  const repo = '/private/tmp/topolab-exposed18-' + (stage === 'exact' ? 'run' : 'dev') + '-e3';
  const python = repo + '/.venv/bin/python';
  const fields = ['MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'OMP_NUM_THREADS',
    'OPENBLAS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'];
  const cmd = ['exec', 'env', ...fields.map(key => key + '=1'), python, '-I', '-B',
    repo + '/scripts/p17_exposed18_fee_release.py', stage].join(' ');
  const first = Date.now();
  const request = {cmd, workdir: repo, sandbox_permissions: 'require_escalated',
    justification: '是否允许独审在本轮冻结的 M2 环境中核验双份公开原件、整数费用及公开放行条件？本命令只读取公开证据与软件。',
    yield_time_ms: 1000, max_output_tokens: 12000};
  const file = async (key, value) => {
    const path = admin + '/public-' + stage + '-' + key + '.json';
    const raw = JSON.stringify(value);
    // The preallocated slot is consumed once by the sole registered caller.
    // A resumed call cannot replace an already recorded initial request.
    const change = key === 'intent'
      ? '*** Update File: ' + path + '\n@@\n-{"state":"AVAILABLE","commit":"' + commit + '"}'
      : '*** Add File: ' + path;
    await tools.apply_patch('*** Begin Patch\n' + change + '\n+' + raw + '\n*** End Patch');
  };
  const id = {attempt, stage, commit, author, contract_sha256: contract};
  await file('intent', {...id, start: first, request});
  const chain = [];
  let method = 'exec_command', args = request;
  try {
    while (chain.length < 240) {
      const t = Date.now();
      const result = await tools[method](args);
      const last = Date.now();
      const part = {method, args, t, last, result};
      chain.push(part);
      await file('return-' + String(chain.length).padStart(3, '0'), part);
      if (result.exit_code != null || result.session_id == null) {
        const original = {...id, start_ms: first, return_ms: last,
          exit_code: result.exit_code ?? null, chain,
          raw_combined_output: chain.map(row => row.result.output).join('')};
        await file('original', original);
        return original;
      }
      method = 'write_stdin';
      args = {session_id: result.session_id, chars: '', yield_time_ms: 1000, max_output_tokens: 12000};
    }
    throw Error('Public release did not deliver a complete return within the registered bound');
  } catch (error) {
    await file('exception', {...id, start_ms: first, observed_ms: Date.now(), error: String(error), chain});
    throw error;
  }
}
