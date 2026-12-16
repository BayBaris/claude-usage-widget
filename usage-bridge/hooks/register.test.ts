import { expect, test } from 'claude-code/testing'

test('writes limits in the widget format', async ($, on) => {
  let written = ''
  on('env.get', () => ({ value: '/home' }))
  on('clock.now', () => ({ value: 5000 }))
  on('fs.read', () => ({ value: '{"spend_limit":{"used_percentage":1}}' }))
  on('fs.write', (_, e) => {
    written = (e as unknown as { text: string }).text
    return { value: undefined }
  })
  on('session.measure', (_, e) => ({ changed: e.changed }))

  await $.session.measure({
    context: {} as never,
    rateLimits: [{ kind: 'five_hour', percentUsed: 94, resetsAt: '1970-01-01T00:01:00Z' }],
    changed: ['rateLimits'],
  })

  expect(JSON.parse(written)).toEqual({
    spend_limit: { used_percentage: 1 },
    five_hour: { used_percentage: 94, resets_at: 60, seen_at: 5 },
  })
})

test('marks a session that waits for permission', async ($, on) => {
  const written: string[] = []
  on('env.get', () => ({ value: '/home' }))
  on('fs.write', (_, e) => {
    const { path, text } = e as unknown as { path: string; text: string }
    written.push(`${path.split(/[\\/]/).slice(-2).join('/')}=${text}`)
    return { value: undefined }
  })
  on('classic.PermissionRequest', () => ({}) as never)
  on('classic.PostToolUse', () => ({}) as never)

  const base = { session_id: 'abc', tool_name: 'Bash', tool_input: {} }
  await $.classic.PermissionRequest(base as never)
  await $.classic.PostToolUse(base as never)

  expect(written).toEqual([
    'kullanim_izin/abc=Bash',
    'kullanim_izin/abc=',
  ])
})
