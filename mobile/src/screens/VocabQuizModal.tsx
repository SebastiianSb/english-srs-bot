import { CheckCircle2, Trophy, XCircle } from 'lucide-react-native';
import React, { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AmbientGlow } from '../components/ui/AmbientGlow';
import {
  ConfettiBurst,
  PopScaleBadge,
  ShakeContainer,
  SlideUpEntrance,
} from '../components/ui/MotionEffects';
import {
  BadgePill,
  SessionTopBar,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { playSfx } from '../services/soundEffects';
import { MONO_FONT, RADIUS, SPACING, toSentenceCase } from '../theme/colors';

const LETTERS = ['A', 'B', 'C', 'D'];

export function VocabQuizModal() {
  const insets = useSafeAreaInsets();
  const { palette, state, runAction, busyAction, closeModal, startModule } = useApp();
  const [feedbackNote, setFeedbackNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [selectedOpt, setSelectedOpt] = useState<number | null>(null);
  const [shakeKey, setShakeKey] = useState(0);
  const [lastResult, setLastResult] = useState<{
    title: string;
    mode: string;
    score: number;
    total: number;
  } | null>(null);

  const quiz = state.vocab_quiz;
  const finished = !quiz || quiz.finished;

  const handleSelectOption = (optIdx: number) => {
    if (!quiz || feedbackNote || busyAction) return;
    triggerHaptic('light');
    playSfx('tap');
    setSelectedOpt(optIdx);
  };

  const handleConfirm = async () => {
    if (!quiz || selectedOpt === null || feedbackNote || busyAction) return;
    const prevSnapshot = {
      title: quiz.title,
      mode: quiz.mode,
      score: quiz.score,
      total: quiz.total,
      isLast: quiz.current_index + 1 >= quiz.total,
    };
    const res = await runAction({
      action: 'vquiz',
      quiz_id: quiz.quiz_id,
      q_idx: quiz.current_index,
      opt_idx: selectedOpt,
    });
    const note = res?.action_note ?? '';
    const isOk = note.includes('✅');
    if (prevSnapshot.isLast || !res?.vocab_quiz || res.vocab_quiz.finished) {
      setLastResult({
        title: prevSnapshot.title,
        mode: prevSnapshot.mode,
        score: prevSnapshot.score + (isOk ? 1 : 0),
        total: prevSnapshot.total,
      });
      playSfx('complete');
    } else {
      playSfx(isOk ? 'correct' : 'wrong');
    }
    if (!isOk) setShakeKey((k) => k + 1);
    triggerHaptic(isOk ? 'success' : 'error');
    setFeedbackNote({ ok: isOk, text: note || (isOk ? 'Correct!' : 'Check the explanation.') });
  };

  if (finished) {
    const resolved =
      quiz && quiz.total > 0
        ? { title: quiz.title, mode: quiz.mode, score: quiz.score, total: quiz.total }
        : lastResult;

    if (!resolved || resolved.total === 0) {
      return (
        <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top, paddingBottom: insets.bottom }]}>
          <SessionTopBar title="Quiz" barColor={palette.amber} palette={palette} onClose={closeModal} />
          <View style={styles.doneWrap}>
            <View style={[styles.trophyCircle, { backgroundColor: palette.amberSoft }]}>
              <Trophy size={42} color={palette.amber} strokeWidth={2.4} />
            </View>
            <Text style={[styles.doneTitle, { color: palette.textPrimary }]}>No Active Quiz</Text>
            <Text style={[styles.doneSub, { color: palette.textSecondary }]}>
              Start a quick contextual quiz anytime to test your recall.
            </Text>
            <View style={{ width: '100%', gap: SPACING.sm, marginTop: SPACING.xl }}>
              <TactileButton
                title="Start Quiz"
                variant="amber"
                fullWidth
                palette={palette}
                onPress={() => {
                  setFeedbackNote(null);
                  setSelectedOpt(null);
                  setLastResult(null);
                  void startModule('quiz');
                }}
              />
              <TactileButton
                title="Done"
                variant="secondary"
                fullWidth
                palette={palette}
                onPress={closeModal}
              />
            </View>
          </View>
        </View>
      );
    }

    const { score, total, title, mode } = resolved;
    const pct = total > 0 ? Math.round((score / total) * 100) : 0;
    return (
      <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top, paddingBottom: insets.bottom }]}>
        <SessionTopBar progress={1} progressLabel="Done" barColor={palette.amber} palette={palette} onClose={closeModal} />
        <ConfettiBurst triggerKey={`${score}-${total}`} />
        <View style={styles.doneWrap}>
          <PopScaleBadge triggerKey={`${score}-${total}`}>
            <View style={[styles.trophyCircle, { backgroundColor: palette.amberSoft }]}>
              <Trophy size={42} color={palette.amber} strokeWidth={2.4} />
            </View>
          </PopScaleBadge>
          <Text style={[styles.doneTitle, { color: palette.textPrimary }]}>
            {title || 'Quiz Complete'}
          </Text>
          <Text style={[styles.scoreBig, { color: pct >= 70 ? palette.emerald : palette.amber }]}>
            {score} / {total} ({pct}%)
          </Text>
          <Text style={[styles.doneSub, { color: palette.textSecondary }]}>
            Nice work! Your progress is saved and synced.
          </Text>
          <View style={{ width: '100%', gap: SPACING.sm, marginTop: SPACING.xl }}>
            <TactileButton
              title="Run Another Quiz"
              variant="amber"
              fullWidth
              palette={palette}
              onPress={() => {
                setFeedbackNote(null);
                setSelectedOpt(null);
                setLastResult(null);
                void startModule((mode as 'quiz' | 'mix' | 'weak') ?? 'quiz');
              }}
            />
            <TactileButton
              title="Done"
              variant="secondary"
              fullWidth
              palette={palette}
              onPress={() => {
                setFeedbackNote(null);
                setSelectedOpt(null);
                setLastResult(null);
                closeModal();
              }}
            />
          </View>
        </View>
      </View>
    );
  }

  return (
    <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top }]}>
      <AmbientGlow tintKey={quiz.mode || 'quiz'} palette={palette} />
      <SessionTopBar
        progress={quiz.current_index / Math.max(1, quiz.total)}
        progressLabel={`${quiz.current_index + 1}/${quiz.total}`}
        barColor={palette.amber}
        palette={palette}
        onClose={() => {
          setFeedbackNote(null);
          setSelectedOpt(null);
          closeModal();
        }}
      />

      <ScrollView contentContainerStyle={styles.content} showsVerticalScrollIndicator={false}>
        <View style={styles.metaRow}>
          <BadgePill label={toSentenceCase(quiz.title)} bg={palette.amberSoft} fg={palette.amberText} />
          {quiz.question_kind ? (
            <BadgePill label={toSentenceCase(quiz.question_kind)} bg={palette.surfaceMuted} fg={palette.textSecondary} />
          ) : null}
          <BadgePill label={`Score ${quiz.score}`} bg={palette.emeraldSoft} fg={palette.emeraldText} mono />
        </View>

        <TactileCard palette={palette}>
          <Text style={[styles.questionText, { color: palette.textPrimary }]}>{quiz.question}</Text>
        </TactileCard>

        <View style={{ gap: SPACING.sm }}>
          {quiz.options.map((opt, oi) => {
            const isPicked = selectedOpt === oi;
            return (
              <Pressable
                key={oi}
                disabled={Boolean(feedbackNote) || Boolean(busyAction)}
                onPress={() => handleSelectOption(oi)}
                style={[
                  styles.optCard,
                  {
                    backgroundColor: isPicked ? palette.cobaltSoft : palette.surface,
                    borderColor: isPicked ? palette.cobaltText : palette.border,
                    borderBottomColor: isPicked ? palette.cobaltLip : palette.borderLip,
                  },
                ]}
              >
                <View
                  style={[
                    styles.letterBadge,
                    { backgroundColor: isPicked ? palette.cobalt : palette.surfaceMuted },
                  ]}
                >
                  <Text
                    style={[
                      styles.letterText,
                      { color: isPicked ? palette.cyanOnSolid : palette.textPrimary },
                    ]}
                  >
                    {LETTERS[oi] ?? '?'}
                  </Text>
                </View>
                <Text style={[styles.optText, { color: palette.textPrimary }]}>{opt}</Text>
                {isPicked ? (
                  <CheckCircle2 size={18} color={palette.cobaltText} strokeWidth={2.6} />
                ) : null}
              </Pressable>
            );
          })}
        </View>

        {!feedbackNote ? (
          <TactileButton
            title="Confirm answer"
            variant="primary"
            fullWidth
            disabled={selectedOpt === null}
            loading={busyAction === 'action:vquiz'}
            palette={palette}
            style={{ marginTop: SPACING.sm }}
            onPress={() => void handleConfirm()}
          />
        ) : null}
      </ScrollView>

      {feedbackNote ? (
        <SlideUpEntrance triggerKey={`${quiz.current_index}-${feedbackNote.ok}`}>
        <ShakeContainer triggerKey={feedbackNote.ok ? 0 : shakeKey}>
        <View
          style={[
            styles.feedbackSheet,
            {
              backgroundColor: feedbackNote.ok ? palette.emeraldSoft : palette.coralSoft,
              borderTopColor: feedbackNote.ok ? palette.emerald : palette.coral,
              paddingBottom: Math.max(SPACING.lg, insets.bottom + 8),
            },
          ]}
        >
          <View style={styles.fbHeader}>
            {feedbackNote.ok ? (
              <CheckCircle2 size={24} color={palette.emerald} strokeWidth={2.6} />
            ) : (
              <XCircle size={24} color={palette.coral} strokeWidth={2.6} />
            )}
            <Text
              style={[
                styles.fbTitle,
                { color: feedbackNote.ok ? palette.emeraldText : palette.coralText },
              ]}
            >
              {feedbackNote.ok ? 'Correct!' : 'Not quite'}
            </Text>
          </View>
          <Text style={[styles.fbBody, { color: palette.textPrimary }]}>
            {feedbackNote.text.replace(/^[✅❌]\s*(Correct!|Incorrect)/i, '').trim() || feedbackNote.text}
          </Text>
          <TactileButton
            title="Next Question"
            variant={feedbackNote.ok ? 'success' : 'coral'}
            fullWidth
            palette={palette}
            style={{ marginTop: SPACING.md }}
            onPress={() => {
              playSfx('step_next');
              setFeedbackNote(null);
              setSelectedOpt(null);
            }}
          />
        </View>
        </ShakeContainer>
        </SlideUpEntrance>
      ) : null}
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
  metaRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.xs,
  },
  questionText: {
    fontSize: 19,
    fontWeight: '800',
    lineHeight: 27,
  },
  optCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
    borderRadius: RADIUS.lg,
    borderWidth: 1.5,
    borderBottomWidth: 4,
    padding: SPACING.md,
  },
  letterBadge: {
    width: 34,
    height: 34,
    borderRadius: RADIUS.md,
    alignItems: 'center',
    justifyContent: 'center',
  },
  letterText: {
    fontSize: 14,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  optText: {
    flex: 1,
    fontSize: 15,
    fontWeight: '700',
    lineHeight: 21,
  },
  feedbackSheet: {
    borderTopWidth: 3,
    padding: SPACING.lg,
  },
  fbHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginBottom: 6,
  },
  fbTitle: {
    fontSize: 18,
    fontWeight: '900',
  },
  fbBody: {
    fontSize: 14.5,
    lineHeight: 20,
    fontWeight: '600',
  },
  doneWrap: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: SPACING.xxl,
    gap: SPACING.sm,
  },
  trophyCircle: {
    width: 84,
    height: 84,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: SPACING.sm,
  },
  doneTitle: {
    fontSize: 23,
    fontWeight: '900',
    textAlign: 'center',
  },
  scoreBig: {
    fontSize: 34,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  doneSub: {
    fontSize: 14,
    textAlign: 'center',
    lineHeight: 20,
  },
});
