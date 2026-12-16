import type { EngineInterface, Register, SessionRateLimit } from 'claude-code'

let isWaiting = false

/** Plan limitlerini ve izin bekleyen oturumu claude_kullanim.py için diske yazar. */
export const register: Register = on => {
  // Oturum transkriptinde izin isteğinin izi yok; işaret dosyasıyla bildirilir.
  on('classic.PermissionRequest', async ($, e, next) => {
    isWaiting = true
    await mark($, e.session_id, e.tool_name)

    return next(e)
  })

  on('classic.PostToolUse', async ($, e, next) => {
    await clear($, e.session_id)

    return next(e)
  })

  on('classic.PostToolUseFailure', async ($, e, next) => {
    await clear($, e.session_id)

    return next(e)
  })

  on('classic.PermissionDenied', async ($, e, next) => {
    await clear($, e.session_id)

    return next(e)
  })

  on('classic.Stop', async ($, e, next) => {
    await clear($, e.session_id)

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

async function clear($: EngineInterface, sessionId: string) {
  if (!isWaiting) return
  isWaiting = false
  await mark($, sessionId, '')
}

async function claudeDir($: EngineInterface) {
  const home = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME'))

  return (await $.env.get('CLAUDE_CONFIG_DIR')) ?? `${home}/.claude`
}

async function mark($: EngineInterface, sessionId: string, tool: string) {
  await $.fs.write(`${await claudeDir($)}/kullanim_izin/${sessionId}`, tool)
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
