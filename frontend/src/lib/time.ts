import type { GuideChannel, Program } from '../api'

export const nowUnix = () => Math.floor(Date.now() / 1000)

export function currentProgram(ch: GuideChannel | undefined, now = nowUnix()): Program | undefined {
  return ch?.Guide.find((p) => p.StartTime <= now && p.EndTime > now)
}

export function nextProgram(ch: GuideChannel | undefined, now = nowUnix()): Program | undefined {
  return ch?.Guide.filter((p) => p.StartTime > now).sort((a, b) => a.StartTime - b.StartTime)[0]
}

export function progress(p: Program, now = nowUnix()): number {
  const total = p.EndTime - p.StartTime
  return total > 0 ? Math.min(100, Math.max(0, ((now - p.StartTime) / total) * 100)) : 0
}

export function fmtTime(unix: number): string {
  return new Date(unix * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
}

export function fmtDuration(start: number, end: number): string {
  const mins = Math.round((end - start) / 60)
  if (mins < 60) return `${mins}m`
  const h = Math.floor(mins / 60)
  const m = mins % 60
  return m ? `${h}h ${m}m` : `${h}h`
}

/** iPhone/iPad (including iPadOS that pretends to be a Mac). */
export function isAppleMobile(): boolean {
  const ua = navigator.userAgent
  return /iPad|iPhone|iPod/.test(ua) || (ua.includes('Macintosh') && navigator.maxTouchPoints > 1)
}
