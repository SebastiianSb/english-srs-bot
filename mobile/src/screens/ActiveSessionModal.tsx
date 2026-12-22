import {
  CheckCircle2,
  Eye,
  Flag,
  History,
  Lightbulb,
  Send,
  Sparkles,
  Trophy,
  XCircle,
} from 'lucide-react-native';
import React, { useMemo, useState } from 'react';
import {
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
import { MODULE_BY_COMMAND } from '../data/modules';
import { MONO_FONT, RADIUS, SPACING } from '../theme/colors';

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

  const active = state.active_challenge;
  const modSpec = active ? MODULE_BY_COMMAND[active.session_type] : undefined;
  const isVoiceFirst = Boolean(modSpec?.voiceFirst);
  const sending = busyAction === 'reply';

  const registerHint = useMemo(() => {
    if (!active) return '';
    return active.text || '';
  }, [active]);

  const handleSendText = async () => {
    const clean = draft.trim();
    if (!clean || sending) return;
    triggerHaptic('light');
    const res = await submitReply({ text: clean });
    if (res) {
      setDraft('');
      triggerHaptic(res.passed ? 'success' : 'error');
    }
  };

  const handleSendAudio = async (audioB64: string, durationSec: number) => {
    const res = await submitReply({ audio_b64: audioB64, duration: durationSec });
    if (res) {
      triggerHaptic(res.passed ? 'success' : 'error');
    }
  };

  // Completed / empty state
  if (!active && !lastEvalBanner) {
    return (
      <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top, paddingBottom: insets.bottom }]}>
        <SessionTopBar title="Practice Session" palette={palette} onClose={closeModal} />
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
      </View>
    );
  }

  const progress = active ? active.step / Math.max(1, active.total_steps) : 1;

  return (
    <KeyboardAvoidingView
      style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top }]}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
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
              onPress={() => {
                triggerHaptic('light');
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
                label={active.session_title}
                bg={isVoiceFirst ? palette.emeraldSoft : palette.cobaltSoft}
                fg={isVoiceFirst ? palette.emeraldText : palette.cobaltText}
              />
              <RegisterBadge text={registerHint} palette={palette} />
              {active.focus_rule ? (
                <BadgePill label={active.focus_rule} bg={palette.violetSoft} fg={palette.violetText} />
              ) : null}
            </View>

            {/* Target Terms + Audio Row */}
            {(active.target_terms.length > 0 || active.has_audio) ? (
              <View style={styles.targetRow}>
                <View style={styles.targetChips}>
                  {active.target_terms.map((t) => (
                    <BadgePill
                      key={t}
                      label={t.toUpperCase()}
                      bg={palette.surface}
                      fg={palette.textPrimary}
                      mono
                    />
                  ))}
                </View>
                {active.has_audio ? (
                  <AudioPlayChip
                    label={active.audio_kind === 'challenge' ? 'Play Model' : 'Pronounce'}
                    kind={active.audio_kind === 'challenge' ? 'challenge' : 'pronounce'}
                    palette={palette}
                    accentColor={palette.emerald}
                  />
                ) : null}
              </View>
            ) : null}

            {/* Step 6→7 Optional Combined Checkpoint */}
            {active.awaiting_final_choice ? (
              <TactileCard
                palette={palette}
                accentColor={palette.emerald}
                lipColor={palette.emeraldLip}
              >
                <View style={{ gap: SPACING.md }}>
                  <BadgePill label="STEP 6 CHECKPOINT" bg={palette.emeraldSoft} fg={palette.emeraldText} />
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

            {/* Utility Controls: Hint / Peek Card / Finish */}
            {!active.awaiting_final_choice ? (
              <View style={styles.helperRow}>
                <Pressable
                  onPress={() => {
                    triggerHaptic('light');
                    void runAction({ action: 'hint' });
                  }}
                  style={[styles.helperBtn, { backgroundColor: palette.amberSoft, borderColor: palette.amber }]}
                >
                  <Lightbulb size={15} color={palette.amberText} strokeWidth={2.5} />
                  <Text style={[styles.helperText, { color: palette.amberText }]}>Hint</Text>
                </Pressable>

                {active.has_hidden_card ? (
                  <Pressable
                    onPress={() => {
                      triggerHaptic('light');
                      void runAction({ action: 'peek_card' });
                    }}
                    style={[styles.helperBtn, { backgroundColor: palette.cobaltSoft, borderColor: palette.cobalt }]}
                  >
                    <Eye size={15} color={palette.cobaltText} strokeWidth={2.5} />
                    <Text style={[styles.helperText, { color: palette.cobaltText }]}>Peek Card</Text>
                  </Pressable>
                ) : null}

                <Pressable
                  onPress={() => {
                    triggerHaptic('light');
                    void runAction({ action: 'finish' });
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

      {/* Bottom Evaluation Result Sheet (Duolingo-style Slide-Up Banner) */}
      {lastEvalBanner ? (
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
              {lastEvalBanner.completed ? (
                <Trophy size={24} color={palette.cobalt} strokeWidth={2.5} />
              ) : lastEvalBanner.passed ? (
                <CheckCircle2 size={24} color={palette.emerald} strokeWidth={2.6} />
              ) : (
                <XCircle size={24} color={palette.coral} strokeWidth={2.6} />
              )}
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
            title={lastEvalBanner.completed ? 'Done' : 'Continue'}
            variant={lastEvalBanner.completed ? 'primary' : lastEvalBanner.passed ? 'success' : 'coral'}
            fullWidth
            palette={palette}
            style={{ marginTop: SPACING.md }}
            onPress={() => {
              const wasDone = lastEvalBanner.completed;
              clearEvalBanner();
              if (wasDone) closeModal();
            }}
          />
        </View>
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
            <View style={{ gap: SPACING.sm }}>
              <VoiceRecorderBar
                palette={palette}
                sending={sending}
                onSendAudio={handleSendAudio}
                onError={(msg) => showToast(msg, 'error')}
              />
              <View style={styles.inputRow}>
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
                      backgroundColor: draft.trim() ? palette.cobalt : palette.surfaceMuted,
                      borderBottomColor: draft.trim() ? palette.cobaltLip : palette.border,
                    },
                  ]}
                >
                  <Send
                    size={19}
                    color={draft.trim() ? '#FFFFFF' : palette.textMuted}
                    strokeWidth={2.5}
                  />
                </Pressable>
              </View>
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
});
