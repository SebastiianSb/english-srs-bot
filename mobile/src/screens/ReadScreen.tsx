import { BookOpen, CheckCircle2, Eye, Headphones, XCircle } from 'lucide-react-native';
import React, { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { AudioDeckPlayer } from '../components/audio/AudioPlayerControls';
import { AmbientGlow } from '../components/ui/AmbientGlow';
import {
  BadgePill,
  ProgressBar,
  StructuredContent,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { playSfx } from '../services/soundEffects';
import { MONO_FONT, RADIUS, SPACING } from '../theme/colors';

const LETTERS = ['A', 'B', 'C', 'D'];

export function ReadScreen() {
  const { palette, state, busyAction, startModule, runAction } = useApp();
  const [selectedOpt, setSelectedOpt] = useState<number | null>(null);
  const [quizFeedback, setQuizFeedback] = useState<{ ok: boolean; text: string } | null>(null);

  const reading = state.reading;
  const quiz = state.reading_quiz;

  const handleConfirmReadingQuiz = async () => {
    if (!quiz || selectedOpt === null || quizFeedback || busyAction) return;
    const res = await runAction({
      action: 'quiz',
      quiz_id: quiz.quiz_id,
      q_idx: quiz.current_index,
      opt_idx: selectedOpt,
    });
    const note = res?.action_note ?? '';
    const isOk = note.includes('✅');
    playSfx(isOk ? 'correct' : 'wrong');
    triggerHaptic(isOk ? 'success' : 'error');
    setQuizFeedback({ ok: isOk, text: note });
  };

  return (
    <View style={{ flex: 1, backgroundColor: palette.background }}>
      <AmbientGlow tintKey="read" palette={palette} />
      <ScrollView
        style={{ flex: 1 }}
        contentContainerStyle={styles.content}
        showsVerticalScrollIndicator={false}
      >
      <View style={styles.header}>
        <Text style={[styles.eyebrow, { color: palette.textMuted }]}>Comprehension lab</Text>
        <Text style={[styles.title, { color: palette.textPrimary }]}>Read & listen</Text>
      </View>

      {/* Dual Launch Switch */}
      <View style={styles.launchRow}>
        <TactileButton
          title="New Reading"
          variant="success"
          loading={busyAction === 'start:read'}
          palette={palette}
          style={{ flex: 1 }}
          icon={<BookOpen size={16} color={palette.cyanOnSolid} strokeWidth={2.5} />}
          onPress={() => {
            setQuizFeedback(null);
            void startModule('read');
          }}
        />
        <TactileButton
          title="Listening-first"
          variant="primary"
          loading={busyAction === 'start:listen'}
          palette={palette}
          style={{ flex: 1 }}
          icon={<Headphones size={16} color={palette.cyanOnSolid} strokeWidth={2.5} />}
          onPress={() => {
            setQuizFeedback(null);
            void startModule('listen');
          }}
        />
      </View>

      {!reading ? (
        <TactileCard palette={palette}>
          <Text style={[styles.emptyTitle, { color: palette.textPrimary }]}>No Article Loaded Yet</Text>
          <Text style={[styles.emptySub, { color: palette.textSecondary }]}>
            Launch a Deep Reading or Listening-First article with neural HVPT audio and 3 comprehension MCQs.
          </Text>
        </TactileCard>
      ) : (
        <>
          <TactileCard palette={palette}>
            <View style={styles.badgeRow}>
              <BadgePill
                label={reading.listening_first ? 'Listening-first' : 'Deep reading'}
                bg={reading.listening_first ? palette.cobaltSoft : palette.emeraldSoft}
                fg={reading.listening_first ? palette.cobaltText : palette.emeraldText}
              />
              {reading.topic ? (
                <BadgePill label={reading.topic.slice(0, 32)} bg={palette.surfaceMuted} fg={palette.textSecondary} />
              ) : null}
            </View>
            <Text style={[styles.articleTitle, { color: palette.textPrimary }]}>{reading.title}</Text>

            {reading.has_audio ? (
              <View style={{ marginTop: SPACING.md }}>
                <AudioDeckPlayer
                  title="Listen to Full Audio"
                  kind="reading"
                  palette={palette}
                />
              </View>
            ) : null}
          </TactileCard>

          {!reading.revealed ? (
            <TactileCard
              palette={palette}
              accentColor={palette.cobalt}
              lipColor={palette.cobaltLip}
            >
              <View style={{ gap: SPACING.md, alignItems: 'center' }}>
                <Text style={[styles.lockedTitle, { color: palette.textPrimary }]}>
                  Transcript Hidden
                </Text>
                <Text style={[styles.lockedSub, { color: palette.textSecondary }]}>
                  Listen to the full audio and try the quiz first. Reveal the article whenever you are ready.
                </Text>
                <TactileButton
                  title="Show Full Article"
                  variant="secondary"
                  fullWidth
                  palette={palette}
                  icon={<Eye size={16} color={palette.textPrimary} strokeWidth={2.5} />}
                  onPress={() => void runAction({ action: 'show_article' })}
                />
              </View>
            </TactileCard>
          ) : (
            <TactileCard palette={palette}>
              <StructuredContent
                sections={reading.sections}
                spoilers={reading.spoilers}
                palette={palette}
              />
            </TactileCard>
          )}
        </>
      )}

      {/* Comprehension Quiz Section */}
      {quiz && !quiz.finished ? (
        <TactileCard
          palette={palette}
          accentColor={palette.amber}
          lipColor={palette.amberLip}
        >
          <View style={styles.quizTop}>
            <BadgePill label="Comprehension quiz" bg={palette.amberSoft} fg={palette.amberText} />
            <Text style={[styles.quizStep, { color: palette.textSecondary }]}>
              {quiz.current_index + 1}/{quiz.total}
            </Text>
          </View>
          <View style={{ marginVertical: SPACING.sm }}>
            <ProgressBar
              progress={quiz.current_index / Math.max(1, quiz.total)}
              palette={palette}
              color={palette.amber}
              height={10}
            />
          </View>
          <Text style={[styles.quizQ, { color: palette.textPrimary }]}>{quiz.question}</Text>

          <View style={{ gap: SPACING.sm, marginTop: SPACING.md }}>
            {quiz.options.map((opt, oi) => {
              const isPicked = selectedOpt === oi;
              return (
                <Pressable
                  key={oi}
                  disabled={Boolean(quizFeedback) || Boolean(busyAction)}
                  onPress={() => {
                    triggerHaptic('light');
                    playSfx('tap');
                    setSelectedOpt(oi);
                  }}
                  style={[
                    styles.optRow,
                    {
                      backgroundColor: isPicked ? palette.cobaltSoft : palette.surfaceElevated,
                      borderColor: isPicked ? palette.cobaltText : palette.border,
                      borderBottomColor: isPicked ? palette.cobaltLip : palette.borderLip,
                    },
                  ]}
                >
                  <View style={[styles.letterBox, { backgroundColor: isPicked ? palette.cobalt : palette.amberSoft }]}>
                    <Text style={[styles.letterTxt, { color: isPicked ? palette.cyanOnSolid : palette.amberText }]}>
                      {LETTERS[oi] ?? '?'}
                    </Text>
                  </View>
                  <Text style={[styles.optTxt, { color: palette.textPrimary }]}>{opt}</Text>
                  {isPicked ? (
                    <CheckCircle2 size={17} color={palette.cobaltText} strokeWidth={2.6} />
                  ) : null}
                </Pressable>
              );
            })}
          </View>

          {!quizFeedback ? (
            <TactileButton
              title="Confirm answer"
              variant="primary"
              fullWidth
              disabled={selectedOpt === null}
              loading={busyAction === 'action:quiz'}
              palette={palette}
              style={{ marginTop: SPACING.md }}
              onPress={() => void handleConfirmReadingQuiz()}
            />
          ) : (
            <View style={{ gap: SPACING.sm, marginTop: SPACING.md }}>
              <View
                style={[
                  styles.inlineFb,
                  {
                    marginTop: 0,
                    backgroundColor: quizFeedback.ok ? palette.emeraldSoft : palette.coralSoft,
                    borderColor: quizFeedback.ok ? palette.emerald : palette.coral,
                  },
                ]}
              >
                {quizFeedback.ok ? (
                  <CheckCircle2 size={18} color={palette.emerald} strokeWidth={2.5} />
                ) : (
                  <XCircle size={18} color={palette.coral} strokeWidth={2.5} />
                )}
                <Text style={[styles.inlineFbText, { color: palette.textPrimary }]}>
                  {quizFeedback.text}
                </Text>
              </View>
              <TactileButton
                title="Next question"
                variant={quizFeedback.ok ? 'success' : 'coral'}
                compact
                fullWidth
                palette={palette}
                onPress={() => {
                  playSfx('step_next');
                  setQuizFeedback(null);
                  setSelectedOpt(null);
                }}
              />
            </View>
          )}
        </TactileCard>
      ) : quiz && quiz.finished ? (
        <TactileCard palette={palette} accentColor={palette.emerald} lipColor={palette.emeraldLip}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
            <CheckCircle2 size={24} color={palette.emerald} strokeWidth={2.6} />
            <View style={{ flex: 1 }}>
              <Text style={[styles.doneQuizTitle, { color: palette.textPrimary }]}>
                Comprehension complete · {quiz.score}/{quiz.total}
              </Text>
              <Text style={[styles.doneQuizSub, { color: palette.textSecondary }]}>
                Launch a new reading or listening-first article anytime.
              </Text>
            </View>
          </View>
        </TactileCard>
      ) : null}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  content: {
    padding: SPACING.lg,
    paddingBottom: SPACING.xxxl,
    gap: SPACING.lg,
  },
  header: { gap: 2 },
  eyebrow: {
    fontSize: 11.5,
    fontWeight: '800',
    letterSpacing: 0.8,
  },
  title: {
    fontSize: 28,
    fontWeight: '900',
    letterSpacing: -0.5,
  },
  launchRow: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  emptyTitle: {
    fontSize: 18,
    fontWeight: '900',
    marginBottom: 4,
  },
  emptySub: {
    fontSize: 14,
    lineHeight: 20,
    fontWeight: '600',
  },
  badgeRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.xs,
    marginBottom: SPACING.sm,
  },
  articleTitle: {
    fontSize: 22,
    fontWeight: '900',
    lineHeight: 28,
    letterSpacing: -0.3,
  },
  lockedTitle: {
    fontSize: 18,
    fontWeight: '900',
  },
  lockedSub: {
    fontSize: 14,
    textAlign: 'center',
    lineHeight: 20,
  },
  quizTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  quizStep: {
    fontSize: 12.5,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  quizQ: {
    fontSize: 16.5,
    fontWeight: '800',
    lineHeight: 23,
    marginTop: 4,
  },
  optRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
    borderWidth: 1.5,
    borderBottomWidth: 3.5,
    borderRadius: RADIUS.lg,
    padding: SPACING.md,
  },
  letterBox: {
    width: 30,
    height: 30,
    borderRadius: RADIUS.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  letterTxt: {
    fontSize: 13,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  optTxt: {
    flex: 1,
    fontSize: 14,
    fontWeight: '700',
    lineHeight: 19,
  },
  inlineFb: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
    marginTop: SPACING.md,
    borderRadius: RADIUS.md,
    borderWidth: 1.5,
    padding: SPACING.md,
  },
  inlineFbText: {
    flex: 1,
    fontSize: 13.5,
    lineHeight: 19,
    fontWeight: '600',
  },
  doneQuizTitle: {
    fontSize: 16,
    fontWeight: '900',
  },
  doneQuizSub: {
    fontSize: 13,
    fontWeight: '600',
  },
});
