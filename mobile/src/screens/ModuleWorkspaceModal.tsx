import { BookOpen, Mic, Play, RotateCcw, Sparkles } from 'lucide-react-native';
import React from 'react';
import { Alert, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AmbientGlow } from '../components/ui/AmbientGlow';
import {
  BadgePill,
  CategoryTile,
  ProgressBar,
  SessionTopBar,
  StructuredContent,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import {
  MODULE_BY_COMMAND,
  SessionCommand,
  resolveModuleBySessionType,
} from '../data/modules';
import {
  MONO_FONT,
  RADIUS,
  SPACING,
  getCategoryTone,
  getReadableOnColor,
  toSentenceCase,
} from '../theme/colors';

export function ModuleWorkspaceModal({ command }: { command: SessionCommand }) {
  const insets = useSafeAreaInsets();
  const {
    palette,
    state,
    busyAction,
    startModule,
    openModal,
    closeModal,
    setActiveTab,
  } = useApp();

  const mod = MODULE_BY_COMMAND[command];
  if (!mod) return null;

  const tone = getCategoryTone(mod.category, palette);
  const activeSession = state.active_challenge;
  const activeMod = resolveModuleBySessionType(activeSession?.session_type);

  // Detect if THIS module already has something pending (without calling AI!)
  const isThisSessionActive = Boolean(
    activeSession &&
      mod.launchTarget === 'session' &&
      (activeMod?.command === mod.command ||
        (mod.command === 'street' && activeSession.session_type === 'morning_new_terms')),
  );
  const isOtherSessionActive = Boolean(
    activeSession && mod.launchTarget === 'session' && !isThisSessionActive,
  );
  const isFlashPending = Boolean(
    mod.command === 'flash' &&
      state.flash_session &&
      !state.flash_session.finished &&
      state.flash_session.current_index < state.flash_session.total,
  );
  const isQuizPending = Boolean(
    mod.launchTarget === 'vquiz' &&
      state.vocab_quiz &&
      !state.vocab_quiz.finished &&
      state.vocab_quiz.current_index < state.vocab_quiz.total,
  );
  const isReadingLoaded = Boolean(mod.launchTarget === 'read' && state.reading);

  const hasPending = isThisSessionActive || isFlashPending || isQuizPending;

  // Relevant history filtered strictly to this module (read-only, zero AI calls)
  const moduleHistory = state.chat_history
    .filter((item) => {
      if (!item.session_type) return false;
      const resolved = resolveModuleBySessionType(item.session_type);
      return resolved?.command === mod.command;
    })
    .slice(-4)
    .reverse();

  const statTiles: { label: string; value: string }[] = (() => {
    if (mod.voiceFirst) {
      return [
        { label: 'Mode', value: 'Voice-first' },
        { label: 'Format', value: mod.stepsLabel },
        { label: 'Scorer', value: 'Azure IPA' },
      ];
    }
    if (mod.category === 'vocab') {
      return [
        { label: 'Due today', value: String(state.due_today) },
        { label: 'Queue', value: String(state.stats.custom_queue.length) },
        { label: 'Leeches', value: String(state.stats.leeches_count) },
      ];
    }
    if (mod.category === 'quizzes') {
      return [
        { label: 'Format', value: mod.stepsLabel },
        { label: 'Bank', value: String(state.stats.total) },
        { label: 'Due today', value: String(state.due_today) },
      ];
    }
    if (mod.launchTarget === 'read') {
      return [
        { label: 'Format', value: mod.stepsLabel },
        { label: 'Audio', value: 'HVPT neural' },
        { label: 'Topics', value: String((state.stats.reading_topics?.custom.length ?? 0) + (state.stats.reading_topics?.core.length ?? 0) + (state.stats.reading_topics?.open_world.length ?? 0) || state.stats.custom_topics.length) },
      ];
    }
    return [
      { label: 'Format', value: mod.stepsLabel },
      { label: 'Streak', value: `${state.streak_current}d` },
      { label: 'Bank', value: String(state.stats.total) },
    ];
  })();

  const handleResume = () => {
    triggerHaptic('light');
    if (isThisSessionActive) {
      openModal({ type: 'session' });
    } else if (isFlashPending) {
      openModal({ type: 'flash' });
    } else if (isQuizPending) {
      openModal({ type: 'vquiz' });
    }
  };

  const handleStartFresh = () => {
    if (hasPending || isOtherSessionActive) {
      Alert.alert(
        'Start new session?',
        isOtherSessionActive && activeSession
          ? `This will replace your active "${toSentenceCase(activeSession.session_title)}" session (Step ${activeSession.step}/${activeSession.total_steps}).`
          : 'This will start a fresh session and replace the paused one in this module.',
        [
          { text: 'Cancel', style: 'cancel' },
          {
            text: 'Start fresh',
            style: 'destructive',
            onPress: () => void startModule(mod.command),
          },
        ],
      );
      return;
    }
    void startModule(mod.command);
  };

  const starting = busyAction === `start:${mod.command}`;

  return (
    <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top }]}>
      <AmbientGlow tintKey={mod.command} palette={palette} intensity={1.15} />

      <SessionTopBar
        title={toSentenceCase(mod.title)}
        barColor={tone.solid}
        palette={palette}
        onClose={closeModal}
      />

      <ScrollView
        contentContainerStyle={[
          styles.content,
          { paddingBottom: Math.max(SPACING.xxxl, insets.bottom + 24) },
        ]}
        showsVerticalScrollIndicator={false}
      >
        {/* Hero Space Card */}
        <TactileCard palette={palette} accentColor={tone.solid} lipColor={tone.lip}>
          <View style={styles.heroTop}>
            <CategoryTile category={mod.category} icon={mod.icon} palette={palette} size={56} />
            <View style={{ flex: 1, gap: 5 }}>
              <View style={styles.badgeWrap}>
                <BadgePill label={toSentenceCase(mod.badge)} bg={tone.soft} fg={tone.text} />
                {mod.voiceFirst ? (
                  <BadgePill label="Mic ready" bg={palette.emeraldSoft} fg={palette.emeraldText} />
                ) : null}
              </View>
              <Text style={[styles.heroTitle, { color: palette.textPrimary }]}>
                {toSentenceCase(mod.title)}
              </Text>
            </View>
          </View>
          <Text style={[styles.heroDesc, { color: palette.textSecondary }]}>
            {mod.description}
          </Text>
        </TactileCard>

        {/* Quick Context Metrics */}
        <View style={styles.statsRow}>
          {statTiles.map((st) => (
            <View
              key={st.label}
              style={[
                styles.statTile,
                {
                  backgroundColor: palette.surface,
                  borderColor: palette.border,
                  borderBottomColor: palette.borderLip,
                },
              ]}
            >
              <Text style={[styles.statVal, { color: palette.textPrimary }]}>{st.value}</Text>
              <Text style={[styles.statLbl, { color: palette.textMuted }]}>{st.label}</Text>
            </View>
          ))}
        </View>

        {/* Speaking Studio Callout for Voice-First Modules */}
        {mod.voiceFirst ? (
          <TactileCard palette={palette} accentColor={palette.emerald}>
            <View style={styles.speakingRow}>
              <View style={[styles.micCircle, { backgroundColor: palette.emeraldSoft }]}>
                <Mic size={22} color={palette.emeraldText} strokeWidth={2.5} />
              </View>
              <View style={{ flex: 1, gap: 3 }}>
                <Text style={[styles.speakingTitle, { color: palette.textPrimary }]}>
                  Dedicated speaking studio
                </Text>
                <Text style={[styles.speakingSub, { color: palette.textSecondary }]}>
                  Opens with model audio above and a live 16 kHz WAV recorder (up to 29s) with phoneme-level Azure scoring.
                </Text>
              </View>
            </View>
          </TactileCard>
        ) : null}

        {/* Active / Pending Card Inside This Module */}
        {hasPending ? (
          <TactileCard palette={palette} accentColor={palette.cobalt} lipColor={palette.cobaltLip}>
            <View style={{ gap: SPACING.sm }}>
              <BadgePill label="In progress" bg={palette.cobaltSoft} fg={palette.cobaltText} />
              <Text style={[styles.pendingTitle, { color: palette.textPrimary }]}>
                {isThisSessionActive && activeSession
                  ? `Step ${activeSession.step} of ${activeSession.total_steps}`
                  : isFlashPending && state.flash_session
                    ? `Card ${state.flash_session.current_index + 1} of ${state.flash_session.total}`
                    : state.vocab_quiz
                      ? `Question ${state.vocab_quiz.current_index + 1} of ${state.vocab_quiz.total}`
                      : 'Paused session'}
              </Text>
              <ProgressBar
                progress={
                  isThisSessionActive && activeSession
                    ? activeSession.step / Math.max(1, activeSession.total_steps)
                    : isFlashPending && state.flash_session
                      ? state.flash_session.current_index / Math.max(1, state.flash_session.total)
                      : state.vocab_quiz
                        ? state.vocab_quiz.current_index / Math.max(1, state.vocab_quiz.total)
                        : 0
                }
                color={palette.cobalt}
                palette={palette}
                height={10}
              />
              <TactileButton
                title="Resume session"
                variant="success"
                fullWidth
                palette={palette}
                icon={
                  <Play
                    size={15}
                    color={getReadableOnColor(palette.emerald)}
                    fill={getReadableOnColor(palette.emerald)}
                  />
                }
                onPress={handleResume}
              />
            </View>
          </TactileCard>
        ) : null}

        {/* Loaded Reading Shortcut */}
        {isReadingLoaded && state.reading ? (
          <TactileCard palette={palette} accentColor={palette.emerald}>
            <View style={{ gap: SPACING.sm }}>
              <BadgePill label="Current article" bg={palette.emeraldSoft} fg={palette.emeraldText} />
              <Text style={[styles.pendingTitle, { color: palette.textPrimary }]}>
                {state.reading.title}
              </Text>
              <TactileButton
                title="Open reading"
                variant="secondary"
                fullWidth
                palette={palette}
                icon={<BookOpen size={15} color={palette.textPrimary} strokeWidth={2.5} />}
                onPress={() => {
                  closeModal();
                  setActiveTab('read');
                }}
              />
            </View>
          </TactileCard>
        ) : null}

        {/* Gentle Warning If Another Session Is Active */}
        {isOtherSessionActive && activeSession ? (
          <View style={[styles.warnStrip, { backgroundColor: palette.amberSoft, borderColor: palette.amber }]}>
            <Sparkles size={15} color={palette.amberText} strokeWidth={2.5} />
            <Text style={[styles.warnText, { color: palette.amberText }]}>
              {`${toSentenceCase(activeSession.session_title)} (step ${activeSession.step}/${activeSession.total_steps}) is currently active. Starting fresh will replace it.`}
            </Text>
          </View>
        ) : null}

        {/* Explicit Start Button — User chooses when to trigger AI */}
        <TactileButton
          title={hasPending ? 'Start new instead' : mod.launchTarget === 'read' ? 'Generate new article' : 'Start session'}
          variant={hasPending ? 'secondary' : mod.voiceFirst ? 'success' : mod.category === 'quizzes' ? 'amber' : mod.category === 'writing' ? 'violet' : 'primary'}
          fullWidth
          loading={starting}
          palette={palette}
          icon={
            hasPending ? (
              <RotateCcw size={15} color={palette.textPrimary} strokeWidth={2.5} />
            ) : (
              <Play
                size={15}
                color={getReadableOnColor(
                  mod.voiceFirst
                    ? palette.emerald
                    : mod.category === 'quizzes'
                      ? palette.amber
                      : mod.category === 'writing'
                        ? palette.violet
                        : palette.cobalt,
                )}
                fill={getReadableOnColor(
                  mod.voiceFirst
                    ? palette.emerald
                    : mod.category === 'quizzes'
                      ? palette.amber
                      : mod.category === 'writing'
                        ? palette.violet
                        : palette.cobalt,
                )}
              />
            )
          }
          onPress={handleStartFresh}
        />

        {/* Module-Specific Recent History */}
        <View style={styles.histSection}>
          <Text style={[styles.histHead, { color: palette.textMuted }]}>Recent activity</Text>
          {moduleHistory.length === 0 ? (
            <TactileCard palette={palette} padding={SPACING.md}>
              <Text style={[styles.emptyHist, { color: palette.textMuted }]}>
                No recent items for {toSentenceCase(mod.title)} yet. Tap Start session whenever you’re ready.
              </Text>
            </TactileCard>
          ) : (
            moduleHistory.map((item) => (
              <TactileCard key={item.id} palette={palette} padding={SPACING.md}>
                <View style={styles.histTop}>
                  <BadgePill
                    label={item.role === 'user' ? 'You' : toSentenceCase(item.title || item.kind)}
                    bg={item.role === 'user' ? palette.cobaltSoft : palette.surfaceMuted}
                    fg={item.role === 'user' ? palette.cobaltText : palette.textSecondary}
                  />
                  {item.time_label ? (
                    <Text style={[styles.histTime, { color: palette.textMuted }]}>{item.time_label}</Text>
                  ) : null}
                </View>
                <StructuredContent sections={item.sections} spoilers={item.spoilers} palette={palette} />
              </TactileCard>
            ))
          )}
        </View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  content: {
    padding: SPACING.lg,
    gap: SPACING.md,
  },
  heroTop: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
    marginBottom: SPACING.md,
  },
  badgeWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
  },
  heroTitle: {
    fontSize: 23,
    fontWeight: '900',
    letterSpacing: -0.3,
  },
  heroDesc: {
    fontSize: 14.5,
    lineHeight: 21,
    fontWeight: '600',
  },
  statsRow: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  statTile: {
    flex: 1,
    borderRadius: RADIUS.lg,
    borderWidth: 1.5,
    borderBottomWidth: 3.5,
    paddingVertical: SPACING.md,
    paddingHorizontal: SPACING.xs,
    alignItems: 'center',
    gap: 3,
  },
  statVal: {
    fontSize: 15,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  statLbl: {
    fontSize: 11,
    fontWeight: '700',
  },
  speakingRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
  },
  micCircle: {
    width: 44,
    height: 44,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  speakingTitle: {
    fontSize: 14.5,
    fontWeight: '900',
  },
  speakingSub: {
    fontSize: 12.5,
    lineHeight: 18,
    fontWeight: '600',
  },
  pendingTitle: {
    fontSize: 16,
    fontWeight: '900',
  },
  warnStrip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.sm + 2,
  },
  warnText: {
    flex: 1,
    fontSize: 12.5,
    lineHeight: 17.5,
    fontWeight: '700',
  },
  histSection: {
    gap: SPACING.sm,
    marginTop: SPACING.xs,
  },
  histHead: {
    fontSize: 12,
    fontWeight: '800',
    paddingHorizontal: 2,
  },
  emptyHist: {
    fontSize: 13.5,
    lineHeight: 19,
    fontWeight: '600',
    textAlign: 'center',
  },
  histTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 6,
  },
  histTime: {
    fontSize: 11,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
});
