import { CheckCircle2, Trophy, XCircle } from 'lucide-react-native';
import React, { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import {
  BadgePill,
  SessionTopBar,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { MONO_FONT, RADIUS, SPACING } from '../theme/colors';

const LETTERS = ['A', 'B', 'C', 'D'];

export function VocabQuizModal() {
  const insets = useSafeAreaInsets();
  const { palette, state, runAction, busyAction, closeModal, startModule } = useApp();
  const [feedbackNote, setFeedbackNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [selectedOpt, setSelectedOpt] = useState<number | null>(null);

  const quiz = state.vocab_quiz;
  const finished = !quiz || quiz.finished;

  const handlePick = async (optIdx: number) => {
    if (!quiz || selectedOpt !== null || busyAction) return;
    setSelectedOpt(optIdx);
    const res = await runAction({
      action: 'vquiz',
      quiz_id: quiz.quiz_id,
      q_idx: quiz.current_index,
      opt_idx: optIdx,
    });
    const note = res?.action_note ?? '';
    const isOk = note.includes('✅');
    triggerHaptic(isOk ? 'success' : 'error');
    setFeedbackNote({ ok: isOk, text: note || (isOk ? 'Correct!' : 'Check the explanation.') });
  };

  if (finished) {
    const score = quiz?.score ?? 0;
    const total = quiz?.total ?? 0;
    const pct = total > 0 ? Math.round((score / total) * 100) : 0;
    return (
      <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top, paddingBottom: insets.bottom }]}>
        <SessionTopBar progress={1} progressLabel="Done" barColor={palette.amber} palette={palette} onClose={closeModal} />
        <View style={styles.doneWrap}>
          <View style={[styles.trophyCircle, { backgroundColor: palette.amberSoft }]}>
            <Trophy size={42} color={palette.amber} strokeWidth={2.4} />
          </View>
          <Text style={[styles.doneTitle, { color: palette.textPrimary }]}>
            {quiz?.title ?? 'Quiz Complete'}
          </Text>
          <Text style={[styles.scoreBig, { color: palette.emerald }]}>
            {score} / {total} ({pct}%)
          </Text>
          <Text style={[styles.doneSub, { color: palette.textSecondary }]}>
            FSRS recognition logs synced safely (1-day quiz cap applied).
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
                void startModule((quiz?.mode as 'quiz' | 'mix' | 'weak') ?? 'quiz');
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
          <BadgePill label={quiz.title} bg={palette.amberSoft} fg={palette.amberText} />
          {quiz.question_kind ? (
            <BadgePill label={quiz.question_kind} bg={palette.surfaceMuted} fg={palette.textSecondary} />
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
                disabled={selectedOpt !== null || Boolean(busyAction)}
                onPress={() => void handlePick(oi)}
                style={[
                  styles.optCard,
                  {
                    backgroundColor: isPicked ? palette.cobaltSoft : palette.surface,
                    borderColor: isPicked ? palette.cobalt : palette.border,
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
                      { color: isPicked ? '#FFFFFF' : palette.textPrimary },
                    ]}
                  >
                    {LETTERS[oi] ?? '?'}
                  </Text>
                </View>
                <Text style={[styles.optText, { color: palette.textPrimary }]}>{opt}</Text>
              </Pressable>
            );
          })}
        </View>
      </ScrollView>

      {feedbackNote ? (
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
              setFeedbackNote(null);
              setSelectedOpt(null);
            }}
          />
        </View>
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
