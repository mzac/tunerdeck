import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CalendarX, Loader2, Play, Plus, X } from 'lucide-react'
import { api, Program } from '../api'
import { useTv } from '../store/tv'
import { MAX_TILES, useWatch } from '../store/watch'
import { fmtDuration, fmtTime, nowUnix } from '../lib/time'
import { ChannelLogo } from '../components/ChannelLogo'

const ROW_H = 60
const HEADER_H = 32
const SLOT = 1800 // 30-minute columns

function useNarrow() {
  const [narrow, setNarrow] = useState(() => window.innerWidth < 640)
  useEffect(() => {
    const on = () => setNarrow(window.innerWidth < 640)
    window.addEventListener('resize', on)
    return () => window.removeEventListener('resize', on)
  }, [])
  return narrow
}

interface Detail { prog: Program; channel: string; channelName: string; logo?: string }

export function GuidePage() {
  const { guide, channels, guideUnavailable, mergeGuide } = useTv()
  const { tune, add, tiles } = useWatch()
  const navigate = useNavigate()
  const narrow = useNarrow()
  const PX_PER_MIN = narrow ? 4 : 5
  const CH_W = narrow ? 104 : 168

  const scrollRef = useRef<HTMLDivElement>(null)
  const [detail, setDetail] = useState<Detail | null>(null)
  const [loadingMore, setLoadingMore] = useState(false)
  const fetchedFrom = useRef(0)
  const [now, setNow] = useState(nowUnix())

  useEffect(() => {
    const id = window.setInterval(() => setNow(nowUnix()), 30_000)
    return () => window.clearInterval(id)
  }, [])

  const windowStart = Math.floor(now / 3600) * 3600 - 3600
  const lastEnd = useMemo(() => {
    let max = now + 4 * 3600
    guide.forEach((c) => c.Guide.forEach((p) => { if (p.EndTime > max) max = p.EndTime }))
    return max
  }, [guide, now])
  const windowEnd = lastEnd + SLOT
  const width = ((windowEnd - windowStart) / 60) * PX_PER_MIN
  const x = (t: number) => ((t - windowStart) / 60) * PX_PER_MIN

  const slots: number[] = []
  for (let t = windowStart; t < windowEnd; t += SLOT) slots.push(t)

  const watchable = useMemo(() => new Set(channels.filter((c) => !c.DRM).map((c) => c.GuideNumber)), [channels])

  // Start scrolled to "now".
  const hasData = guide.length > 0
  useEffect(() => {
    if (scrollRef.current && hasData) scrollRef.current.scrollLeft = Math.max(0, x(now) - 30 * PX_PER_MIN)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hasData, narrow])

  async function loadMore() {
    const start = lastEnd - SLOT
    if (loadingMore || fetchedFrom.current >= start) return
    fetchedFrom.current = start
    setLoadingMore(true)
    try {
      const res = await api.guide(start)
      if (res.guide.length) mergeGuide(res.guide)
    } catch { /* ignore */ } finally {
      setLoadingMore(false)
    }
  }

  function watch(channel: string, newTile = false) {
    if (newTile && tiles.length < MAX_TILES) add(channel)
    else tune(channel)
    navigate('/')
  }

  if (!hasData) {
    return (
      <div className="h-full flex flex-col items-center justify-center gap-3 text-center text-muted p-6">
        <CalendarX className="w-10 h-10" />
        <div className="text-gray-200 font-medium">No guide data</div>
        <div className="text-sm max-w-sm">{guideUnavailable ?? 'Loading…'}</div>
      </div>
    )
  }

  return (
    <div className="h-full relative">
      {loadingMore && (
        <div className="absolute top-2 right-2 z-30 flex items-center gap-1.5 text-xs text-muted bg-surface-2 border border-surface-4 rounded px-2 py-1">
          <Loader2 className="w-3 h-3 animate-spin" /> Loading more…
        </div>
      )}
      <div
        ref={scrollRef}
        className="h-full overflow-auto overscroll-contain"
        onScroll={(e) => {
          const el = e.currentTarget
          if (el.scrollWidth - el.scrollLeft - el.clientWidth < 1200) loadMore()
        }}
      >
        <div style={{ width: CH_W + width, position: 'relative' }}>
          {/* Time header */}
          <div className="sticky top-0 z-20 flex bg-surface-1 border-b border-surface-4" style={{ height: HEADER_H }}>
            <div className="sticky left-0 z-30 bg-surface-1 border-r border-surface-4 flex-shrink-0" style={{ width: CH_W }} />
            <div className="relative flex-1">
              {slots.map((t) => (
                <div key={t} className="absolute top-0 h-full flex items-center border-l border-surface-4/50 pl-1.5 text-[11px] text-muted tabular-nums" style={{ left: x(t), width: (SLOT / 60) * PX_PER_MIN }}>
                  {fmtTime(t)}
                </div>
              ))}
            </div>
          </div>

          {/* Now line */}
          <div className="absolute z-10 pointer-events-none bg-danger/80" style={{ left: CH_W + x(now), top: 0, bottom: 0, width: 2 }} />

          {guide.map((g) => {
            const canWatch = watchable.has(g.GuideNumber)
            return (
              <div key={g.GuideNumber} className="flex border-b border-surface-4" style={{ height: ROW_H }}>
                <button
                  className="sticky left-0 z-10 flex-shrink-0 bg-surface-1 border-r border-surface-4 flex items-center gap-2 px-2 text-left hover:bg-surface-3 disabled:hover:bg-surface-1"
                  style={{ width: CH_W }}
                  onClick={() => canWatch && watch(g.GuideNumber)}
                  disabled={!canWatch}
                  title={canWatch ? `Watch ${g.GuideName}` : undefined}
                >
                  {!narrow && <ChannelLogo src={g.ImageURL} />}
                  <div className="min-w-0">
                    <div className="font-mono text-[10px] text-muted">{g.GuideNumber}</div>
                    <div className="text-xs font-medium truncate">{g.GuideName}</div>
                  </div>
                </button>
                <div className="relative flex-1">
                  {g.Guide.filter((p) => p.EndTime > windowStart && p.StartTime < windowEnd).map((p) => {
                    const left = Math.max(0, x(p.StartTime))
                    const w = Math.min(width, x(p.EndTime)) - left
                    if (w < 4) return null
                    const live = p.StartTime <= now && p.EndTime > now
                    return (
                      <button
                        key={p.StartTime}
                        className={`absolute inset-y-0 px-2 py-1.5 text-left overflow-hidden border-r border-surface-4 transition-colors ${
                          live ? 'bg-accent/15 hover:bg-accent/25' : 'bg-surface-2 hover:bg-surface-3'
                        }`}
                        style={{ left, width: w - 1 }}
                        onClick={() => setDetail({ prog: p, channel: g.GuideNumber, channelName: g.GuideName, logo: g.ImageURL })}
                      >
                        <div className="flex items-center gap-1 min-w-0">
                          <span className="text-xs font-medium truncate">{p.Title}</span>
                          {p.Filter?.includes('New') && w > 90 && (
                            <span className="text-[9px] px-1 rounded bg-success/20 text-success font-bold flex-shrink-0">NEW</span>
                          )}
                        </div>
                        {w > 100 && <div className="text-[10px] text-muted truncate">{p.EpisodeTitle ?? `${fmtTime(p.StartTime)} · ${fmtDuration(p.StartTime, p.EndTime)}`}</div>}
                      </button>
                    )
                  })}
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {detail && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-end sm:items-center justify-center" onClick={() => setDetail(null)}>
          <div className="card w-full sm:max-w-md p-5 space-y-3 rounded-b-none sm:rounded-b-lg pb-safe" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-start gap-3">
              <ChannelLogo src={detail.prog.ImageURL ?? detail.logo} />
              <div className="flex-1 min-w-0">
                <div className="font-semibold leading-snug">{detail.prog.Title}</div>
                {detail.prog.EpisodeTitle && <div className="text-sm text-gray-300">{detail.prog.EpisodeTitle}</div>}
                <div className="text-xs text-muted mt-1">
                  {detail.channelName} · {fmtTime(detail.prog.StartTime)}–{fmtTime(detail.prog.EndTime)} · {fmtDuration(detail.prog.StartTime, detail.prog.EndTime)}
                </div>
              </div>
              <button className="icon-btn -mt-1 -mr-1" onClick={() => setDetail(null)} aria-label="Close"><X className="w-5 h-5" /></button>
            </div>
            {detail.prog.Synopsis && <p className="text-sm text-muted leading-relaxed">{detail.prog.Synopsis}</p>}
            {watchable.has(detail.channel) && (
              <div className="flex gap-2 pt-1">
                <button className="btn-primary flex-1" onClick={() => watch(detail.channel)}>
                  <Play className="w-4 h-4" /> {detail.prog.StartTime <= now ? 'Watch now' : 'Watch channel'}
                </button>
                <button className="btn-ghost" disabled={tiles.length >= MAX_TILES} onClick={() => watch(detail.channel, true)} title="Open in a new tile">
                  <Plus className="w-4 h-4" /> Add tile
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
