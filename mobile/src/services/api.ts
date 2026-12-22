import { File, Paths } from 'expo-file-system';
import { Platform } from 'react-native';
import {
  DesktopState,
  StatusPayload,
  WidgetPayload,
} from '../types/api';
import { normalizeBaseUrl } from './storage';

export class ApiError extends Error {
  status: number;
  constructor(message: string, status = 0) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function fetchJson<T>(
  baseUrl: string,
  token: string,
  path: string,
  options: {
    method?: 'GET' | 'POST';
    body?: Record<string, unknown>;
    timeoutMs?: number;
  } = {},
): Promise<T> {
  const cleanBase = normalizeBaseUrl(baseUrl);
  const cleanToken = token.trim();
  if (!cleanBase || !cleanToken) {
    throw new ApiError('Server URL and WIDGET_TOKEN are required.', 401);
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), options.timeoutMs ?? 20000);
  try {
    const res = await fetch(`${cleanBase}${path}`, {
      method: options.method ?? 'GET',
      headers: {
        Accept: 'application/json',
        'X-Widget-Token': cleanToken,
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      },
      body: options.body ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });

    const text = await res.text();
    let json: unknown = null;
    try {
      json = text ? JSON.parse(text) : {};
    } catch {
      throw new ApiError(`Unexpected response (${res.status}). Check your server URL.`, res.status);
    }

    if (!res.ok) {
      const errMsg =
        json && typeof json === 'object' && 'error' in json && typeof (json as { error: unknown }).error === 'string'
          ? (json as { error: string }).error
          : res.status === 401
            ? 'Invalid WIDGET_TOKEN (401 Unauthorized).'
            : `Server error (${res.status}).`;
      throw new ApiError(errMsg, res.status);
    }
    return json as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err instanceof Error && err.name === 'AbortError') {
      throw new ApiError('Request timed out. If Render was sleeping, try again in a few seconds.', 408);
    }
    throw new ApiError('Network error. Verify your URL and internet connection.', 0);
  } finally {
    clearTimeout(timeout);
  }
}

export async function pingStatus(baseUrl: string, token: string, refresh = false): Promise<StatusPayload> {
  const qs = refresh ? '?refresh=1' : '';
  return fetchJson<StatusPayload>(baseUrl, token, `/status${qs}`, { timeoutMs: 25000 });
}

export async function fetchWidget(
  baseUrl: string,
  token: string,
  params: { mode?: 'smart' | 'new' | 'all'; random?: boolean; refresh?: boolean } = {},
): Promise<WidgetPayload> {
  const qs = new URLSearchParams();
  qs.set('mode', params.mode ?? 'smart');
  if (params.random) qs.set('random', '1');
  if (params.refresh) qs.set('refresh', '1');
  return fetchJson<WidgetPayload>(baseUrl, token, `/widget?${qs.toString()}`, { timeoutMs: 20000 });
}

export async function fetchDesktopState(
  baseUrl: string,
  token: string,
  brief = false,
): Promise<DesktopState> {
  const qs = brief ? '?brief=1' : '';
  return fetchJson<DesktopState>(baseUrl, token, `/api/desktop/state${qs}`, { timeoutMs: 25000 });
}

export async function startSessionCommand(
  baseUrl: string,
  token: string,
  command: string,
): Promise<DesktopState> {
  return fetchJson<DesktopState>(baseUrl, token, '/api/desktop/start', {
    method: 'POST',
    body: { command },
    timeoutMs: 95000,
  });
}

export async function sendPracticeReply(
  baseUrl: string,
  token: string,
  payload: { text?: string; audio_b64?: string; duration?: number },
): Promise<DesktopState> {
  return fetchJson<DesktopState>(baseUrl, token, '/api/desktop/reply', {
    method: 'POST',
    body: payload,
    timeoutMs: 95000,
  });
}

export async function sendDesktopAction(
  baseUrl: string,
  token: string,
  body: Record<string, unknown>,
): Promise<DesktopState> {
  return fetchJson<DesktopState>(baseUrl, token, '/api/desktop/action', {
    method: 'POST',
    body,
    timeoutMs: 65000,
  });
}

export async function downloadAudioToCache(
  baseUrl: string,
  token: string,
  kind: 'challenge' | 'reading' | 'pronounce' | 'smart' | 'term' | 'c1_upgrade',
  term = '',
): Promise<string> {
  const cleanBase = normalizeBaseUrl(baseUrl);
  const qs = new URLSearchParams({ kind });
  if (term) qs.set('term', term);
  // Keep URL token fallback out of logs; prefer X-Widget-Token header
  const url = `${cleanBase}/api/desktop/audio?${qs.toString()}`;

  if (Platform.OS === 'web') {
    const res = await fetch(url, { headers: { 'X-Widget-Token': token.trim() } });
    if (!res.ok) throw new ApiError(`Audio unavailable (${res.status})`, res.status);
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  }

  const safeSlug = `${kind}_${term.toLowerCase().replace(/[^a-z0-9]+/g, '_').slice(0, 28) || 'clip'}_${Date.now()}`;
  const dest = new File(Paths.cache, `srs_audio_${safeSlug}.mp3`);
  const downloaded = await File.downloadFileAsync(url, dest, {
    headers: { 'X-Widget-Token': token.trim() },
    idempotent: true,
  });
  return downloaded.uri;
}

export async function downloadChartToCache(baseUrl: string, token: string): Promise<string> {
  const cleanBase = normalizeBaseUrl(baseUrl);
  const url = `${cleanBase}/api/desktop/chart`;

  if (Platform.OS === 'web') {
    const res = await fetch(url, { headers: { 'X-Widget-Token': token.trim() } });
    if (!res.ok) throw new ApiError(`Chart unavailable (${res.status})`, res.status);
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  }

  const dest = new File(Paths.cache, `srs_chart_dashboard_${Date.now()}.png`);
  const downloaded = await File.downloadFileAsync(url, dest, {
    headers: { 'X-Widget-Token': token.trim() },
    idempotent: true,
  });
  return downloaded.uri;
}

const B64_CHARS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';

export function bytesToBase64(bytes: Uint8Array): string {
  let out = '';
  const len = bytes.length;
  for (let i = 0; i < len; i += 3) {
    const b0 = bytes[i];
    const b1 = i + 1 < len ? bytes[i + 1] : 0;
    const b2 = i + 2 < len ? bytes[i + 2] : 0;
    const triplet = (b0 << 16) | (b1 << 8) | b2;
    out += B64_CHARS[(triplet >> 18) & 0x3f];
    out += B64_CHARS[(triplet >> 12) & 0x3f];
    out += i + 1 < len ? B64_CHARS[(triplet >> 6) & 0x3f] : '=';
    out += i + 2 < len ? B64_CHARS[triplet & 0x3f] : '=';
  }
  return out;
}

export async function readLocalFileAsBase64(uri: string): Promise<string> {
  if (Platform.OS === 'web') {
    const res = await fetch(uri);
    const buf = await res.arrayBuffer();
    return bytesToBase64(new Uint8Array(buf));
  }
  const file = new File(uri);
  const buf = await file.arrayBuffer();
  return bytesToBase64(new Uint8Array(buf));
}
