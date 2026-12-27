import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { AppState, useColorScheme } from 'react-native';
import { DEMO_STATE, DEMO_WIDGET } from '../data/demoState';
import { SessionCommand } from '../data/modules';
import {
  downloadAudioToCache,
  fetchDesktopState,
  fetchWidget,
  pingStatus,
  sendDesktopAction,
  sendPracticeReply,
  startSessionCommand,
} from '../services/api';
import { configureNotificationHandler, syncLocalNotifications } from '../services/notifications';
import {
  DEFAULT_FEEDBACK_PREFS,
  FeedbackPrefs,
  setFeedbackPrefs as applyFeedbackPrefs,
} from '../services/soundEffects';
import {
  DEFAULT_NOTIFICATION_PREFS,
  NotificationPrefs,
  clearConnectionConfig,
  loadCachedState,
  loadCachedWidget,
  loadConnectionConfig,
  loadFeedbackPrefs,
  loadNotificationPrefs,
  loadThemeMode,
  loadThemeStyle,
  saveCachedState,
  saveCachedWidget,
  saveConnectionConfig,
  saveFeedbackPrefs,
  saveNotificationPrefs,
  saveThemeMode,
  saveThemeStyle,
} from '../services/storage';
import {
  DEFAULT_THEME_STYLE,
  Palette,
  ResolvedTheme,
  ThemeMode,
  ThemeStyleId,
  getPalette,
} from '../theme/colors';
import { ConnectionConfig, DesktopState, ScheduleItem, TabId, WidgetPayload } from '../types/api';

export type ActiveModal =
  | null
  | { type: 'session' }
  | { type: 'flash' }
  | { type: 'vquiz' }
  | { type: 'settings' }
  | { type: 'chart' }
  | { type: 'history' }
  | { type: 'module'; command: SessionCommand }
  | { type: 'schedule'; item?: ScheduleItem }
  | { type: 'word'; term: string }
  | { type: 'grammar'; name: string; formula: string };

export interface ToastMessage {
  id: number;
  text: string;
  tone: 'info' | 'success' | 'error';
}

export interface EvalResultBanner {
  passed: boolean;
  transcription: string;
  sections: DesktopState['last_feedback'] extends infer T ? (T extends { sections: infer S } ? S : never) : never;
  srsUpdates: string[];
  c1UpgradeText: string;
  completed: boolean;
  completionText: string;
}

interface AppContextValue {
  ready: boolean;
  config: ConnectionConfig;
  isDemo: boolean;
  isConfigured: boolean;
  themeMode: ThemeMode;
  themeStyle: ThemeStyleId;
  resolvedTheme: ResolvedTheme;
  palette: Palette;
  activeTab: TabId;
  setActiveTab: (tab: TabId) => void;
  modal: ActiveModal;
  openModal: (m: ActiveModal) => void;
  closeModal: () => void;
  state: DesktopState;
  widget: WidgetPayload;
  loading: boolean;
  busyAction: string | null;
  lastError: string | null;
  toast: ToastMessage | null;
  showToast: (text: string, tone?: ToastMessage['tone']) => void;
  notificationPrefs: NotificationPrefs;
  feedbackPrefs: FeedbackPrefs;
  setThemeMode: (mode: ThemeMode) => Promise<void>;
  setThemeStyle: (styleId: ThemeStyleId) => Promise<void>;
  updateNotificationPrefs: (next: NotificationPrefs) => Promise<boolean>;
  updateFeedbackPrefs: (next: FeedbackPrefs) => Promise<void>;
  refreshAll: (silent?: boolean) => Promise<void>;
  refreshWidget: (random?: boolean, mode?: 'smart' | 'new' | 'all') => Promise<void>;
  saveAndTestConnection: (baseUrl: string, token: string) => Promise<{ ok: boolean; message: string }>;
  switchToDemoMode: () => Promise<void>;
  resetConnection: () => Promise<void>;
  startModule: (command: SessionCommand) => Promise<void>;
  submitReply: (payload: { text?: string; audio_b64?: string; duration?: number }) => Promise<EvalResultBanner | null>;
  runAction: (body: Record<string, unknown>, label?: string) => Promise<DesktopState | null>;
  fetchAudioUri: (
    kind: 'challenge' | 'reading' | 'pronounce' | 'smart' | 'term' | 'c1_upgrade',
    term?: string,
  ) => Promise<string | null>;
  lastEvalBanner: EvalResultBanner | null;
  clearEvalBanner: () => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const systemScheme = useColorScheme();
  const [ready, setReady] = useState(false);
  const [config, setConfig] = useState<ConnectionConfig>({ baseUrl: '', token: '', demoMode: true });
  const [themeMode, setThemeModeState] = useState<ThemeMode>('system');
  const [themeStyle, setThemeStyleState] = useState<ThemeStyleId>(DEFAULT_THEME_STYLE);
  const [activeTab, setActiveTab] = useState<TabId>('today');
  const [modal, setModal] = useState<ActiveModal>(null);
  const [state, setState] = useState<DesktopState>(DEMO_STATE);
  const [widget, setWidget] = useState<WidgetPayload>(DEMO_WIDGET);
  const [loading, setLoading] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [lastError, setLastError] = useState<string | null>(null);
  const [toast, setToast] = useState<ToastMessage | null>(null);
  const [notificationPrefs, setNotificationPrefs] = useState<NotificationPrefs>(DEFAULT_NOTIFICATION_PREFS);
  const [feedbackPrefs, setFeedbackPrefsState] = useState<FeedbackPrefs>(DEFAULT_FEEDBACK_PREFS);
  const [lastEvalBanner, setLastEvalBanner] = useState<EvalResultBanner | null>(null);

  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const toastIdRef = useRef(1);

  const isDemo = config.demoMode || !config.baseUrl || !config.token;
  const isConfigured = Boolean(config.baseUrl && config.token);
  const resolvedTheme: ResolvedTheme =
    themeMode === 'system' ? (systemScheme === 'dark' ? 'dark' : 'light') : themeMode;
  const palette = useMemo(() => getPalette(resolvedTheme, themeStyle), [resolvedTheme, themeStyle]);

  const showToast = useCallback((text: string, tone: ToastMessage['tone'] = 'info') => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    const id = toastIdRef.current++;
    setToast({ id, text, tone });
    toastTimerRef.current = setTimeout(() => {
      setToast((prev) => (prev && prev.id === id ? null : prev));
    }, 3200);
  }, []);

  const refreshAll = useCallback(
    async (silent = false) => {
      if (config.demoMode || !config.baseUrl || !config.token) {
        if (!silent) showToast('Demo mode active — connect Render in Settings for live sync.', 'info');
        return;
      }
      if (!silent) setLoading(true);
      setLastError(null);
      try {
        const [nextState, nextWidget] = await Promise.all([
          fetchDesktopState(config.baseUrl, config.token, false),
          fetchWidget(config.baseUrl, config.token, { mode: 'smart' }),
        ]);
        setState(nextState);
        setWidget(nextWidget);
        void saveCachedState(nextState);
        void saveCachedWidget(nextWidget);
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Unable to sync with server.';
        setLastError(msg);
        if (!silent) showToast(msg, 'error');
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [config.baseUrl, config.demoMode, config.token, showToast],
  );

  useEffect(() => {
    configureNotificationHandler();
    (async () => {
      const [cfg, savedTheme, savedStyle, savedNotif, savedFeedback, cachedSt, cachedW] = await Promise.all([
        loadConnectionConfig(),
        loadThemeMode(),
        loadThemeStyle(),
        loadNotificationPrefs(),
        loadFeedbackPrefs(),
        loadCachedState(),
        loadCachedWidget(),
      ]);
      setConfig(cfg);
      setThemeModeState(savedTheme);
      setThemeStyleState(savedStyle);
      setNotificationPrefs(savedNotif);
      setFeedbackPrefsState(savedFeedback);
      applyFeedbackPrefs(savedFeedback);
      if (savedNotif.enabled) {
        void syncLocalNotifications(savedNotif, false);
      }
      if (!cfg.demoMode && cfg.baseUrl && cfg.token) {
        if (cachedSt) setState(cachedSt);
        if (cachedW) setWidget(cachedW);
      } else {
        setState(DEMO_STATE);
        setWidget(DEMO_WIDGET);
      }
      setReady(true);
    })();
  }, []);

  useEffect(() => {
    if (!ready) return;
    if (!config.demoMode && config.baseUrl && config.token) {
      void refreshAll(true);
    }
  }, [ready, config.demoMode, config.baseUrl, config.token, refreshAll]);

  useEffect(() => {
    const sub = AppState.addEventListener('change', (nextState) => {
      if (nextState === 'active' && !isDemo) {
        void refreshAll(true);
      }
    });
    return () => sub.remove();
  }, [isDemo, refreshAll]);

  useEffect(() => {
    if (!ready) return;
    if (notificationPrefs.enabled) {
      void syncLocalNotifications(notificationPrefs, false, state.schedule_data.entries);
    }
  }, [ready, notificationPrefs, state.schedule_data.entries]);

  const setThemeMode = useCallback(async (mode: ThemeMode) => {
    setThemeModeState(mode);
    await saveThemeMode(mode);
  }, []);

  const setThemeStyle = useCallback(async (styleId: ThemeStyleId) => {
    setThemeStyleState(styleId);
    await saveThemeStyle(styleId);
  }, []);

  const updateNotificationPrefs = useCallback(
    async (next: NotificationPrefs): Promise<boolean> => {
      const ok = await syncLocalNotifications(next);
      if (!ok && next.enabled) {
        showToast('Notification permission denied by device.', 'error');
        return false;
      }
      setNotificationPrefs(next);
      await saveNotificationPrefs(next);
      showToast(next.enabled ? 'Study reminders updated.' : 'Reminders turned off.', 'success');
      return true;
    },
    [showToast],
  );

  const updateFeedbackPrefs = useCallback(async (next: FeedbackPrefs): Promise<void> => {
    setFeedbackPrefsState(next);
    applyFeedbackPrefs(next);
    await saveFeedbackPrefs(next);
  }, []);

  const refreshWidget = useCallback(
    async (random = true, mode: 'smart' | 'new' | 'all' = 'smart') => {
      if (isDemo) {
        const pool = DEMO_STATE.stats.words;
        const pick = pool[Math.floor(Math.random() * pool.length)];
        setWidget((prev) => ({
          ...prev,
          term: pick.term,
          type: pick.type,
          pronunciation: pick.pronunciation,
          meaning: pick.meaning,
          meaning_short: pick.meaning,
          status: pick.status,
          is_leech: pick.is_leech,
          priority_reason: pick.is_leech ? 'Leech rescue' : 'Demo rotation',
          updated_at: new Date().toTimeString().slice(0, 5),
        }));
        return;
      }
      try {
        const w = await fetchWidget(config.baseUrl, config.token, { mode, random });
        setWidget(w);
        void saveCachedWidget(w);
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Widget refresh failed.';
        showToast(msg, 'error');
      }
    },
    [config.baseUrl, config.token, isDemo, showToast],
  );

  const saveAndTestConnection = useCallback(
    async (baseUrl: string, token: string): Promise<{ ok: boolean; message: string }> => {
      const trimmedUrl = baseUrl.trim().replace(/\/+$/, '');
      const cleanToken = token.trim();
      if (!trimmedUrl || !cleanToken) {
        return { ok: false, message: 'Enter both your Render server URL and WIDGET_TOKEN.' };
      }
      const url = /^https?:\/\//i.test(trimmedUrl) ? trimmedUrl : `https://${trimmedUrl}`;
      try {
        const status = await pingStatus(url, cleanToken, false);
        const nextCfg: ConnectionConfig = { baseUrl: url, token: cleanToken, demoMode: false };
        await saveConnectionConfig(nextCfg);
        setConfig(nextCfg);
        setLastError(null);
        const [st, w] = await Promise.all([
          fetchDesktopState(url, cleanToken, false),
          fetchWidget(url, cleanToken, { mode: 'smart' }),
        ]);
        setState(st);
        setWidget(w);
        void saveCachedState(st);
        void saveCachedWidget(w);
        return {
          ok: true,
          message: `Connected! ${status.terms.length} terms synced (${status.last_sync_status}).`,
        };
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Connection failed.';
        return { ok: false, message: msg };
      }
    },
    [],
  );

  const switchToDemoMode = useCallback(async () => {
    const nextCfg: ConnectionConfig = { ...config, demoMode: true };
    await saveConnectionConfig(nextCfg);
    setConfig(nextCfg);
    setState(DEMO_STATE);
    setWidget(DEMO_WIDGET);
    setLastError(null);
    showToast('Switched to Demo Preview.', 'info');
  }, [config, showToast]);

  const resetConnection = useCallback(async () => {
    await clearConnectionConfig();
    setConfig({ baseUrl: '', token: '', demoMode: true });
    setState(DEMO_STATE);
    setWidget(DEMO_WIDGET);
    setLastError(null);
    showToast('Credentials removed. Demo mode active.', 'info');
  }, [showToast]);

  const startModule = useCallback(
    async (command: SessionCommand) => {
      if (isDemo) {
        if (command === 'flash') {
          setState((prev) => ({
            ...prev,
            flash_session: DEMO_STATE.flash_session ? { ...DEMO_STATE.flash_session, current_index: 0, finished: false, results: [] } : null,
          }));
          setModal({ type: 'flash' });
          return;
        }
        if (command === 'quiz' || command === 'mix' || command === 'preps' || command === 'weak') {
          setState((prev) => ({
            ...prev,
            vocab_quiz: DEMO_STATE.vocab_quiz
              ? {
                  ...DEMO_STATE.vocab_quiz,
                  mode: command,
                  title:
                    command === 'mix'
                      ? 'Adaptive Mix Quiz'
                      : command === 'preps'
                        ? 'Prepositions Drill'
                        : command === 'weak'
                          ? 'Leech Rescue Drill'
                          : 'Contextual Recall Quiz',
                  current_index: 0,
                  score: 0,
                  finished: false,
                  answers: [],
                }
              : null,
          }));
          setModal({ type: 'vquiz' });
          return;
        }
        if (command === 'read' || command === 'listen') {
          setState((prev) => ({
            ...prev,
            reading: DEMO_STATE.reading
              ? {
                  ...DEMO_STATE.reading,
                  listening_first: command === 'listen',
                  revealed: command !== 'listen',
                }
              : null,
          }));
          setModal(null);
          setActiveTab('read');
          return;
        }
        setState((prev) => ({
          ...prev,
          has_active: true,
          active_challenge: DEMO_STATE.active_challenge
            ? {
                ...DEMO_STATE.active_challenge,
                session_type: command,
                session_title: `${command.toUpperCase()} Demo Session`,
              }
            : null,
        }));
        setLastEvalBanner(null);
        setModal({ type: 'session' });
        showToast(`Previewing /${command} in Demo mode.`, 'info');
        return;
      }

      setBusyAction(`start:${command}`);
      setLastError(null);
      try {
        const nextState = await startSessionCommand(config.baseUrl, config.token, command);
        setState(nextState);
        void saveCachedState(nextState);
        setLastEvalBanner(null);

        if (command === 'flash') {
          setModal({ type: 'flash' });
        } else if (command === 'quiz' || command === 'mix' || command === 'preps' || command === 'weak') {
          setModal({ type: 'vquiz' });
        } else if (command === 'read' || command === 'listen') {
          setModal(null);
          setActiveTab('read');
        } else {
          setModal({ type: 'session' });
        }
      } catch (err) {
        const msg = err instanceof Error ? err.message : `Could not start /${command}.`;
        setLastError(msg);
        showToast(msg, 'error');
      } finally {
        setBusyAction(null);
      }
    },
    [config.baseUrl, config.token, isDemo, showToast],
  );

  const submitReply = useCallback(
    async (payload: { text?: string; audio_b64?: string; duration?: number }): Promise<EvalResultBanner | null> => {
      if (isDemo) {
        const isVoice = Boolean(payload.audio_b64);
        const banner: EvalResultBanner = {
          passed: true,
          transcription: isVoice ? 'Demo voice note received (connect Render for live Whisper + Azure scoring).' : '',
          sections: [
            {
              title: isVoice ? 'Azure Phoneme Score (Demo)' : 'Coach Evaluation (Demo)',
              body: isVoice
                ? 'Overall 88/100 · Accuracy 90/100 · Fluency 86/100 · Prosody 87/100'
                : 'Natural sentence! Clear phrasing and accurate use of the target term.',
              quotes: payload.text ? [payload.text] : [],
              spoiler_indices: [],
            },
          ],
          srsUpdates: ['BACKFIRE: 1d -> 1d (Demo preview)'],
          c1UpgradeText: 'Their rushed shortcut backfired spectacularly right before the launch.',
          completed: false,
          completionText: '',
        };
        setLastEvalBanner(banner);
        setState((prev) => ({
          ...prev,
          active_challenge: prev.active_challenge
            ? {
                ...prev.active_challenge,
                step: Math.min(prev.active_challenge.total_steps, prev.active_challenge.step + 1),
              }
            : null,
        }));
        return banner;
      }

      setBusyAction('reply');
      setLastError(null);
      try {
        const nextState = await sendPracticeReply(config.baseUrl, config.token, payload);
        setState(nextState);
        void saveCachedState(nextState);
        const fb = nextState.last_feedback;
        const banner: EvalResultBanner | null = fb
          ? {
              passed: fb.passed,
              transcription: fb.transcription,
              sections: fb.sections,
              srsUpdates: fb.srs_updates,
              c1UpgradeText: fb.c1_upgrade_text,
              completed: fb.completed,
              completionText: fb.completion_text,
            }
          : null;
        setLastEvalBanner(banner);
        return banner;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Evaluation failed.';
        setLastError(msg);
        showToast(msg, 'error');
        return null;
      } finally {
        setBusyAction(null);
      }
    },
    [config.baseUrl, config.token, isDemo, showToast],
  );

  const runAction = useCallback(
    async (body: Record<string, unknown>, label?: string): Promise<DesktopState | null> => {
      const action = String(body.action ?? '');
      if (isDemo) {
        if (action === 'show_article') {
          setState((prev) => ({
            ...prev,
            reading: prev.reading ? { ...prev.reading, revealed: true } : null,
          }));
          showToast('Transcript revealed (Demo).', 'success');
          return state;
        }
        if (action === 'flash_rate' && state.flash_session) {
          const nextIdx = state.flash_session.current_index + 1;
          const finished = nextIdx >= state.flash_session.total;
          const nextState: DesktopState = {
            ...state,
            flash_session: {
              ...state.flash_session,
              current_index: nextIdx,
              finished,
              card: finished ? null : state.flash_session.card,
              results: [
                ...state.flash_session.results,
                {
                  card_index: state.flash_session.current_index,
                  term: state.flash_session.card?.term ?? 'term',
                  rating: Number(body.rating ?? 3),
                  emoji: Number(body.rating) === 1 ? '🔴' : Number(body.rating) === 2 ? '🟡' : Number(body.rating) === 4 ? '🔵' : '🟢',
                  label: Number(body.rating) === 1 ? 'Again' : Number(body.rating) === 2 ? 'Hard' : Number(body.rating) === 4 ? 'Easy' : 'Good',
                  old_interval: 1,
                  new_interval: Number(body.rating) === 1 ? 1 : Number(body.rating) === 4 ? 10 : 4,
                  next_review_date: 'Demo',
                  next_review_pretty: 'Demo',
                },
              ],
            },
          };
          setState(nextState);
          return nextState;
        }
        if (action === 'quiz' && state.reading_quiz) {
          const nextIdx = state.reading_quiz.current_index + 1;
          const isOk = Number(body.opt_idx) === 1;
          const finished = nextIdx >= state.reading_quiz.total;
          const nextState: DesktopState = {
            ...state,
            reading_quiz: {
              ...state.reading_quiz,
              current_index: nextIdx,
              score: state.reading_quiz.score + (isOk ? 1 : 0),
              finished,
              answers: [
                ...state.reading_quiz.answers,
                { q_index: state.reading_quiz.current_index, selected_index: Number(body.opt_idx), correct_index: 1, is_correct: isOk },
              ],
            },
            action_note: isOk
              ? '✅ Correct! Reframing forward avoids sunk-cost thinking.'
              : '❌ Incorrect (Correct: B). High-performing teams ask if they would start today.',
          };
          setState(nextState);
          return nextState;
        }
        if (action === 'vquiz' && state.vocab_quiz) {
          const nextIdx = state.vocab_quiz.current_index + 1;
          const isOk = Number(body.opt_idx) === 0;
          const finished = nextIdx >= state.vocab_quiz.total;
          const nextState: DesktopState = {
            ...state,
            vocab_quiz: {
              ...state.vocab_quiz,
              current_index: nextIdx,
              score: state.vocab_quiz.score + (isOk ? 1 : 0),
              finished,
              answers: [
                ...state.vocab_quiz.answers,
                { q_index: state.vocab_quiz.current_index, selected_index: Number(body.opt_idx), correct_index: 0, is_correct: isOk },
              ],
            },
            action_note: isOk
              ? '✅ Correct! "Backfired" fits an undesirable opposite outcome.'
              : '❌ Incorrect (Correct: A). "Backfired" means it produced the opposite result.',
          };
          setState(nextState);
          return nextState;
        }
        if (action === 'add_word') {
          const val = String(body.value ?? '').trim();
          if (val) {
            setState((prev) => ({
              ...prev,
              stats: { ...prev.stats, custom_queue: [...prev.stats.custom_queue, val] },
            }));
            showToast(`Added "${val}" to queue (Demo).`, 'success');
          }
          return state;
        }
        if (action === 'add_topic') {
          const val = String(body.value ?? '').trim();
          if (val) {
            setState((prev) => ({
              ...prev,
              stats: {
                ...prev.stats,
                custom_topics: [...prev.stats.custom_topics, val],
                reading_topics: prev.stats.reading_topics
                  ? { ...prev.stats.reading_topics, custom: [...prev.stats.reading_topics.custom, val] }
                  : undefined,
              },
            }));
            showToast(`Added topic "${val}" (Demo).`, 'success');
          }
          return state;
        }
        if (action === 'remove_topic') {
          const val = String(body.value ?? '').trim();
          setState((prev) => {
            const rt = prev.stats.reading_topics;
            return {
              ...prev,
              stats: {
                ...prev.stats,
                custom_topics: prev.stats.custom_topics.filter((t) => t.toLowerCase() !== val.toLowerCase()),
                reading_topics: rt
                  ? {
                      custom: rt.custom.filter((t) => t.toLowerCase() !== val.toLowerCase()),
                      core: rt.core.filter((t) => t.toLowerCase() !== val.toLowerCase()),
                      open_world: rt.open_world.filter((t) => t.toLowerCase() !== val.toLowerCase()),
                      disabled:
                        rt.custom.some((t) => t.toLowerCase() === val.toLowerCase()) ||
                        rt.disabled.some((t) => t.toLowerCase() === val.toLowerCase())
                          ? rt.disabled
                          : [...rt.disabled, val],
                    }
                  : undefined,
              },
            };
          });
          showToast(`Removed topic "${val}" (Demo).`, 'info');
          return state;
        }
        if (action === 'restore_topic') {
          const val = String(body.value ?? '').trim();
          setState((prev) => {
            const rt = prev.stats.reading_topics;
            return {
              ...prev,
              stats: {
                ...prev.stats,
                reading_topics: rt
                  ? {
                      ...rt,
                      open_world: rt.open_world.includes(val) ? rt.open_world : [...rt.open_world, val],
                      disabled: rt.disabled.filter((t) => t.toLowerCase() !== val.toLowerCase()),
                    }
                  : undefined,
              },
            };
          });
          showToast(`Restored topic "${val}" (Demo).`, 'success');
          return state;
        }
        if (action === 'schedule_add' || action === 'schedule_update' || action === 'schedule_delete' || action === 'schedule_reset') {
          showToast('Schedule updated (Demo preview).', 'success');
          return state;
        }
        if (action === 'skip' || action === 'next') {
          setLastEvalBanner(null);
          setState((prev) => {
            if (!prev.active_challenge) return prev;
            const cur = prev.active_challenge.step;
            const tot = prev.active_challenge.total_steps;
            if (cur < tot) {
              showToast(`Moved to Step ${cur + 1} of ${tot} (Demo).`, 'info');
              return {
                ...prev,
                active_challenge: { ...prev.active_challenge, step: cur + 1 },
              };
            }
            showToast('Session completed (Demo).', 'success');
            return { ...prev, has_active: false, active_challenge: null };
          });
          return state;
        }
        if (action === 'finish') {
          setState((prev) => ({ ...prev, has_active: false, active_challenge: null }));
          setLastEvalBanner(null);
          showToast('Session finished (Demo).', 'success');
          return state;
        }
        if (action === 'hint') {
          return {
            ...state,
            action_note: 'Hint: Try starting with "Last year, I tried a shortcut that backfired when..."',
          };
        }
        if (action === 'peek_card') {
          return {
            ...state,
            action_note: 'Reference card loaded (Demo preview).',
            chat_history: [
              ...state.chat_history,
              {
                id: Date.now(),
                role: 'bot',
                kind: 'hint',
                title: 'Reference card',
                text: 'Backfire — verb · /ˈbæk.faɪər/\nDefinition: Have the opposite and undesirable effect to what was intended.',
                transcription: '',
                sections: [
                  {
                    title: 'Backfire',
                    body: 'Pronunciation: /ˈbæk.faɪər/\n\nSpanish meaning: ••••\n\nDefinition: Have the opposite and undesirable effect to what was intended.',
                    quotes: [],
                    spoiler_indices: [0],
                  },
                ],
                spoilers: [{ label: 'Spanish meaning', text: 'Salir el tiro por la culata' }],
                step: state.active_challenge?.step ?? 1,
                total_steps: state.active_challenge?.total_steps ?? 4,
                session_type: state.active_challenge?.session_type ?? 'nightly_review',
                session_title: state.active_challenge?.session_title ?? 'Spaced review',
                target_terms: state.active_challenge?.target_terms ?? [],
                srs_updates: [],
                habit_events: [],
                has_audio: false,
                audio_kind: '',
                c1_upgrade_text: '',
                time_label: 'Now',
                timestamp: new Date().toISOString(),
              },
            ],
          };
        }
        showToast(`Demo action: ${action}`, 'info');
        return state;
      }

      setBusyAction(label ?? `action:${action}`);
      setLastError(null);
      try {
        const nextState = await sendDesktopAction(config.baseUrl, config.token, body);
        setState(nextState);
        void saveCachedState(nextState);
        if (action === 'finish' || action === 'final_finish' || action === 'skip' || action === 'next') {
          setLastEvalBanner(null);
        }
        if (
          nextState.action_note &&
          action !== 'quiz' &&
          action !== 'vquiz' &&
          action !== 'flash_rate' &&
          action !== 'peek_card' &&
          action !== 'hint'
        ) {
          showToast(nextState.action_note.slice(0, 140), 'info');
        }
        return nextState;
      } catch (err) {
        const msg = err instanceof Error ? err.message : `Action "${action}" failed.`;
        setLastError(msg);
        showToast(msg, 'error');
        return null;
      } finally {
        setBusyAction(null);
      }
    },
    [config.baseUrl, config.token, isDemo, showToast, state],
  );

  const fetchAudioUri = useCallback(
    async (
      kind: 'challenge' | 'reading' | 'pronounce' | 'smart' | 'term' | 'c1_upgrade',
      term = '',
    ): Promise<string | null> => {
      if (isDemo) {
        showToast('Connect your Render server in Settings to play neural HVPT audio.', 'info');
        return null;
      }
      try {
        return await downloadAudioToCache(config.baseUrl, config.token, kind, term);
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Audio could not be loaded.';
        showToast(msg, 'error');
        return null;
      }
    },
    [config.baseUrl, config.token, isDemo, showToast],
  );

  const value: AppContextValue = useMemo(
    () => ({
      ready,
      config,
      isDemo,
      isConfigured,
      themeMode,
      themeStyle,
      resolvedTheme,
      palette,
      activeTab,
      setActiveTab,
      modal,
      openModal: setModal,
      closeModal: () => setModal(null),
      state,
      widget,
      loading,
      busyAction,
      lastError,
      toast,
      showToast,
      notificationPrefs,
      feedbackPrefs,
      setThemeMode,
      setThemeStyle,
      updateNotificationPrefs,
      updateFeedbackPrefs,
      refreshAll,
      refreshWidget,
      saveAndTestConnection,
      switchToDemoMode,
      resetConnection,
      startModule,
      submitReply,
      runAction,
      fetchAudioUri,
      lastEvalBanner,
      clearEvalBanner: () => setLastEvalBanner(null),
    }),
    [
      activeTab,
      busyAction,
      config,
      fetchAudioUri,
      isConfigured,
      isDemo,
      lastError,
      lastEvalBanner,
      loading,
      modal,
      notificationPrefs,
      feedbackPrefs,
      palette,
      ready,
      refreshAll,
      refreshWidget,
      resetConnection,
      resolvedTheme,
      runAction,
      saveAndTestConnection,
      setThemeMode,
      setThemeStyle,
      showToast,
      startModule,
      state,
      submitReply,
      switchToDemoMode,
      themeMode,
      themeStyle,
      toast,
      updateNotificationPrefs,
      updateFeedbackPrefs,
      widget,
    ],
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}
