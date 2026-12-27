import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';
import { DEFAULT_FEEDBACK_PREFS, FeedbackPrefs } from './soundEffects';
import { DEFAULT_THEME_STYLE, ThemeMode, ThemeStyleId } from '../theme/colors';
import { ConnectionConfig, DesktopState, WidgetPayload } from '../types/api';

const KEYS = {
  baseUrl: 'english_srs_base_url',
  token: 'english_srs_widget_token',
  demoMode: 'english_srs_demo_mode',
  themeMode: 'english_srs_theme_mode',
  themeStyle: 'english_srs_theme_style',
  cachedState: 'english_srs_cached_state_v1',
  cachedWidget: 'english_srs_cached_widget_v1',
  notifEnabled: 'english_srs_notif_enabled',
  notifSlots: 'english_srs_notif_slots_v1',
  feedbackPrefs: 'english_srs_feedback_prefs_v1',
  sessionDraft: 'english_srs_session_draft_v1',
} as const;

export interface NotificationPrefs {
  enabled: boolean;
  quiz7am: boolean;
  review8am: boolean;
  new9am: boolean;
  read1020am: boolean;
  listen2pm: boolean;
  review310pm: boolean;
  review6pm: boolean;
}

export const DEFAULT_NOTIFICATION_PREFS: NotificationPrefs = {
  enabled: false,
  quiz7am: true,
  review8am: true,
  new9am: true,
  read1020am: false,
  listen2pm: false,
  review310pm: true,
  review6pm: true,
};

async function setSecure(key: string, value: string): Promise<void> {
  if (Platform.OS === 'web') {
    await AsyncStorage.setItem(key, value);
    return;
  }
  await SecureStore.setItemAsync(key, value);
}

async function getSecure(key: string): Promise<string | null> {
  if (Platform.OS === 'web') {
    return AsyncStorage.getItem(key);
  }
  try {
    return await SecureStore.getItemAsync(key);
  } catch {
    return null;
  }
}

async function deleteSecure(key: string): Promise<void> {
  if (Platform.OS === 'web') {
    await AsyncStorage.removeItem(key);
    return;
  }
  try {
    await SecureStore.deleteItemAsync(key);
  } catch {
    // ignore missing keys
  }
}

export function normalizeBaseUrl(raw: string): string {
  const trimmed = raw.trim().replace(/\/+$/, '');
  if (!trimmed) return '';
  if (/^https?:\/\//i.test(trimmed)) return trimmed;
  return `https://${trimmed}`;
}

export async function loadConnectionConfig(): Promise<ConnectionConfig> {
  const [baseUrl, token, demoRaw] = await Promise.all([
    getSecure(KEYS.baseUrl),
    getSecure(KEYS.token),
    AsyncStorage.getItem(KEYS.demoMode),
  ]);
  const hasCreds = Boolean(baseUrl && token);
  // Default to Demo Mode on very first launch before credentials are configured
  const demoMode = demoRaw === null ? !hasCreds : demoRaw === '1';
  return {
    baseUrl: baseUrl || '',
    token: token || '',
    demoMode,
  };
}

export async function saveConnectionConfig(config: ConnectionConfig): Promise<void> {
  const normalizedUrl = normalizeBaseUrl(config.baseUrl);
  const cleanToken = config.token.trim();
  await Promise.all([
    normalizedUrl ? setSecure(KEYS.baseUrl, normalizedUrl) : deleteSecure(KEYS.baseUrl),
    cleanToken ? setSecure(KEYS.token, cleanToken) : deleteSecure(KEYS.token),
    AsyncStorage.setItem(KEYS.demoMode, config.demoMode ? '1' : '0'),
  ]);
}

export async function clearConnectionConfig(): Promise<void> {
  await Promise.all([
    deleteSecure(KEYS.baseUrl),
    deleteSecure(KEYS.token),
    AsyncStorage.setItem(KEYS.demoMode, '1'),
    AsyncStorage.removeItem(KEYS.cachedState),
    AsyncStorage.removeItem(KEYS.cachedWidget),
  ]);
}

export async function loadThemeMode(): Promise<ThemeMode> {
  const raw = await AsyncStorage.getItem(KEYS.themeMode);
  if (raw === 'light' || raw === 'dark' || raw === 'system') return raw;
  return 'system';
}

export async function saveThemeMode(mode: ThemeMode): Promise<void> {
  await AsyncStorage.setItem(KEYS.themeMode, mode);
}

export async function loadThemeStyle(): Promise<ThemeStyleId> {
  const raw = await AsyncStorage.getItem(KEYS.themeStyle);
  if (
    raw === 'fitness' ||
    raw === 'crypto' ||
    raw === 'ai' ||
    raw === 'gaming' ||
    raw === 'music' ||
    raw === 'fintech'
  ) {
    return raw;
  }
  return DEFAULT_THEME_STYLE;
}

export async function saveThemeStyle(styleId: ThemeStyleId): Promise<void> {
  await AsyncStorage.setItem(KEYS.themeStyle, styleId);
}

export async function loadCachedState(): Promise<DesktopState | null> {
  try {
    const raw = await AsyncStorage.getItem(KEYS.cachedState);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as DesktopState;
    return parsed && typeof parsed === 'object' && parsed.stats ? parsed : null;
  } catch {
    return null;
  }
}

export async function saveCachedState(state: DesktopState): Promise<void> {
  try {
    await AsyncStorage.setItem(KEYS.cachedState, JSON.stringify(state));
  } catch {
    // ignore storage quota errors
  }
}

export async function loadCachedWidget(): Promise<WidgetPayload | null> {
  try {
    const raw = await AsyncStorage.getItem(KEYS.cachedWidget);
    if (!raw) return null;
    return JSON.parse(raw) as WidgetPayload;
  } catch {
    return null;
  }
}

export async function saveCachedWidget(widget: WidgetPayload): Promise<void> {
  try {
    await AsyncStorage.setItem(KEYS.cachedWidget, JSON.stringify(widget));
  } catch {
    // ignore
  }
}

export async function loadNotificationPrefs(): Promise<NotificationPrefs> {
  try {
    const raw = await AsyncStorage.getItem(KEYS.notifSlots);
    if (!raw) return DEFAULT_NOTIFICATION_PREFS;
    return { ...DEFAULT_NOTIFICATION_PREFS, ...(JSON.parse(raw) as Partial<NotificationPrefs>) };
  } catch {
    return DEFAULT_NOTIFICATION_PREFS;
  }
}

export async function saveNotificationPrefs(prefs: NotificationPrefs): Promise<void> {
  await AsyncStorage.setItem(KEYS.notifSlots, JSON.stringify(prefs));
}

export async function loadFeedbackPrefs(): Promise<FeedbackPrefs> {
  try {
    const raw = await AsyncStorage.getItem(KEYS.feedbackPrefs);
    if (!raw) return DEFAULT_FEEDBACK_PREFS;
    return { ...DEFAULT_FEEDBACK_PREFS, ...(JSON.parse(raw) as Partial<FeedbackPrefs>) };
  } catch {
    return DEFAULT_FEEDBACK_PREFS;
  }
}

export async function saveFeedbackPrefs(prefs: FeedbackPrefs): Promise<void> {
  try {
    await AsyncStorage.setItem(KEYS.feedbackPrefs, JSON.stringify(prefs));
  } catch {
    // ignore
  }
}

export async function loadSessionDraft(): Promise<string> {
  try {
    return (await AsyncStorage.getItem(KEYS.sessionDraft)) || '';
  } catch {
    return '';
  }
}

export async function saveSessionDraft(text: string): Promise<void> {
  try {
    if (!text) await AsyncStorage.removeItem(KEYS.sessionDraft);
    else await AsyncStorage.setItem(KEYS.sessionDraft, text);
  } catch {
    // ignore
  }
}
