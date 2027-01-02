import {
  Bell,
  Check,
  CheckCircle2,
  Coffee,
  Monitor,
  Moon,
  Palette as PaletteIcon,
  RefreshCw,
  Server,
  Sun,
  Trash2,
  Vibrate,
  Volume2,
  VolumeX,
} from 'lucide-react-native';
import * as Updates from 'expo-updates';
import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AudioPlayChip } from '../components/audio/AudioPlayerControls';
import { AmbientGlow } from '../components/ui/AmbientGlow';
import {
  BadgePill,
  SessionTopBar,
  StructuredContent,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { downloadChartToCache } from '../services/api';
import { REMINDER_DEFS, sendTestNotification } from '../services/notifications';
import { playSfx } from '../services/soundEffects';
import {
  MONO_FONT,
  RADIUS,
  SPACING,
  THEME_STYLES,
  ThemeMode,
  getThemeStyleMeta,
  toSentenceCase,
} from '../theme/colors';

export function SettingsModal() {
  const insets = useSafeAreaInsets();
  const {
    palette,
    config,
    isDemo,
    themeMode,
    themeStyle,
    setThemeMode,
    setThemeStyle,
    saveAndTestConnection,
    switchToDemoMode,
    resetConnection,
    notificationPrefs,
    updateNotificationPrefs,
    feedbackPrefs,
    updateFeedbackPrefs,
    closeModal,
    showToast,
    state,
    runAction,
  } = useApp();

  const [urlInput, setUrlInput] = useState(config.baseUrl);
  const [tokenInput, setTokenInput] = useState(config.token);
  const [testing, setTesting] = useState(false);
  const [testingNotif, setTestingNotif] = useState(false);
  const [checkingUpdate, setCheckingUpdate] = useState(false);
  const [updateMsg, setUpdateMsg] = useState<string | null>(null);
  const [connMsg, setConnMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const handleCheckUpdate = async () => {
    setCheckingUpdate(true);
    setUpdateMsg(null);
    try {
      if (!Updates.isEnabled) {
        setUpdateMsg('OTA updates are disabled in this dev build.');
        return;
      }
      const check = await Updates.checkForUpdateAsync();
      if (!check.isAvailable) {
        setUpdateMsg('You are already on the latest update.');
        triggerHaptic('success');
        return;
      }
      setUpdateMsg('Downloading update…');
      await Updates.fetchUpdateAsync();
      Alert.alert('Update ready', 'Restart now to apply the latest version?', [
        { text: 'Later', style: 'cancel' },
        {
          text: 'Restart now',
          onPress: () => {
            void Updates.reloadAsync();
          },
        },
      ]);
      setUpdateMsg('Update downloaded — tap Restart now or reopen the app.');
      triggerHaptic('success');
    } catch (err) {
      setUpdateMsg(err instanceof Error ? err.message : 'Unable to check for updates.');
      triggerHaptic('error');
    } finally {
      setCheckingUpdate(false);
    }
  };

  const handleTestNotif = async () => {
    setTestingNotif(true);
    try {
      const res = await sendTestNotification();
      showToast(res.message, res.ok ? 'success' : 'error');
      triggerHaptic(res.ok ? 'success' : 'error');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to schedule test notification.', 'error');
    } finally {
      setTestingNotif(false);
    }
  };

  const handleSave = async () => {
    setTesting(true);
    setConnMsg(null);
    const res = await saveAndTestConnection(urlInput, tokenInput);
    setConnMsg({ ok: res.ok, text: res.message });
    triggerHaptic(res.ok ? 'success' : 'error');
    setTesting(false);
  };

  return (
    <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top }]}>
      <AmbientGlow tintKey="progress" palette={palette} />
      <SessionTopBar title="Settings & connection" palette={palette} onClose={closeModal} />
      <ScrollView
        style={{ flex: 1 }}
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        {/* Daily Pacing & Day off (Top card for instant visibility) */}
        <TactileCard palette={palette} accentColor={state.pacing?.day_off_active ? palette.emerald : palette.amber} lipColor={state.pacing?.day_off_active ? palette.emeraldLip : palette.amberLip}>
          <View style={styles.rowBetween}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <Coffee size={18} color={state.pacing?.day_off_active ? palette.emeraldText : palette.amberText} strokeWidth={2.5} />
              <Text style={[styles.cardTitle, { color: palette.textPrimary }]}>Daily pacing & day off</Text>
            </View>
            <BadgePill
              label={`${state.pacing?.daily_cap ?? 8}/day`}
              bg={palette.cobaltSoft}
              fg={palette.cobaltText}
              mono
            />
          </View>
          <Text style={[styles.cardSub, { color: palette.textMuted }]}>
            {state.pacing?.day_off_active
              ? 'Day off is active today. Your streak is protected and automated challenges are muted.'
              : state.pacing && state.pacing.deferred_count > 0
                ? `${state.pacing.deferred_count} extra term(s) are gently spread across the next 3–7 days so your backlog never snowballs.`
                : 'If you miss days, extra terms are spread smoothly over 3–7 days (max 8/day) — zero terms are ever lost.'}
          </Text>
          {state.pacing?.day_off_active ? (
            <BadgePill label="Day off active today" bg={palette.emeraldSoft} fg={palette.emeraldText} />
          ) : (
            <TactileButton
              title="Take a day off (protect streak)"
              variant="secondary"
              compact
              fullWidth
              palette={palette}
              icon={<Coffee size={15} color={palette.amberText} strokeWidth={2.5} />}
              onPress={() => {
                Alert.alert(
                  'Take a day off?',
                  `Protects your ${state.streak_current}d streak, spreads today's pending terms across 3–7 days (max ${state.pacing?.daily_cap ?? 8}/day), and mutes automated reminders today.`,
                  [
                    { text: 'Cancel', style: 'cancel' },
                    {
                      text: 'Activate Day off',
                      onPress: () => {
                        void runAction({ action: 'day_off' });
                      },
                    },
                  ],
                );
              }}
            />
          )}
        </TactileCard>

        {/* Theme Selector */}
        <TactileCard palette={palette}>
          <Text style={[styles.cardTitle, { color: palette.textPrimary }]}>Appearance</Text>
          <Text style={[styles.cardSub, { color: palette.textMuted }]}>
            {`${getThemeStyleMeta(themeStyle).name} in Light, Dark, or follow your phone.`}
          </Text>
          <View style={styles.themeRow}>
            {(
              [
                { id: 'system', label: 'System', icon: Monitor },
                { id: 'light', label: 'Light', icon: Sun },
                { id: 'dark', label: 'Dark', icon: Moon },
              ] as { id: ThemeMode; label: string; icon: typeof Sun }[]
            ).map(({ id, label, icon: Icon }) => {
              const active = themeMode === id;
              return (
                <Pressable
                  key={id}
                  onPress={() => {
                    triggerHaptic('light');
                    void setThemeMode(id);
                  }}
                  style={[
                    styles.themeOpt,
                    {
                      backgroundColor: active ? palette.cobalt : palette.surfaceMuted,
                      borderColor: active ? palette.cobaltLip : palette.border,
                      borderBottomWidth: active ? 3.5 : 1.5,
                    },
                  ]}
                >
                  <Icon size={18} color={active ? palette.cyanOnSolid : palette.textSecondary} strokeWidth={2.5} />
                  <Text style={[styles.themeLbl, { color: active ? palette.cyanOnSolid : palette.textPrimary }]}>
                    {label}
                  </Text>
                </Pressable>
              );
            })}
          </View>
        </TactileCard>

        {/* App Style Selector (6 curated palettes in Dark & Light) */}
        <TactileCard palette={palette}>
          <View style={styles.rowBetween}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <PaletteIcon size={18} color={palette.cobaltText} strokeWidth={2.5} />
              <Text style={[styles.cardTitle, { color: palette.textPrimary }]}>App style</Text>
            </View>
            <BadgePill
              label={getThemeStyleMeta(themeStyle).code}
              bg={palette.cobaltSoft}
              fg={palette.cobaltText}
              mono
            />
          </View>
          <Text style={[styles.cardSub, { color: palette.textMuted }]}>
            Switch colors and ambient background glow across all modules. Each style adapts to Light & Dark mode.
          </Text>
          <View style={styles.styleGrid}>
            {THEME_STYLES.map((st) => {
              const active = themeStyle === st.id;
              return (
                <Pressable
                  key={st.id}
                  accessibilityRole="button"
                  accessibilityState={{ selected: active }}
                  accessibilityLabel={`${st.code} ${st.name}`}
                  onPress={() => {
                    triggerHaptic('light');
                    playSfx('tap');
                    void setThemeStyle(st.id);
                  }}
                  style={[
                    styles.styleTile,
                    {
                      backgroundColor: active ? palette.surfaceElevated : palette.surfaceMuted,
                      borderColor: active ? palette.cobalt : palette.border,
                      borderBottomColor: active ? palette.cobaltLip : palette.borderLip,
                      borderBottomWidth: active ? 4 : 2,
                    },
                  ]}
                >
                  <View style={styles.styleTileTop}>
                    <Text style={[styles.styleCode, { color: active ? palette.cobaltText : palette.textMuted }]}>
                      {st.code}
                    </Text>
                    {active ? (
                      <View style={[styles.styleCheck, { backgroundColor: palette.cobalt }]}>
                        <Check size={11} color={palette.cyanOnSolid} strokeWidth={3} />
                      </View>
                    ) : null}
                  </View>
                  <View style={styles.swatchRow}>
                    {st.swatches.map((hex, i) => (
                      <View
                        key={`${st.id}-sw-${i}`}
                        style={[
                          styles.swatchDot,
                          {
                            backgroundColor: hex,
                            borderColor: palette.isDark ? 'rgba(255,255,255,0.22)' : 'rgba(10,14,39,0.16)',
                          },
                        ]}
                      />
                    ))}
                  </View>
                  <Text numberOfLines={1} style={[styles.styleName, { color: palette.textPrimary }]}>
                    {st.name}
                  </Text>
                  <Text numberOfLines={1} style={[styles.styleTag, { color: palette.textMuted }]}>
                    {st.tagline}
                  </Text>
                </Pressable>
              );
            })}
          </View>
        </TactileCard>

        {/* Render Server Connection */}
        <TactileCard palette={palette} accentColor={isDemo ? palette.amber : palette.emerald} lipColor={isDemo ? palette.amberLip : palette.emeraldLip}>
          <View style={styles.rowBetween}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <Server size={18} color={palette.cobalt} strokeWidth={2.5} />
              <Text style={[styles.cardTitle, { color: palette.textPrimary }]}>Render API Sync</Text>
            </View>
            <BadgePill
              label={isDemo ? 'Demo mode' : 'Live sync'}
              bg={isDemo ? palette.amberSoft : palette.emeraldSoft}
              fg={isDemo ? palette.amberText : palette.emeraldText}
            />
          </View>
          <Text style={[styles.cardSub, { color: palette.textMuted }]}>
            Stored safely in Keychain / Encrypted SharedPreferences (SecureStore). Shares 100% live state with Telegram and Omarchy.
          </Text>

          <View style={styles.fieldGroup}>
            <Text style={[styles.label, { color: palette.textSecondary }]}>Server URL</Text>
            <TextInput
              value={urlInput}
              onChangeText={setUrlInput}
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="url"
              placeholder="https://your-bot.onrender.com"
              placeholderTextColor={palette.textMuted}
              style={[styles.input, { backgroundColor: palette.background, borderColor: palette.border, color: palette.textPrimary }]}
            />
          </View>

          <View style={styles.fieldGroup}>
            <Text style={[styles.label, { color: palette.textSecondary }]}>WIDGET_TOKEN</Text>
            <TextInput
              value={tokenInput}
              onChangeText={setTokenInput}
              autoCapitalize="none"
              autoCorrect={false}
              secureTextEntry
              placeholder="Paste your WIDGET_TOKEN"
              placeholderTextColor={palette.textMuted}
              style={[styles.input, { backgroundColor: palette.background, borderColor: palette.border, color: palette.textPrimary }]}
            />
          </View>

          {connMsg ? (
            <View
              style={[
                styles.msgBox,
                {
                  backgroundColor: connMsg.ok ? palette.emeraldSoft : palette.coralSoft,
                  borderColor: connMsg.ok ? palette.emerald : palette.coral,
                },
              ]}
            >
              <CheckCircle2 size={16} color={connMsg.ok ? palette.emerald : palette.coral} strokeWidth={2.5} />
              <Text style={[styles.msgText, { color: palette.textPrimary }]}>{connMsg.text}</Text>
            </View>
          ) : null}

          <View style={{ gap: SPACING.sm, marginTop: SPACING.md }}>
            <TactileButton
              title="Test & Connect"
              variant="primary"
              fullWidth
              loading={testing}
              palette={palette}
              onPress={() => void handleSave()}
            />
            {!isDemo ? (
              <TactileButton
                title="Preview Demo Mode"
                variant="secondary"
                fullWidth
                palette={palette}
                onPress={() => void switchToDemoMode()}
              />
            ) : null}
            {(config.baseUrl || config.token) ? (
              <TactileButton
                title="Clear Saved Credentials"
                variant="coral"
                fullWidth
                palette={palette}
                icon={<Trash2 size={16} color="#FFFFFF" strokeWidth={2.4} />}
                onPress={() => {
                  setUrlInput('');
                  setTokenInput('');
                  void resetConnection();
                }}
              />
            ) : null}
          </View>
        </TactileCard>

        {/* Sounds & Feel (Independent from AI Voice/TTS & Reminders) */}
        <TactileCard palette={palette}>
          <View style={styles.rowBetween}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              {feedbackPrefs.sfxEnabled ? (
                <Volume2 size={18} color={palette.emerald} strokeWidth={2.5} />
              ) : (
                <VolumeX size={18} color={palette.textMuted} strokeWidth={2.5} />
              )}
              <Text style={[styles.cardTitle, { color: palette.textPrimary }]}>Sounds & Feel</Text>
            </View>
            <Switch
              value={feedbackPrefs.sfxEnabled}
              onValueChange={(v) => {
                void updateFeedbackPrefs({ ...feedbackPrefs, sfxEnabled: v });
                if (v) playSfx('correct', { force: true });
              }}
              trackColor={{ false: palette.surfaceMuted, true: palette.emerald }}
            />
          </View>
          <Text style={[styles.cardSub, { color: palette.textMuted }]}>
            App chimes for taps, answers & completions. Completely separate from AI Voice/TTS pronunciation and your mic recordings.
          </Text>

          {feedbackPrefs.sfxEnabled ? (
            <View style={{ gap: SPACING.sm, marginBottom: SPACING.md }}>
              <Text style={[styles.label, { color: palette.textSecondary }]}>SFX volume</Text>
              <View style={styles.themeRow}>
                {[
                  { v: 0.25, label: '25%' },
                  { v: 0.5, label: '50%' },
                  { v: 0.75, label: '75%' },
                  { v: 1.0, label: '100%' },
                ].map((opt) => {
                  const active = Math.abs(feedbackPrefs.sfxVolume - opt.v) < 0.08;
                  return (
                    <Pressable
                      key={opt.label}
                      onPress={() => {
                        void updateFeedbackPrefs({ ...feedbackPrefs, sfxVolume: opt.v });
                        playSfx('step_next', { force: true });
                      }}
                      style={[
                        styles.themeOpt,
                        {
                          backgroundColor: active ? palette.emeraldSoft : palette.surfaceElevated,
                          borderColor: active ? palette.emerald : palette.border,
                        },
                      ]}
                    >
                      <Text style={[styles.themeLbl, { color: active ? palette.emeraldText : palette.textSecondary }]}>
                        {opt.label}
                      </Text>
                    </Pressable>
                  );
                })}
              </View>
            </View>
          ) : null}

          <View style={[styles.notifRow, { borderTopColor: palette.border, marginBottom: SPACING.sm }]}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flex: 1 }}>
              <Vibrate size={16} color={palette.cobaltText} strokeWidth={2.5} />
              <View style={{ flex: 1 }}>
                <Text style={[styles.notifTitle, { color: palette.textPrimary }]}>Haptic Vibration</Text>
                <Text style={[styles.notifTime, { color: palette.textMuted }]}>Tactile feedback on buttons & answers</Text>
              </View>
            </View>
            <Switch
              value={feedbackPrefs.hapticsEnabled}
              onValueChange={(v) => void updateFeedbackPrefs({ ...feedbackPrefs, hapticsEnabled: v })}
              trackColor={{ false: palette.surfaceMuted, true: palette.cobalt }}
            />
          </View>

          <TactileButton
            title="Test App Sound"
            variant="secondary"
            compact
            fullWidth
            palette={palette}
            icon={<Volume2 size={15} color={palette.emerald} strokeWidth={2.5} />}
            onPress={() => playSfx('complete', { force: true })}
          />
        </TactileCard>

        {/* Local Reminders (Colombia Schedule) */}
        <TactileCard palette={palette}>
          <View style={styles.rowBetween}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <Bell size={18} color={palette.amber} strokeWidth={2.5} />
              <Text style={[styles.cardTitle, { color: palette.textPrimary }]}>Local Reminders</Text>
            </View>
            <Switch
              value={notificationPrefs.enabled}
              onValueChange={(v) => void updateNotificationPrefs({ ...notificationPrefs, enabled: v })}
              trackColor={{ false: palette.surfaceMuted, true: palette.emerald }}
            />
          </View>
          <Text style={[styles.cardSub, { color: palette.textMuted }]}>
            Optional device notifications aligned to your Colombia (UTC-5) schedule.
          </Text>
          {notificationPrefs.enabled ? (
            <View style={{ gap: SPACING.sm, marginTop: SPACING.xs }}>
              {REMINDER_DEFS.map((r) => (
                <View key={r.key} style={[styles.notifRow, { borderTopColor: palette.border }]}>
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.notifTitle, { color: palette.textPrimary }]}>{r.title}</Text>
                    <Text style={[styles.notifTime, { color: palette.cobaltText }]}>
                      {String(r.bogotaHour).padStart(2, '0')}:{String(r.bogotaMinute).padStart(2, '0')} Bogota
                    </Text>
                  </View>
                  <Switch
                    value={notificationPrefs[r.key]}
                    onValueChange={(v) =>
                      void updateNotificationPrefs({ ...notificationPrefs, [r.key]: v })
                    }
                    trackColor={{ false: palette.surfaceMuted, true: palette.cobalt }}
                  />
                </View>
              ))}
            </View>
          ) : null}
          <TactileButton
            title="Send Test Notification (2s)"
            variant="secondary"
            compact
            fullWidth
            loading={testingNotif}
            palette={palette}
            icon={<Bell size={15} color={palette.amber} strokeWidth={2.5} />}
            style={{ marginTop: SPACING.md }}
            onPress={() => void handleTestNotif()}
          />
        </TactileCard>

        {/* App Update Diagnostics */}
        <TactileCard palette={palette}>
          <View style={styles.rowBetween}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <RefreshCw size={16} color={palette.cobaltText} strokeWidth={2.5} />
              <Text style={[styles.cardTitle, { color: palette.textPrimary }]}>App updates</Text>
            </View>
            <BadgePill
              label={Updates.channel || 'preview'}
              bg={palette.surfaceMuted}
              fg={palette.textSecondary}
              mono
            />
          </View>
          <Text style={[styles.cardSub, { color: palette.textMuted }]}>
            {`Build: ${Updates.updateId ? Updates.updateId.slice(0, 8) : 'embedded'} · Runtime: ${Updates.runtimeVersion || 'dev'}`}
          </Text>
          {updateMsg ? (
            <Text style={[styles.cardSub, { color: palette.cobaltText, marginTop: 0 }]}>
              {updateMsg}
            </Text>
          ) : null}
          <TactileButton
            title="Check for update"
            variant="secondary"
            compact
            fullWidth
            loading={checkingUpdate}
            palette={palette}
            icon={<RefreshCw size={14} color={palette.textPrimary} strokeWidth={2.4} />}
            onPress={() => void handleCheckUpdate()}
          />
        </TactileCard>

        {/* Clean Human-Readable Snapshot */}
        {(() => {
          const activeTopicsCount = state.stats.reading_topics
            ? state.stats.reading_topics.custom.length +
              state.stats.reading_topics.core.length +
              state.stats.reading_topics.open_world.length
            : state.stats.custom_topics.length;
          const scheduleTime = state.schedule_data.time || '';
          const dayModeLabel = toSentenceCase(state.schedule_data.day_mode || 'Daily schedule');
          return (
            <TactileCard palette={palette}>
              <View style={styles.rowBetween}>
                <Text style={[styles.cardTitle, { color: palette.textPrimary }]}>Your snapshot</Text>
                <BadgePill label={dayModeLabel} bg={palette.cobaltSoft} fg={palette.cobaltText} />
              </View>
              <Text style={[styles.cardSub, { color: palette.textMuted }]}>
                {scheduleTime
                  ? `Synced with your Colombia (UTC-5) clock · ${scheduleTime}. Manage your full schedule in Progress.`
                  : 'Synced with your Colombia (UTC-5) clock. Manage your full schedule in Progress.'}
              </Text>
              <View style={styles.snapGrid}>
                <View style={[styles.snapTile, { backgroundColor: palette.surfaceMuted, borderColor: palette.border }]}>
                  <Text style={[styles.snapLabel, { color: palette.textMuted }]}>Streak</Text>
                  <Text style={[styles.snapValue, { color: palette.textPrimary }]}>
                    {`${state.streak_current}d`}
                  </Text>
                  <Text style={[styles.snapSub, { color: palette.textSecondary }]}>
                    {`Best: ${state.stats.streak_best}d`}
                  </Text>
                </View>
                <View style={[styles.snapTile, { backgroundColor: palette.surfaceMuted, borderColor: palette.border }]}>
                  <Text style={[styles.snapLabel, { color: palette.textMuted }]}>Memory bank</Text>
                  <Text style={[styles.snapValue, { color: palette.textPrimary }]}>
                    {`${state.stats.total}`}
                  </Text>
                  <Text style={[styles.snapSub, { color: palette.textSecondary }]}>
                    {`${state.stats.mastered} mastered · ${state.stats.reviewing} reviewing`}
                  </Text>
                </View>
                <View style={[styles.snapTile, { backgroundColor: palette.surfaceMuted, borderColor: palette.border }]}>
                  <Text style={[styles.snapLabel, { color: palette.textMuted }]}>Due today</Text>
                  <Text style={[styles.snapValue, { color: palette.cobaltText }]}>
                    {`${state.due_today}`}
                  </Text>
                  <Text style={[styles.snapSub, { color: palette.textSecondary }]}>
                    {`${state.stats.learning} learning`}
                  </Text>
                </View>
                <View style={[styles.snapTile, { backgroundColor: palette.surfaceMuted, borderColor: palette.border }]}>
                  <Text style={[styles.snapLabel, { color: palette.textMuted }]}>Saved items</Text>
                  <Text style={[styles.snapValue, { color: palette.textPrimary }]}>
                    {`${state.stats.custom_queue.length}`}
                  </Text>
                  <Text style={[styles.snapSub, { color: palette.textSecondary }]}>
                    {`${state.stats.grammar_bank.length} grammar · ${activeTopicsCount} topics`}
                  </Text>
                </View>
              </View>
            </TactileCard>
          );
        })()}
      </ScrollView>
    </View>
  );
}

export function ChartViewerModal() {
  const insets = useSafeAreaInsets();
  const { palette, isDemo, config, closeModal, showToast } = useApp();
  const [uri, setUri] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const loadChart = async () => {
    if (isDemo) {
      showToast('Connect Render in Settings to load the live 4-panel Matplotlib chart.', 'info');
      return;
    }
    setLoading(true);
    try {
      const next = await downloadChartToCache(config.baseUrl, config.token);
      setUri(next);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to load chart image.', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadChart();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top, paddingBottom: insets.bottom }]}>
      <SessionTopBar
        title="4-Panel Server Chart"
        palette={palette}
        onClose={closeModal}
        rightSlot={
          <Pressable
            onPress={() => void loadChart()}
            style={[styles.refreshIcon, { backgroundColor: palette.surfaceMuted }]}
          >
            <RefreshCw size={17} color={palette.textPrimary} strokeWidth={2.5} />
          </Pressable>
        }
      />
      <View style={styles.chartStage}>
        {loading ? (
          <ActivityIndicator size="large" color={palette.cobalt} />
        ) : uri ? (
          <Image
            source={{ uri }}
            style={styles.chartImage}
            resizeMode="contain"
          />
        ) : (
          <TactileCard palette={palette}>
            <Text style={[styles.cardTitle, { color: palette.textPrimary }]}>
              {isDemo ? 'Demo Mode Active' : 'Chart Unavailable'}
            </Text>
            <Text style={[styles.cardSub, { color: palette.textSecondary, marginBottom: 0 }]}>
              {isDemo
                ? 'Connect your Render server URL and WIDGET_TOKEN in Settings to download the 4-panel Matplotlib PNG (includes 14-day activity & CAF trend).'
                : 'Tap refresh to retry loading /api/desktop/chart.'}
            </Text>
          </TactileCard>
        )}
      </View>
    </View>
  );
}

export function WordDetailModal({ term }: { term: string }) {
  const insets = useSafeAreaInsets();
  const { palette, state, runAction, busyAction, closeModal } = useApp();
  const summary = state.stats.words.find((w) => w.term.toLowerCase() === term.toLowerCase());
  const lookupItem = [...state.chat_history]
    .reverse()
    .find((c) => c.title.toLowerCase().includes(term.toLowerCase()));

  return (
    <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top, paddingBottom: insets.bottom }]}>
      <SessionTopBar title="Term Details" palette={palette} onClose={closeModal} />
      <ScrollView contentContainerStyle={styles.content}>
        <TactileCard palette={palette}>
          <Text style={[styles.detailTerm, { color: palette.textPrimary }]}>{summary?.term ?? term}</Text>
          {summary?.pronunciation ? (
            <Text style={[styles.detailIpa, { color: palette.cobaltText }]}>{summary.pronunciation}</Text>
          ) : null}
          <View style={styles.detailBadges}>
            {summary?.type ? <BadgePill label={summary.type} bg={palette.surfaceMuted} fg={palette.textSecondary} /> : null}
            {summary?.status ? (
              <BadgePill
                label={summary.status}
                bg={summary.status === 'mastered' ? palette.emeraldSoft : palette.cobaltSoft}
                fg={summary.status === 'mastered' ? palette.emeraldText : palette.cobaltText}
              />
            ) : null}
            {summary?.is_leech ? <BadgePill label="Leech" bg={palette.coralSoft} fg={palette.coralText} /> : null}
          </View>

          {summary?.meaning ? (
            <View style={[styles.meaningBanner, { backgroundColor: palette.cobaltSoft, borderColor: palette.cobalt }]}>
              <Text style={[styles.label, { color: palette.cobaltText }]}>MEANING</Text>
              <Text style={[styles.detailMeaning, { color: palette.textPrimary }]}>{summary.meaning}</Text>
            </View>
          ) : null}

          {summary ? (
            <View style={styles.metaGrid}>
              <View style={[styles.metaTile, { backgroundColor: palette.surfaceElevated }]}>
                <Text style={[styles.metaLbl, { color: palette.textMuted }]}>Interval</Text>
                <Text style={[styles.metaVal, { color: palette.textPrimary }]}>{summary.interval_days}d</Text>
              </View>
              <View style={[styles.metaTile, { backgroundColor: palette.surfaceElevated }]}>
                <Text style={[styles.metaLbl, { color: palette.textMuted }]}>Next Review</Text>
                <Text style={[styles.metaVal, { color: palette.textPrimary }]}>{summary.next_review_date || '—'}</Text>
              </View>
            </View>
          ) : null}

          <View style={styles.detailActions}>
            <AudioPlayChip label="Pronounce" kind="term" term={term} palette={palette} />
            <TactileButton
              title="Full Lookup"
              compact
              variant="secondary"
              loading={busyAction === 'action:lookup'}
              palette={palette}
              onPress={() => void runAction({ action: 'lookup', value: term })}
            />
          </View>
        </TactileCard>

        {lookupItem && lookupItem.sections.length > 0 ? (
          <TactileCard palette={palette}>
            <Text style={[styles.cardTitle, { color: palette.textPrimary, marginBottom: SPACING.sm }]}>
              Full Dictionary Card
            </Text>
            <StructuredContent
              sections={lookupItem.sections}
              spoilers={lookupItem.spoilers}
              palette={palette}
            />
          </TactileCard>
        ) : null}
      </ScrollView>
    </View>
  );
}

export function SessionHistoryModal() {
  const insets = useSafeAreaInsets();
  const { palette, state, runAction, openModal, closeModal } = useApp();

  return (
    <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top, paddingBottom: insets.bottom }]}>
      <SessionTopBar
        title="Session History"
        palette={palette}
        onClose={() => (state.active_challenge ? openModal({ type: 'session' }) : closeModal())}
        rightSlot={
          <Pressable
            onPress={() => void runAction({ action: 'clear_chat' })}
            style={[styles.refreshIcon, { backgroundColor: palette.coralSoft }]}
          >
            <Trash2 size={16} color={palette.coral} strokeWidth={2.5} />
          </Pressable>
        }
      />
      <ScrollView contentContainerStyle={styles.content}>
        {state.chat_history.length === 0 ? (
          <TactileCard palette={palette}>
            <Text style={[styles.cardSub, { color: palette.textMuted, marginBottom: 0 }]}>
              No history entries yet.
            </Text>
          </TactileCard>
        ) : (
          state.chat_history.map((item) => (
            <TactileCard
              key={item.id}
              palette={palette}
              accentColor={item.role === 'user' ? palette.cobalt : palette.border}
            >
              <View style={styles.rowBetween}>
                <BadgePill
                  label={item.role === 'user' ? 'You' : toSentenceCase(item.title || item.kind)}
                  bg={item.role === 'user' ? palette.cobaltSoft : palette.surfaceMuted}
                  fg={item.role === 'user' ? palette.cobaltText : palette.textSecondary}
                />
                {item.time_label ? (
                  <Text style={[styles.timeMono, { color: palette.textMuted }]}>{item.time_label}</Text>
                ) : null}
              </View>
              <View style={{ marginTop: SPACING.sm }}>
                <StructuredContent
                  sections={item.sections}
                  spoilers={item.spoilers}
                  palette={palette}
                />
              </View>
            </TactileCard>
          ))
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  content: {
    padding: SPACING.lg,
    gap: SPACING.lg,
    paddingBottom: SPACING.xxxl,
  },
  cardTitle: {
    fontSize: 16.5,
    fontWeight: '900',
  },
  cardSub: {
    fontSize: 13,
    lineHeight: 19,
    fontWeight: '600',
    marginTop: 4,
    marginBottom: SPACING.md,
  },
  rowBetween: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  themeRow: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  themeOpt: {
    flex: 1,
    borderWidth: 1.5,
    borderRadius: RADIUS.lg,
    paddingVertical: 12,
    alignItems: 'center',
    gap: 5,
  },
  themeLbl: {
    fontSize: 12.5,
    fontWeight: '800',
  },
  styleGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.sm,
  },
  styleTile: {
    flexBasis: '46%',
    flexGrow: 1,
    borderWidth: 1.5,
    borderRadius: RADIUS.lg,
    padding: SPACING.md,
    gap: 6,
  },
  styleTileTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    minHeight: 18,
  },
  styleCode: {
    fontSize: 11,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  styleCheck: {
    width: 18,
    height: 18,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  swatchRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    marginVertical: 2,
  },
  swatchDot: {
    width: 22,
    height: 22,
    borderRadius: RADIUS.pill,
    borderWidth: 1,
  },
  styleName: {
    fontSize: 13.5,
    fontWeight: '900',
    letterSpacing: -0.1,
  },
  styleTag: {
    fontSize: 11,
    fontWeight: '600',
  },
  fieldGroup: {
    gap: 5,
    marginBottom: SPACING.md,
  },
  label: {
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 0.6,
  },
  input: {
    height: 46,
    borderRadius: RADIUS.md,
    borderWidth: 1.5,
    paddingHorizontal: SPACING.md,
    fontSize: 14.5,
    fontWeight: '500',
  },
  msgBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    padding: SPACING.md,
  },
  msgText: {
    flex: 1,
    fontSize: 13,
    fontWeight: '700',
  },
  notifRow: {
    flexDirection: 'row',
    alignItems: 'center',
    borderTopWidth: 1,
    paddingTop: SPACING.sm,
    gap: SPACING.md,
  },
  notifTitle: {
    fontSize: 14,
    fontWeight: '800',
  },
  notifTime: {
    fontSize: 11.5,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
  statusMono: {
    fontSize: 12,
    lineHeight: 18,
    fontFamily: MONO_FONT,
    marginTop: 6,
  },
  snapGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.sm,
  },
  snapTile: {
    flexBasis: '46%',
    flexGrow: 1,
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    padding: SPACING.md,
    gap: 2,
  },
  snapLabel: {
    fontSize: 11.5,
    fontWeight: '700',
  },
  snapValue: {
    fontSize: 22,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  snapSub: {
    fontSize: 11.5,
    fontWeight: '600',
    lineHeight: 15,
  },
  refreshIcon: {
    width: 34,
    height: 34,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  chartStage: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: SPACING.md,
  },
  chartImage: {
    width: '100%',
    height: '100%',
  },
  detailTerm: {
    fontSize: 28,
    fontWeight: '900',
    letterSpacing: -0.4,
  },
  detailIpa: {
    fontSize: 15,
    fontWeight: '700',
    fontFamily: MONO_FONT,
    marginTop: 4,
  },
  detailBadges: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
    marginTop: SPACING.md,
  },
  meaningBanner: {
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    padding: SPACING.md,
    marginTop: SPACING.md,
  },
  detailMeaning: {
    fontSize: 17,
    fontWeight: '800',
    marginTop: 2,
  },
  metaGrid: {
    flexDirection: 'row',
    gap: SPACING.sm,
    marginTop: SPACING.md,
  },
  metaTile: {
    flex: 1,
    borderRadius: RADIUS.md,
    padding: SPACING.md,
  },
  metaLbl: {
    fontSize: 11.5,
    fontWeight: '700',
  },
  metaVal: {
    fontSize: 15,
    fontWeight: '900',
    fontFamily: MONO_FONT,
    marginTop: 2,
  },
  detailActions: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: SPACING.lg,
  },
  timeMono: {
    fontSize: 11,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
});
