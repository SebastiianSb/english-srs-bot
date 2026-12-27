import {
  CheckCircle2,
  Eye,
  Flag,
  History,
  Lightbulb,
  Mic,
  Send,
  SkipForward,
  Sparkles,
  Trophy,
  X,
  XCircle,
} from 'lucide-react-native';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Animated,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AudioPlayChip } from '../components/audio/AudioPlayerControls';
import { VoiceRecorderBar } from '../components/audio/VoiceRecorderBar';
import { AmbientGlow } from '../components/ui/AmbientGlow';
import {
  ConfettiBurst,
  PopScaleBadge,
  ShakeContainer,
  SlideUpEntrance,
} from '../components/ui/MotionEffects';
import {
  BadgePill,
  RegisterBadge,
  SessionTopBar,
  StructuredContent,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { resolveModuleBySessionType } from '../data/modules';
import { playSfx } from '../services/soundEffects';
import { loadSessionDraft, saveSessionDraft } from '../services/storage';
import { MONO_FONT, RADIUS, SPACING, toSentenceCase } from '../theme/colors';
import { ChatHistoryItem } from '../types/api';

export function ActiveSessionModal() {
  const insets = useSafeAreaInsets();
  const {
    palette,
    state,
    busyAction,
    submitReply,
    runAction,
    closeModal,
    openModal,
    showToast,
    lastEvalBanner,
    clearEvalBanner,
  } = useApp();

  const [draft, setDraft] = useState('');
  const [textOpenForVoice, setTextOpenForVoice] = useState(false);
  const [sendingKind, setSendingKind] = useState<'text' | 'audio' | null>(null);
  const [micPhase, setMicPhase] = useState<'idle' | 'recording' | 'preview'>('idle');
  const [shakeKey, setShakeKey] = useState(0);
  const [helperSheet, setHelperSheet] = useState<{
    kind: 'peek' | 'hint';
    title: string;
    item?: ChatHistoryItem;
    fallbackText?: string;
  } | null>(null);
  const pulseAnim = useRef(new Animated.Value(0.35)).current;

  useEffect(() => {
    void loadSessionDraft().then((saved) => {
      if (saved) setDraft((cur) => cur || saved);
    });
  }, []);

  useEffect(() => {
    const t = setTimeout(() => {
      void saveSessionDraft(draft);
    }, 300);
    return () => clearTimeout(t);
  }, [draft]);

  const active = state.active_challenge;
  const modSpec = active ? resolveModuleBySessionType(active.session_type) : undefined;
  const isVoiceFirst = Boolean(modSpec?.voiceFirst);
  const sending = busyAction === 'reply';

  const handleOpenHelper = async (action: 'hint' | 'peek_card') => {
    if (busyAction) return;
    triggerHaptic('light');
    playSfx('tap');
    const prevLen = state.chat_history.length;
    const res = await runAction({ action });
    if (!res) return;
    const latestChat = res.chat_history.length > prevLen
      ? res.chat_history[res.chat_history.length - 1]
      : [...res.chat_history].reverse().find((c) => c.kind === 'hint');
    if (latestChat) {
      setHelperSheet({
        kind: action === 'peek_card' ? 'peek' : 'hint',
        title: action === 'peek_card' ? 'Reference card' : 'Tutor hint',
        item: latestChat,
      });
    } else if (res.action_note) {
      setHelperSheet({
        kind: action === 'peek_card' ? 'peek' : 'hint',
        title: action === 'peek_card' ? 'Reference card' : 'Tutor hint',
        fallbackText: res.action_note,
      });
    }
  };

  useEffect(() => {
    if (!sending) {
      pulseAnim.setValue(0.35);
      return;
    }
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulseAnim, { toValue: 1, duration: 550, useNativeDriver: true }),
        Animated.timing(pulseAnim, { toValue: 0.35, duration: 550, useNativeDriver: true }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [pulseAnim, sending]);

  const registerHint = useMemo(() => {
    if (!active) return '';
    return active.text || '';
  }, [active]);

  const handleSendText = async () => {
    const clean = draft.trim();
    if (!clean || sending) return;
    triggerHaptic('light');
    playSfx('send');
    setSendingKind('text');
    try {
      const res = await submitReply({ text: clean });
      if (res) {
        setDraft('');
        void saveSessionDraft('');
        triggerHaptic(res.passed || res.completed ? 'success' : 'error');
        playSfx(res.completed ? 'complete' : res.passed ? 'correct' : 'wrong');
        if (!res.passed && !res.completed) setShakeKey((k) => k + 1);
      }
    } finally {
      setSendingKind(null);
    }
  };

  const handleSendAudio = async (audioB64: string, durationSec: number) => {
    setSendingKind('audio');
    try {
      const res = await submitReply({ audio_b64: audioB64, duration: durationSec });
      if (res) {
        triggerHaptic(res.passed || res.completed ? 'success' : 'error');
        playSfx(res.completed ? 'complete' : res.passed ? 'correct' : 'wrong');
        if (!res.passed && !res.completed) setShakeKey((k) => k + 1);
      }
    } finally {
      setSendingKind(null);
    }
  };

  const confirmFinish = () => {
    Alert.alert(
      'Finish Session',
      'Wrap up this active session now? Your completed steps and streak stay saved.',
      [
        { text: 'Keep Practicing', style: 'cancel' },
        {
          text: 'Finish',
          style: 'default',
          onPress: () => {
            triggerHaptic('success');
            playSfx('complete');
            void runAction({ action: 'finish' });
          },
        },
      ],
    );
  };

  // Completed session recap: keep full chat visible until next session starts
  if (!active && !lastEvalBanner) {
    const hasHistory = state.chat_history.length > 0;
    return (
      <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top, paddingBottom: insets.bottom }]}>
        <SessionTopBar
          title={hasHistory ? 'Session Recap' : 'Practice Session'}
          progress={hasHistory ? 1 : undefined}
          progressLabel={hasHistory ? 'Done' : undefined}
          barColor={palette.emerald}
          palette={palette}
          onClose={closeModal}
        />
        {hasHistory ? (
          <>
            <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
              <TactileCard palette={palette} accentColor={palette.emerald} lipColor={palette.emeraldLip}>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: SPACING.sm }}>
                  <Trophy size={24} color={palette.emerald} strokeWidth={2.5} />
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.emptyTitle, { color: palette.textPrimary, fontSize: 18 }]}>
                      Session Completed
                    </Text>
                    <Text style={[styles.emptySub, { color: palette.textSecondary, textAlign: 'left', fontSize: 13 }]}>
                      Full recap stays here until you start the next challenge.
                    </Text>
                  </View>
                </View>
              </TactileCard>
              {state.chat_history.map((item) => (
                <TactileCard
                  key={item.id}
                  palette={palette}
                  accentColor={item.role === 'user' ? palette.cobalt : palette.border}
                >
                  <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                    <BadgePill
                      label={item.role === 'user' ? 'You' : toSentenceCase(item.title || item.kind)}
                      bg={item.role === 'user' ? palette.cobaltSoft : palette.surfaceMuted}
                      fg={item.role === 'user' ? palette.cobaltText : palette.textSecondary}
                    />
                    {item.time_label ? (
                      <Text style={[styles.stepMono, { color: palette.textMuted, fontSize: 11 }]}>{item.time_label}</Text>
                    ) : null}
                  </View>
                  <StructuredContent
                    sections={item.sections}
                    spoilers={item.spoilers}
                    palette={palette}
                  />
                </TactileCard>
              ))}
            </ScrollView>
            <View style={[styles.composer, { backgroundColor: palette.surface, borderTopColor: palette.border, paddingBottom: Math.max(SPACING.md, insets.bottom + 4) }]}>
              <TactileButton title="Close" variant="primary" fullWidth palette={palette} onPress={closeModal} />
            </View>
          </>
        ) : (
          <View style={styles.emptyWrap}>
            <View style={[styles.emptyIcon, { backgroundColor: palette.emeraldSoft }]}>
              <Trophy size={40} color={palette.emerald} strokeWidth={2.3} />
            </View>
            <Text style={[styles.emptyTitle, { color: palette.textPrimary }]}>No Active Session</Text>
            <Text style={[styles.emptySub, { color: palette.textSecondary }]}>
              Pick any drill from Today or Modules to start a fresh guided workout.
            </Text>
            <TactileButton
              title="Back to Modules"
              palette={palette}
              onPress={closeModal}
              style={{ marginTop: SPACING.md }}
            />
          </View>
        )}
      </View>
    );
  }

  const progress = active ? active.step / Math.max(1, active.total_steps) : 1;

  return (
    <KeyboardAvoidingView
      style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top }]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <AmbientGlow tintKey={modSpec?.command ?? active?.session_type ?? 'review'} palette={palette} />
      <SessionTopBar
        progress={progress}
        progressLabel={active ? `${active.step}/${active.total_steps}` : 'Done'}
        palette={palette}
        onClose={() => {
          clearEvalBanner();
          closeModal();
        }}
        barColor={isVoiceFirst ? palette.emerald : palette.cobalt}
        rightSlot={
          <View style={styles.topRightRow}>
            {active ? (
              <Text style={[styles.stepMono, { color: palette.textSecondary }]}>
                {active.step}/{active.total_steps}
              </Text>
            ) : null}
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Session History"
              onPress={() => {
                triggerHaptic('light');
                playSfx('tap');
                openModal({ type: 'history' });
              }}
              style={[styles.historyBtn, { backgroundColor: palette.surfaceMuted }]}
              hitSlop={6}
            >
              <History size={17} color={palette.textSecondary} strokeWidth={2.4} />
            </Pressable>
          </View>
        }
      />

      {/* Active Challenge Workspace */}
      <ScrollView
        style={{ flex: 1 }}
        contentContainerStyle={styles.scrollContent}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        {active ? (
          <>
            {/* Session Title + Badges */}
            <View style={styles.sessionMeta}>
              <BadgePill
                label={toSentenceCase(active.session_title)}
                bg={isVoiceFirst ? palette.emeraldSoft : palette.cobaltSoft}
                fg={isVoiceFirst ? palette.emeraldText : palette.cobaltText}
              />
              {isVoiceFirst ? (
                <BadgePill label="Speaking studio" bg={palette.emeraldSoft} fg={palette.emeraldText} />
              ) : null}
              <RegisterBadge text={registerHint} palette={palette} />
              {active.focus_rule ? (
                <BadgePill label={toSentenceCase(active.focus_rule)} bg={palette.violetSoft} fg={palette.violetText} />
              ) : null}
            </View>

            {/* Target Terms + Audio Row */}
            {(active.target_terms.length > 0 || active.has_audio) ? (
              <View style={styles.targetRow}>
                <View style={styles.targetChips}>
                  {active.target_terms.map((t) => (
                    <BadgePill
                      key={t}
                      label={toSentenceCase(t)}
                      bg={palette.surface}
                      fg={palette.textPrimary}
                      mono
                    />
                  ))}
                </View>
                {active.has_audio ? (
                  <AudioPlayChip
                    label={active.audio_kind === 'challenge' ? 'Play model' : 'Pronounce'}
                    kind={active.audio_kind === 'challenge' ? 'challenge' : 'pronounce'}
                    palette={palette}
                    accentColor={palette.emerald}
                  />
                ) : null}
              </View>
            ) : null}

            {/* Dedicated Voice-First Model Audio Banner */}
            {isVoiceFirst && active.has_audio ? (
              <TactileCard palette={palette} accentColor={palette.emerald} padding={SPACING.md}>
                <View style={styles.speakingStudioRow}>
                  <View style={[styles.speakingStudioIcon, { backgroundColor: palette.emeraldSoft }]}>
                    <Mic size={19} color={palette.emeraldText} strokeWidth={2.5} />
                  </View>
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.speakingStudioTitle, { color: palette.textPrimary }]}>
                      Listen, then record your voice
                    </Text>
                    <Text style={[styles.speakingStudioSub, { color: palette.textSecondary }]}>
                      Azure scores pronunciation, fluency & phonemes.
                    </Text>
                  </View>
                </View>
              </TactileCard>
            ) : null}

            {/* Step 6→7 Optional Combined Checkpoint */}
            {active.awaiting_final_choice ? (
              <TactileCard
                palette={palette}
                accentColor={palette.emerald}
                lipColor={palette.emeraldLip}
              >
                <View style={{ gap: SPACING.md }}>
                  <BadgePill label="Step 6 checkpoint" bg={palette.emeraldSoft} fg={palette.emeraldText} />
                  <Text style={[styles.checkpointTitle, { color: palette.textPrimary }]}>
                    Ready for the Combined Step 7 Bonus?
                  </Text>
                  <Text style={[styles.checkpointBody, { color: palette.textSecondary }]}>
                    {active.final_choice_text ||
                      'Combine today’s terms in one final synthesis prompt, or wrap up here.'}
                  </Text>
                  <View style={styles.checkpointBtns}>
                    <TactileButton
                      title="Continue to Step 7"
                      variant="success"
                      fullWidth
                      loading={busyAction === 'action:final_continue'}
                      palette={palette}
                      onPress={() => void runAction({ action: 'final_continue' })}
                    />
                    <TactileButton
                      title="Finish Here"
                      variant="secondary"
                      fullWidth
                      loading={busyAction === 'action:final_finish'}
                      palette={palette}
                      onPress={() => void runAction({ action: 'final_finish' })}
                    />
                  </View>
                </View>
              </TactileCard>
            ) : (
              /* Main Single Step Card */
              <TactileCard palette={palette}>
                <StructuredContent
                  sections={active.sections}
                  spoilers={active.spoilers}
                  palette={palette}
                />
              </TactileCard>
            )}

            {/* Utility Controls: Hint / Peek card / Next / Finish */}
            {!active.awaiting_final_choice ? (
              <View style={styles.helperRow}>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="Hint"
                  disabled={Boolean(busyAction)}
                  onPress={() => void handleOpenHelper('hint')}
                  style={[styles.helperBtn, { backgroundColor: palette.amberSoft, borderColor: palette.amber }]}
                >
                  {busyAction === 'action:hint' ? (
                    <ActivityIndicator size="small" color={palette.amberText} />
                  ) : (
                    <Lightbulb size={15} color={palette.amberText} strokeWidth={2.5} />
                  )}
                  <Text style={[styles.helperText, { color: palette.amberText }]}>Hint</Text>
                </Pressable>

                {active.has_hidden_card ? (
                  <Pressable
                    accessibilityRole="button"
                    accessibilityLabel="Peek card"
                    disabled={Boolean(busyAction)}
                    onPress={() => void handleOpenHelper('peek_card')}
                    style={[styles.helperBtn, { backgroundColor: palette.cobaltSoft, borderColor: palette.cobalt }]}
                  >
                    {busyAction === 'action:peek_card' ? (
                      <ActivityIndicator size="small" color={palette.cobaltText} />
                    ) : (
                      <Eye size={15} color={palette.cobaltText} strokeWidth={2.5} />
                    )}
                    <Text style={[styles.helperText, { color: palette.cobaltText }]}>Peek card</Text>
                  </Pressable>
                ) : null}

                {active.total_steps > 1 ? (
                  <Pressable
                    accessibilityRole="button"
                    accessibilityLabel="Next step"
                    disabled={Boolean(busyAction)}
                    onPress={() => {
                      triggerHaptic('light');
                      playSfx('step_next');
                      void runAction({ action: 'skip' });
                    }}
                    style={[
                      styles.helperBtn,
                      {
                        backgroundColor: palette.emeraldSoft,
                        borderColor: palette.emerald,
                        opacity: busyAction === 'action:skip' ? 0.75 : 1,
                      },
                    ]}
                  >
                    {busyAction === 'action:skip' ? (
                      <ActivityIndicator size="small" color={palette.emeraldText} />
                    ) : (
                      <SkipForward size={15} color={palette.emeraldText} strokeWidth={2.5} />
                    )}
                    <Text style={[styles.helperText, { color: palette.emeraldText }]}>
                      {busyAction === 'action:skip' ? 'Loading...' : 'Next'}
                    </Text>
                  </Pressable>
                ) : null}

                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="Finish session"
                  disabled={Boolean(busyAction)}
                  onPress={() => {
                    triggerHaptic('light');
                    confirmFinish();
                  }}
                  style={[styles.helperBtn, { backgroundColor: palette.surface, borderColor: palette.border }]}
                >
                  <Flag size={15} color={palette.textSecondary} strokeWidth={2.5} />
                  <Text style={[styles.helperText, { color: palette.textSecondary }]}>Finish</Text>
                </Pressable>
              </View>
            ) : null}
          </>
        ) : null}
      </ScrollView>

      {/* Confetti celebration overlay on Workout Completion */}
      <ConfettiBurst triggerKey={Boolean(lastEvalBanner?.completed)} />

      {/* In-Session Peek Card / Hint Sheet (never hidden behind full-screen modal!) */}
      {helperSheet ? (
        <View style={[styles.helperOverlay, { backgroundColor: palette.overlay }]}>
          <Pressable
            style={{ flex: 1 }}
            onPress={() => setHelperSheet(null)}
          />
          <SlideUpEntrance triggerKey={helperSheet.title + (helperSheet.item?.id ?? '')}>
            <View
              style={[
                styles.helperSheetCard,
                {
                  backgroundColor: palette.surface,
                  borderTopColor: helperSheet.kind === 'peek' ? palette.cobalt : palette.amber,
                  paddingBottom: Math.max(SPACING.xl, insets.bottom + 12),
                },
              ]}
            >
              <View style={styles.helperSheetHeader}>
                <BadgePill
                  label={helperSheet.title}
                  bg={helperSheet.kind === 'peek' ? palette.cobaltSoft : palette.amberSoft}
                  fg={helperSheet.kind === 'peek' ? palette.cobaltText : palette.amberText}
                />
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel="Close reference card"
                  onPress={() => setHelperSheet(null)}
                  style={[styles.helperCloseBtn, { backgroundColor: palette.surfaceMuted }]}
                >
                  <X size={18} color={palette.textPrimary} strokeWidth={2.5} />
                </Pressable>
              </View>
              <ScrollView style={{ maxHeight: 380 }} showsVerticalScrollIndicator={false}>
                {helperSheet.item ? (
                  <StructuredContent
                    sections={helperSheet.item.sections}
                    spoilers={helperSheet.item.spoilers}
                    palette={palette}
                  />
                ) : (
                  <Text style={[styles.helperFallbackText, { color: palette.textPrimary }]}>
                    {helperSheet.fallbackText}
                  </Text>
                )}
              </ScrollView>
              <TactileButton
                title="Close"
                variant="secondary"
                compact
                fullWidth
                palette={palette}
                style={{ marginTop: SPACING.md }}
                onPress={() => setHelperSheet(null)}
              />
            </View>
          </SlideUpEntrance>
        </View>
      ) : null}

      {/* Bottom Evaluation Result Sheet (Duolingo-style Slide-Up Banner) */}
      {lastEvalBanner ? (
        <SlideUpEntrance triggerKey={`${lastEvalBanner.completed}-${lastEvalBanner.passed}-${lastEvalBanner.transcription}`}>
        <ShakeContainer triggerKey={lastEvalBanner.passed || lastEvalBanner.completed ? 0 : shakeKey}>
        <View
          style={[
            styles.resultSheet,
            {
              backgroundColor: lastEvalBanner.completed
                ? palette.cobaltSoft
                : lastEvalBanner.passed
                  ? palette.emeraldSoft
                  : palette.coralSoft,
              borderTopColor: lastEvalBanner.completed
                ? palette.cobalt
                : lastEvalBanner.passed
                  ? palette.emerald
                  : palette.coral,
              paddingBottom: Math.max(SPACING.lg, insets.bottom + 8),
            },
          ]}
        >
          <ScrollView style={{ maxHeight: 280 }} showsVerticalScrollIndicator={false}>
            <View style={styles.resultHeader}>
              <PopScaleBadge triggerKey={`${lastEvalBanner.completed}-${lastEvalBanner.passed}`}>
                {lastEvalBanner.completed ? (
                  <Trophy size={24} color={palette.cobalt} strokeWidth={2.5} />
                ) : lastEvalBanner.passed ? (
                  <CheckCircle2 size={24} color={palette.emerald} strokeWidth={2.6} />
                ) : (
                  <XCircle size={24} color={palette.coral} strokeWidth={2.6} />
                )}
              </PopScaleBadge>
              <Text
                style={[
                  styles.resultTitle,
                  {
                    color: lastEvalBanner.completed
                      ? palette.cobaltText
                      : lastEvalBanner.passed
                        ? palette.emeraldText
                        : palette.coralText,
                  },
                ]}
              >
                {lastEvalBanner.completed
                  ? 'Workout Completed!'
                  : lastEvalBanner.passed
                    ? 'Great work!'
                    : 'Keep trying — check the feedback'}
              </Text>
            </View>

            {lastEvalBanner.transcription ? (
              <View style={[styles.transcriptBox, { backgroundColor: palette.surface, borderColor: palette.border }]}>
                <Text style={[styles.transcriptLabel, { color: palette.textMuted }]}>TRANSCRIPTION</Text>
                <Text style={[styles.transcriptText, { color: palette.textPrimary }]}>
                  “{lastEvalBanner.transcription}”
                </Text>
              </View>
            ) : null}

            {lastEvalBanner.sections.length > 0 ? (
              <View style={{ marginTop: SPACING.sm }}>
                <StructuredContent
                  sections={lastEvalBanner.sections}
                  spoilers={[]}
                  palette={palette}
                />
              </View>
            ) : null}

            {lastEvalBanner.c1UpgradeText ? (
              <View style={[styles.upgradeBox, { backgroundColor: palette.surface, borderColor: palette.emerald }]}>
                <View style={styles.upgradeTop}>
                  <Sparkles size={14} color={palette.emerald} strokeWidth={2.5} />
                  <Text style={[styles.upgradeLabel, { color: palette.emeraldText }]}>C1 UPGRADE</Text>
                </View>
                <Text style={[styles.upgradeText, { color: palette.textPrimary }]}>
                  {lastEvalBanner.c1UpgradeText}
                </Text>
                <View style={{ marginTop: 8 }}>
                  <AudioPlayChip
                    label="Play Upgrade"
                    kind="c1_upgrade"
                    term="latest"
                    palette={palette}
                    accentColor={palette.emerald}
                  />
                </View>
              </View>
            ) : null}

            {lastEvalBanner.srsUpdates.length > 0 ? (
              <View style={{ marginTop: SPACING.sm, gap: 4 }}>
                {lastEvalBanner.srsUpdates.map((line, i) => (
                  <Text key={i} style={[styles.srsLine, { color: palette.textSecondary }]}>
                    {line}
                  </Text>
                ))}
              </View>
            ) : null}
          </ScrollView>

          <TactileButton
            title={lastEvalBanner.completed ? 'View Full Recap' : 'Continue'}
            variant={lastEvalBanner.completed ? 'primary' : lastEvalBanner.passed ? 'success' : 'coral'}
            fullWidth
            palette={palette}
            style={{ marginTop: SPACING.md }}
            onPress={() => {
              // Keep the recap modal open when completed so user can review the whole session
              clearEvalBanner();
            }}
          />
        </View>
        </ShakeContainer>
        </SlideUpEntrance>
      ) : active && !active.awaiting_final_choice ? (
        /* Bottom Input Composer */
        <View
          style={[
            styles.composer,
            {
              backgroundColor: palette.surface,
              borderTopColor: palette.border,
              paddingBottom: Math.max(SPACING.md, insets.bottom + 4),
            },
          ]}
        >
          {sending ? (
            <Animated.View
              style={[
                styles.evaluatingBanner,
                {
                  backgroundColor: sendingKind === 'audio' ? palette.emeraldSoft : palette.cobaltSoft,
                  borderColor: sendingKind === 'audio' ? palette.emerald : palette.cobalt,
                  opacity: pulseAnim,
                },
              ]}
            >
              <ActivityIndicator
                size="small"
                color={sendingKind === 'audio' ? palette.emerald : palette.cobalt}
              />
              <View style={{ flex: 1 }}>
                <Text
                  style={[
                    styles.evaluatingTitle,
                    { color: sendingKind === 'audio' ? palette.emeraldText : palette.cobaltText },
                  ]}
                >
                  {sendingKind === 'audio'
                    ? 'Evaluating your voice...'
                    : 'Evaluating your answer...'}
                </Text>
                <Text style={[styles.evaluatingSub, { color: palette.textSecondary }]}>
                  {sendingKind === 'audio'
                    ? 'Transcribing & scoring phonemes with Azure Speech'
                    : 'Checking grammar, collocations & updating FSRS'}
                </Text>
              </View>
            </Animated.View>
          ) : null}

          {isVoiceFirst && !textOpenForVoice ? (
            <View style={{ gap: SPACING.sm }}>
              <VoiceRecorderBar
                palette={palette}
                prominent
                sending={sending}
                onSendAudio={handleSendAudio}
                onError={(msg) => showToast(msg, 'error')}
              />
              <Pressable onPress={() => setTextOpenForVoice(true)} style={{ alignSelf: 'center', padding: 4 }}>
                <Text style={[styles.typeFallbackText, { color: palette.textMuted }]}>
                  Prefer typing? Switch to text input
                </Text>
              </Pressable>
            </View>
          ) : (
            <View style={micPhase === 'idle' ? styles.inputRow : { gap: SPACING.sm }}>
              <VoiceRecorderBar
                palette={palette}
                sending={sending}
                onSendAudio={handleSendAudio}
                onPhaseChange={setMicPhase}
                onError={(msg) => showToast(msg, 'error')}
              />
              {micPhase === 'idle' ? (
                <>
                  <TextInput
                    value={draft}
                    onChangeText={setDraft}
                    placeholder="Write your sentence in English..."
                    placeholderTextColor={palette.textMuted}
                    multiline
                    maxLength={1200}
                    style={[
                      styles.textInput,
                      {
                        backgroundColor: palette.background,
                        borderColor: palette.border,
                        color: palette.textPrimary,
                      },
                    ]}
                  />
                  <Pressable
                    disabled={!draft.trim() || sending}
                    onPress={handleSendText}
                    style={[
                      styles.sendCircle,
                      {
                        backgroundColor: draft.trim() || sending ? palette.cobalt : palette.surfaceMuted,
                        borderBottomColor: draft.trim() || sending ? palette.cobaltLip : palette.border,
                      },
                    ]}
                  >
                    {sending ? (
                      <ActivityIndicator size="small" color="#FFFFFF" />
                    ) : (
                      <Send
                        size={19}
                        color={draft.trim() ? '#FFFFFF' : palette.textMuted}
                        strokeWidth={2.5}
                      />
                    )}
                  </Pressable>
                </>
              ) : null}
            </View>
          )}
        </View>
      ) : null}
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  topRightRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  stepMono: {
    fontSize: 12.5,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  historyBtn: {
    width: 34,
    height: 34,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  scrollContent: {
    padding: SPACING.lg,
    gap: SPACING.md,
    paddingBottom: SPACING.xxl,
  },
  sessionMeta: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.xs,
    alignItems: 'center',
  },
  targetRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
    flexWrap: 'wrap',
  },
  targetChips: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
  },
  checkpointTitle: {
    fontSize: 20,
    fontWeight: '900',
  },
  checkpointBody: {
    fontSize: 14.5,
    lineHeight: 21,
    fontWeight: '600',
  },
  checkpointBtns: {
    gap: SPACING.sm,
    marginTop: SPACING.xs,
  },
  helperRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.sm,
  },
  helperBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    borderWidth: 1.5,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 13,
    paddingVertical: 8,
  },
  helperText: {
    fontSize: 12.5,
    fontWeight: '800',
  },
  composer: {
    borderTopWidth: 1.5,
    paddingHorizontal: SPACING.lg,
    paddingTop: SPACING.md,
    gap: SPACING.sm,
  },
  evaluatingBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
    borderWidth: 1.5,
    borderRadius: RADIUS.lg,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.sm + 2,
  },
  evaluatingTitle: {
    fontSize: 13.5,
    fontWeight: '900',
  },
  evaluatingSub: {
    fontSize: 11.5,
    fontWeight: '600',
  },
  inputRow: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: SPACING.sm,
  },
  textInput: {
    flex: 1,
    minHeight: 46,
    maxHeight: 110,
    borderRadius: RADIUS.lg,
    borderWidth: 1.5,
    paddingHorizontal: SPACING.md,
    paddingVertical: 11,
    fontSize: 15,
    fontWeight: '500',
  },
  sendCircle: {
    width: 46,
    height: 46,
    borderRadius: RADIUS.lg,
    borderBottomWidth: 3.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
  typeFallbackText: {
    fontSize: 12.5,
    fontWeight: '700',
  },
  resultSheet: {
    borderTopWidth: 3,
    paddingHorizontal: SPACING.lg,
    paddingTop: SPACING.lg,
  },
  resultHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
    marginBottom: SPACING.sm,
  },
  resultTitle: {
    fontSize: 18,
    fontWeight: '900',
    flex: 1,
  },
  transcriptBox: {
    borderRadius: RADIUS.md,
    borderWidth: 1.5,
    padding: SPACING.md,
    marginTop: SPACING.xs,
  },
  transcriptLabel: {
    fontSize: 10.5,
    fontWeight: '800',
    letterSpacing: 0.6,
    marginBottom: 4,
  },
  transcriptText: {
    fontSize: 14.5,
    fontStyle: 'italic',
    lineHeight: 20,
  },
  upgradeBox: {
    borderRadius: RADIUS.md,
    borderWidth: 1.5,
    padding: SPACING.md,
    marginTop: SPACING.sm,
  },
  upgradeTop: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    marginBottom: 4,
  },
  upgradeLabel: {
    fontSize: 11,
    fontWeight: '900',
    letterSpacing: 0.5,
  },
  upgradeText: {
    fontSize: 14.5,
    fontWeight: '700',
    lineHeight: 20,
  },
  srsLine: {
    fontSize: 12,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
  emptyWrap: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: SPACING.xxl,
    gap: SPACING.sm,
  },
  emptyIcon: {
    width: 82,
    height: 82,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: SPACING.sm,
  },
  emptyTitle: {
    fontSize: 22,
    fontWeight: '900',
  },
  emptySub: {
    fontSize: 14.5,
    textAlign: 'center',
    lineHeight: 21,
  },
  speakingStudioRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm + 2,
  },
  speakingStudioIcon: {
    width: 38,
    height: 38,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  speakingStudioTitle: {
    fontSize: 14,
    fontWeight: '900',
  },
  speakingStudioSub: {
    fontSize: 12,
    fontWeight: '600',
    lineHeight: 16.5,
  },
  helperOverlay: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    zIndex: 40,
    justifyContent: 'flex-end',
  },
  helperSheetCard: {
    borderTopLeftRadius: RADIUS.xl,
    borderTopRightRadius: RADIUS.xl,
    borderTopWidth: 3.5,
    paddingHorizontal: SPACING.lg,
    paddingTop: SPACING.lg,
  },
  helperSheetHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: SPACING.md,
  },
  helperCloseBtn: {
    width: 32,
    height: 32,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  helperFallbackText: {
    fontSize: 14.5,
    lineHeight: 21,
    fontWeight: '600',
  },
});
