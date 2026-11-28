// Typed fetch client for the TunerDeck API. Auth is an httpOnly cookie, so
// every request just needs `credentials: 'include'`.

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message)
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(path, {
    ...options,
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...options.headers },
  })
  if (!res.ok) {
    let msg = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') msg = body.detail
      else if (Array.isArray(body.detail)) msg = body.detail.map((d: { msg?: string }) => d.msg).join('; ')
    } catch { /* not JSON */ }
    throw new ApiError(msg, res.status)
  }
  if (res.status === 204) return undefined as T
  return res.json()
}

const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) })

// ── Types ────────────────────────────────────────────────────────────────────

export type Role = 'admin' | 'viewer'
export type Quality = 'low' | 'medium' | 'high'

export interface User {
  id: number
  username: string
  role: Role
  is_admin: boolean
  must_change_password: boolean
  favorites: string[]
}

export interface ManagedUser { id: number; username: string; role: Role; is_active: boolean }

export interface Channel {
  GuideNumber: string
  GuideName: string
  HD?: number
  Favorite?: number
  DRM?: number
  VideoCodec?: string
  AudioCodec?: string
}

export interface Program {
  StartTime: number
  EndTime: number
  Title: string
  EpisodeTitle?: string
  Synopsis?: string
  ImageURL?: string
  OriginalAirdate?: number
  Filter?: string[]
}

export interface GuideChannel {
  GuideNumber: string
  GuideName: string
  ImageURL?: string
  Guide: Program[]
}

export interface Device {
  configured: boolean
  online?: boolean
  error?: string
  host?: string
  FriendlyName?: string
  ModelNumber?: string
  FirmwareVersion?: string
  DeviceID?: string
  TunerCount?: number
  UpgradeAvailable?: number
}

export interface Tuner {
  number: number
  VctNumber?: string
  VctName?: string
  SignalStrengthPercent?: number
  SignalQualityPercent?: number
  SymbolQualityPercent?: number
  TargetIP?: string
  NetworkRate?: number
}

export interface StreamInfo {
  id: string
  username: string
  channel: string
  channel_name: string
  quality: Quality
  started_at: number
  running: boolean
  error: string | null
  playlist: string
}

export interface Settings {
  hdhomerun_host: string
  hdhomerun_port: number
  max_streams: number
  default_quality: Quality
  locked: string[]
  version: string
}

// ── Endpoints ────────────────────────────────────────────────────────────────

export const api = {
  login: (username: string, password: string) => request<{ user: User }>('/api/auth/login', json('POST', { username, password })),
  logout: () => request('/api/auth/logout', json('POST')),
  /** Public: first-run default credentials, or null once they've been changed. */
  setupHint: () => request<{ default_login: { username: string; password: string } | null }>('/api/auth/setup'),
  me: () => request<User>('/api/auth/me'),
  changePassword: (current_password: string, new_password: string) =>
    request('/api/auth/password', json('PUT', { current_password, new_password })),
  saveFavorites: (favorites: string[]) => request<User>('/api/auth/preferences', json('PUT', { favorites })),

  device: () => request<Device>('/api/tv/device'),
  channels: () => request<{ channels: Channel[] }>('/api/tv/channels'),
  tuners: () => request<{ tuners: Tuner[] }>('/api/tv/tuners'),
  guide: (start?: number) =>
    request<{ guide: GuideChannel[]; unavailable?: boolean; reason?: string }>(`/api/tv/guide${start ? `?start=${start}` : ''}`),
  scan: () => request('/api/tv/scan', json('POST')),

  streams: () => request<{ active: number; limit: number; streams: StreamInfo[] }>('/api/streams'),
  startStream: (channel: string, quality?: Quality) => request<StreamInfo>('/api/streams', json('POST', { channel, quality })),
  stopStream: (id: string) => request(`/api/streams/${id}`, json('DELETE')),
  /** Fire-and-forget stop that survives the page unloading. */
  stopStreamBeacon: (id: string) => {
    const url = `/api/streams/${id}/stop`
    if (!navigator.sendBeacon?.(url)) fetch(url, { method: 'POST', credentials: 'include', keepalive: true }).catch(() => {})
  },

  settings: () => request<Settings>('/api/settings'),
  saveSettings: (s: Partial<Settings>) => request<Settings>('/api/settings', json('PUT', s)),
  discoverDevices: () => request<{ devices: { DeviceID: string; LocalIP: string }[] }>('/api/settings/discover'),

  users: () => request<{ users: ManagedUser[] }>('/api/users'),
  createUser: (username: string, password: string, role: Role) => request<ManagedUser>('/api/users', json('POST', { username, password, role })),
  updateUser: (id: number, u: { role?: Role; is_active?: boolean; password?: string }) => request<ManagedUser>(`/api/users/${id}`, json('PUT', u)),
  deleteUser: (id: number) => request(`/api/users/${id}`, json('DELETE')),
}
