import { RotateCw, Trophy } from 'lucide-react-native';
import React, { useEffect, useRef, useState } from 'react';
import {
  Animated,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AudioPlayChip } from '../components/audio/AudioPlayerControls';
import { ConfettiBurst, PopScaleBadge } from '../components/ui/MotionEffects';
import {
  BadgePill,
  RegisterBadge,
  SessionTopBar,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { playSfx } from '../services/soundEffects';
import { MONO_FONT, RADIUS, SPACING } from '../theme/colors';

export function FlashcardsModal() {
  const insets = useSafeAreaInsets();
  const { palette, state, runAction, busyAction, closeModal } = useApp();
  const [flipped, setFlipped] = useState(false);
  const flipAnim = useRef(new Animated.Value(0)).current;

  const session = state.flash_session;
  const card = session?.card ?? null;
  const idx = session?.current_index ?? 0;
  const total = session?.total ?? 0;
  const finished = !session || session.finished || !card;

  useEffect(() => {
    setFlipped(false);
    flipAnim.setValue(0);
  }, [idx, session?.session_id, flipAnim]);

  const toggleFlip = () => {
    triggerHaptic('light');
    playSfx('flip');
    const next = !flipped;
    setFlipped(next);
    Animated.spring(flipAnim, {
      toValue: next ? 1 : 0,
      friction: 8,
      tension: 65,
      useNativeDriver: true,
    }).start();
  };

  const frontRotate = flipAnim.interpolate({
    inputRange: [0, 1],
    outputRange: ['0deg', '180deg'],
  });
  const backRotate = flipAnim.interpolate({
    inputRange: [0, 1],
    outputRange: ['180deg', '360deg'],
  });

  const rate = async (rating: 1 | 2 | 3 | 4) => {
    if (!session || busyAction) return;
    const isLast = idx + 1 >= total;
    triggerHaptic(rating === 1 ? 'error' : rating >= 3 ? 'success' : 'medium');
    playSfx(isLast ? 'complete' : rating === 1 ? 'wrong' : 'correct');
    await runAction({
      action: 'flash_rate',
      session_id: session.session_id,
      card_idx: idx,
      rating,
    });
  };

  if (finished) {
    const results = session?.results ?? [];
    return (
      <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top, paddingBottom: insets.bottom }]}>
        <SessionTopBar progress={1} progressLabel="Done" palette={palette} onClose={closeModal} />
        <ConfettiBurst triggerKey={results.length > 0} />
        <ScrollView contentContainerStyle={styles.doneContent}>
          <PopScaleBadge triggerKey={results.length}>
            <View style={[styles.trophyCircle, { backgroundColor: palette.amberSoft }]}>
              <Trophy size={42} color={palette.amber} strokeWidth={2.4} />
            </View>
          </PopScaleBadge>
          <Text style={[styles.doneTitle, { color: palette.textPrimary }]}>Flash Sprint Complete!</Text>
          <Text style={[styles.doneSub, { color: palette.textSecondary }]}>
            You reviewed {results.length} FSRS card{results.length === 1 ? '' : 's'}.
          </Text>

          <View style={{ width: '100%', gap: SPACING.sm, marginTop: SPACING.md }}>
            {results.map((r) => (
              <TactileCard key={`${r.card_index}-${r.term}`} palette={palette} padding={SPACING.md}>
                <View style={styles.resultRow}>
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.resTerm, { color: palette.textPrimary }]}>{r.term}</Text>
                    <Text style={[styles.resMeta, { color: palette.textMuted }]}>
                      {r.old_interval}d → {r.new_interval}d
                    </Text>
                  </View>
                  <BadgePill
                    label={`${r.emoji} ${r.label}`}
                    bg={
                      r.rating === 1
                        ? palette.coralSoft
                        : r.rating === 2
                          ? palette.amberSoft
                          : r.rating === 4
                            ? palette.skySoft
                            : palette.emeraldSoft
                    }
                    fg={
                      r.rating === 1
                        ? palette.coralText
                        : r.rating === 2
                          ? palette.amberText
                          : r.rating === 4
                            ? palette.skyText
                            : palette.emeraldText
                    }
                  />
                </View>
              </TactileCard>
            ))}
          </View>

          <View style={{ width: '100%', gap: SPACING.sm, marginTop: SPACING.xl }}>
            <TactileButton
              title="Start Another 5 Cards"
              variant="amber"
              fullWidth
              loading={busyAction === 'action:flash_start'}
              palette={palette}
              onPress={() => void runAction({ action: 'flash_start', force: true, limit: 5 })}
            />
            <TactileButton
              title="Back"
              variant="secondary"
              fullWidth
              palette={palette}
              onPress={closeModal}
            />
          </View>
        </ScrollView>
      </View>
    );
  }

  return (
    <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top, paddingBottom: Math.max(SPACING.lg, insets.bottom + 8) }]}>
      <SessionTopBar
        progress={idx / Math.max(1, total)}
        progressLabel={`${idx + 1}/${total}`}
        barColor={palette.amber}
        palette={palette}
        onClose={closeModal}
      />

      <View style={styles.stage}>
        <Pressable onPress={toggleFlip} style={styles.cardSlot}>
          {/* Front Face */}
          <Animated.View
            style={[
              styles.face,
              {
                backgroundColor: palette.surface,
                borderColor: palette.border,
                borderBottomColor: palette.borderLip,
                transform: [{ perspective: 1200 }, { rotateY: frontRotate }],
              },
            ]}
          >
            <View style={styles.faceTop}>
              <BadgePill
                label={card.type || 'expression'}
                bg={palette.amberSoft}
                fg={palette.amberText}
              />
              {card.is_leech ? (
                <BadgePill label="Leech" bg={palette.coralSoft} fg={palette.coralText} />
              ) : (
                <BadgePill label={`${card.interval_days}d`} bg={palette.surfaceMuted} fg={palette.textSecondary} mono />
              )}
            </View>

            <View style={styles.frontCenter}>
              <Text style={[styles.termTitle, { color: palette.textPrimary }]}>{card.term}</Text>
              {card.pronunciation ? (
                <Text style={[styles.ipa, { color: palette.cobaltText }]}>{card.pronunciation}</Text>
              ) : null}
              {card.syllable_guide ? (
                <Text style={[styles.syllable, { color: palette.textMuted }]}>{card.syllable_guide}</Text>
              ) : null}
              <View style={{ marginTop: SPACING.md }}>
                <AudioPlayChip
                  label="Pronounce"
                  kind="term"
                  term={card.term}
                  palette={palette}
                />
              </View>
            </View>

            <View style={styles.tapHintRow}>
              <RotateCw size={15} color={palette.textMuted} strokeWidth={2.4} />
              <Text style={[styles.tapHint, { color: palette.textMuted }]}>Tap card to flip</Text>
            </View>
          </Animated.View>

          {/* Back Face */}
          <Animated.View
            style={[
              styles.face,
              {
                backgroundColor: palette.surface,
                borderColor: palette.cobalt,
                borderBottomColor: palette.cobaltLip,
                transform: [{ perspective: 1200 }, { rotateY: backRotate }],
              },
            ]}
          >
            <ScrollView
              showsVerticalScrollIndicator={false}
              contentContainerStyle={{ gap: SPACING.sm, paddingBottom: 8 }}
            >
              <View style={styles.faceTop}>
                <Text style={[styles.backTerm, { color: palette.cobaltText }]}>{card.term}</Text>
                <RegisterBadge text={card.social_register} palette={palette} />
              </View>

              <View style={[styles.meaningBox, { backgroundColor: palette.cobaltSoft, borderColor: palette.cobalt }]}>
                <Text style={[styles.miniLabel, { color: palette.cobaltText }]}>MEANING</Text>
                <Text style={[styles.meaningText, { color: palette.textPrimary }]}>{card.meaning || '—'}</Text>
              </View>

              {card.definition ? (
                <Text style={[styles.defText, { color: palette.textSecondary }]}>{card.definition}</Text>
              ) : null}

              {card.collocations ? (
                <View style={styles.infoBlock}>
                  <Text style={[styles.miniLabel, { color: palette.textMuted }]}>COLLOCATIONS</Text>
                  <Text style={[styles.infoText, { color: palette.textPrimary }]}>{card.collocations}</Text>
                </View>
              ) : null}

              {card.examples.slice(0, 2).map((ex, ei) => (
                <View
                  key={ei}
                  style={[styles.exampleBox, { backgroundColor: palette.surfaceElevated, borderLeftColor: palette.emerald }]}
                >
                  <Text style={[styles.exForm, { color: palette.emeraldText }]}>{ex.form}</Text>
                  <Text style={[styles.exSent, { color: palette.textPrimary }]}>{ex.sentence}</Text>
                </View>
              ))}

              <View style={{ marginTop: 4 }}>
                <AudioPlayChip label="Pronounce" kind="term" term={card.term} palette={palette} />
              </View>
            </ScrollView>
          </Animated.View>
        </Pressable>
      </View>

      {/* Bottom 4 FSRS Rating Controls */}
      <View style={styles.footer}>
        {!flipped ? (
          <TactileButton
            title="Show Answer"
            variant="primary"
            fullWidth
            palette={palette}
            onPress={toggleFlip}
          />
        ) : (
          <View style={styles.ratingGrid}>
            <TactileButton
              title="Again"
              variant="coral"
              compact
              style={styles.rateBtn}
              palette={palette}
              onPress={() => void rate(1)}
            />
            <TactileButton
              title="Hard"
              variant="amber"
              compact
              style={styles.rateBtn}
              palette={palette}
              onPress={() => void rate(2)}
            />
            <TactileButton
              title="Good"
              variant="success"
              compact
              style={styles.rateBtn}
              palette={palette}
              onPress={() => void rate(3)}
            />
            <TactileButton
              title="Easy"
              variant="sky"
              compact
              style={styles.rateBtn}
              palette={palette}
              onPress={() => void rate(4)}
            />
          </View>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  stage: {
    flex: 1,
    padding: SPACING.lg,
    justifyContent: 'center',
  },
  cardSlot: {
    flex: 1,
    maxHeight: 480,
    position: 'relative',
  },
  face: {
    position: 'absolute',
    inset: 0,
    borderRadius: RADIUS.xl,
    borderWidth: 2,
    borderBottomWidth: 5,
    padding: SPACING.xl,
    backfaceVisibility: 'hidden',
    justifyContent: 'space-between',
  },
  faceTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  frontCenter: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: SPACING.xl,
    gap: 8,
  },
  termTitle: {
    fontSize: 32,
    fontWeight: '900',
    textAlign: 'center',
    letterSpacing: -0.5,
  },
  ipa: {
    fontSize: 16,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
  syllable: {
    fontSize: 13.5,
    fontWeight: '700',
  },
  tapHintRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  tapHint: {
    fontSize: 12.5,
    fontWeight: '700',
  },
  backTerm: {
    fontSize: 18,
    fontWeight: '900',
  },
  meaningBox: {
    borderRadius: RADIUS.md,
    borderWidth: 1.5,
    padding: SPACING.md,
  },
  miniLabel: {
    fontSize: 10.5,
    fontWeight: '800',
    letterSpacing: 0.6,
    marginBottom: 3,
  },
  meaningText: {
    fontSize: 17,
    fontWeight: '800',
    lineHeight: 23,
  },
  defText: {
    fontSize: 14,
    lineHeight: 20,
    fontWeight: '600',
  },
  infoBlock: {
    marginTop: 2,
  },
  infoText: {
    fontSize: 13.5,
    fontWeight: '600',
    lineHeight: 19,
  },
  exampleBox: {
    borderRadius: RADIUS.md,
    borderLeftWidth: 3.5,
    padding: SPACING.sm,
    gap: 2,
  },
  exForm: {
    fontSize: 11,
    fontWeight: '800',
  },
  exSent: {
    fontSize: 13.5,
    lineHeight: 19,
    fontStyle: 'italic',
  },
  footer: {
    paddingHorizontal: SPACING.lg,
    paddingTop: SPACING.sm,
  },
  ratingGrid: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  rateBtn: {
    flex: 1,
  },
  doneContent: {
    padding: SPACING.xl,
    alignItems: 'center',
  },
  trophyCircle: {
    width: 84,
    height: 84,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: SPACING.md,
  },
  doneTitle: {
    fontSize: 25,
    fontWeight: '900',
  },
  doneSub: {
    fontSize: 14.5,
    fontWeight: '600',
    marginTop: 4,
  },
  resultRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  resTerm: {
    fontSize: 15.5,
    fontWeight: '800',
  },
  resMeta: {
    fontSize: 12,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
});
