import type { EngineInterface, Register, SessionRateLimit } from 'claude-code'

const waiting = new Set<string>()

/** Plan limitlerini ve izin bekleyen oturumu claude_kullanim.py için diske yazar. */
export const register: Register = on => {
  // Oturum transkriptinde izin isteğinin izi yok; işaret dosyasıyla bildirilir.
  // Alt ajanın işareti ana oturumunkinden ayrı dosyadır: <oturum>.<ajan>
  on('classic.PermissionRequest', async ($, e, next) => {
    const text = e.agent_id ? `${e.agent_type ?? ''}\t${e.tool_name}` : e.tool_name
    await mark($, flagKey(e.session_id, e.agent_id), text)

    return next(e)
  })

  on('classic.PostToolUse', async ($, e, next) => {
    await clear($, flagKey(e.session_id, e.agent_id))

    return next(e)
  })

  on('classic.PostToolUseFailure', async ($, e, next) => {
    await clear($, flagKey(e.session_id, e.agent_id))

    return next(e)
  })

  on('classic.PermissionDenied', async ($, e, next) => {
    await clear($, flagKey(e.session_id, e.agent_id))

    return next(e)
  })

  on('classic.SubagentStop', async ($, e, next) => {
    await clear($, flagKey(e.session_id, e.agent_id))

    return next(e)
  })

  on('classic.Stop', async ($, e, next) => {
    await clearSession($, e.session_id)

    return next(e)
  })

  on('session.measure', async ($, e, next) => {
    if (e.changed.includes('rateLimits')) await save($, e.rateLimits)

    return next(e)
  })

  // Yüzde değişmese de her yanıtta verinin yaşı tazelenir.
  on('turn.complete', async ($, e, next) => {
    if (e.agentId === undefined && e.usage) {
      await save($, (await $.session.usage()).rateLimits)
    }

    return next(e)
  })
}

function flagKey(sessionId: string, agentId?: string) {
  return agentId ? `${sessionId}.${agentId}` : sessionId
}

async function clear($: EngineInterface, key: string) {
  if (!waiting.delete(key)) return
  await write($, key, '')
}

async function clearSession($: EngineInterface, sessionId: string) {
  for (const key of [...waiting]) {
    if (key === sessionId || key.startsWith(`${sessionId}.`)) await clear($, key)
  }
}

async function claudeDir($: EngineInterface) {
  const home = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME'))

  return (await $.env.get('CLAUDE_CONFIG_DIR')) ?? `${home}/.claude`
}

async function mark($: EngineInterface, key: string, text: string) {
  waiting.add(key)
  await write($, key, text)
}

async function write($: EngineInterface, key: string, text: string) {
  await $.fs.write(`${await claudeDir($)}/kullanim_izin/${key}`, text)
}

async function save($: EngineInterface, limits: SessionRateLimit[]) {
  const path = `${await claudeDir($)}/kullanim_limitleri.json`
  const seenAt = (await $.clock.now()) / 1000

  const fresh = limits.flatMap(l =>
    l.resetsAt
      ? [[l.kind, { used_percentage: l.percentUsed, resets_at: Date.parse(l.resetsAt) / 1000, seen_at: seenAt }]]
      : [],
  )
  if (fresh.length === 0) return

  let old = {}
  try {
    old = JSON.parse(await $.fs.read(path))
  } catch {
    // Dosya henüz yok ya da yarım yazılmış.
  }
  await $.fs.write(path, JSON.stringify({ ...old, ...Object.fromEntries(fresh) }))
}
