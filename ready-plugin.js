// Optional Pengu Loader module. No account data leaves the client.
export function init() {
  let since = null, sent = false, previous = '', status = 'waiting'
  async function poll() {
    const url = `http://127.0.0.1:59483/tftlab/v1/${status}`
    const cfg = await fetch(url, {cache:'no-store', signal:AbortSignal.timeout(1500)}).then(r => r.json())
    if (cfg.app !== 'TFTLab' || !Number.isInteger(cfg.delay) || cfg.delay < 0 || cfg.delay > 10) throw Error()
    const read = async path => {
      const r = await fetch(path, {cache:'no-store', signal:AbortSignal.timeout(2000)})
      if (!r.ok) throw Error()
      return r.json()
    }
    const session = await read('/lol-gameflow/v1/session')
    if (session.phase !== 'ReadyCheck') {
      since = null; sent = false; status = 'waiting'; return
    }
    const queue = session.gameData?.queue
    if (cfg.tftOnly !== false && queue?.gameMode !== 'TFT') {
      since = null; status = 'skipped'; return
    }
    if (sent) return
    const ready = '/lol-matchmaking/v1/ready-check'
    const check = await read(ready)
    if (check.state !== 'InProgress' || check.playerResponse !== 'None') {
      since = null
      status = 'waiting'
      return
    }
    const key = [session.gameData?.gameId,queue?.id,cfg.delay,cfg.tftOnly].join(':')
    if (key !== previous || since === null) since = Date.now()
    previous = key; status = 'pending'
    if (Date.now() - since < cfg.delay * 1000) return
    // Recheck the desktop switch immediately before the single action.
    const live = await fetch('http://127.0.0.1:59483/tftlab/v1/pending', {cache:'no-store',signal:AbortSignal.timeout(800)}).then(r=>r.json())
    if (live.app !== cfg.app || live.delay !== cfg.delay || live.tftOnly !== cfg.tftOnly) throw Error()
    sent = true
    const result = await fetch(ready + '/accept', {method:'POST',signal:AbortSignal.timeout(2000)})
    status = result.ok ? 'accepted' : 'failed'
  }
  async function tick() {
    let interval = 600
    try { await poll() }
    catch { since = null; status = 'failed'; interval = 2000 }
    setTimeout(tick,interval)
  }
  tick()
}
