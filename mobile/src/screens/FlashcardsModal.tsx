import { RotateCw, Trophy } from 'lucide-react-native';
import React, { useEffect, useRef, useState } from 'react';
import {
  Animated,
  Easing,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AudioPlayChip } from '../components/audio/AudioPlayerControls';
import { AmbientGlow } from '../components/ui/AmbientGlow';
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
import { MONO_FONT, Palette, RADIUS, SPACING, toSentenceCase } from '../theme/colors';

/**
 * Parses lightweight inline Telegram HTML tags (<b>, <u>, <i>) inside flashcard
 * example sentences into native highlighted spans — never leaking raw tags.
 */
function RichExampleText({
  text,
  palette,
}: {
  text: string;
  palette: Palette;
}) {
  const normalized = String(text || '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");

  const tokenRe = /(<b>\s*<u>[\s\S]*?<\/u>\s*<\/b>|<u>\s*<b>[\s\S]*?<\/b>\s*<\/u>|<b>[\s\S]*?<\/b>|<u>[\s\S]*?<\/u>|<i>[\s\S]*?<\/i>)/gi;
  const parts = normalized.split(tokenRe).filter(Boolean);

  return (
    <Text style={[styles.exSent, { color: palette.textPrimary }]}>
      {parts.map((part, idx) => {
        const isBoldUnder = /^<(?:b>\s*<u|u>\s*<b)>/i.test(part);
        const isBold = /^<b>/i.test(part) || isBoldUnder;
        const isUnder = /^<u>/i.test(part) || isBoldUnder;
        const clean = part.replace(/<\/?[a-z][^>]*>/gi, '');
        if (!clean) return null;
        if (isBold || isUnder) {
          return (
            <Text
              key={idx}
              style={{
                fontWeight: '900',
                fontStyle: 'normal',
                color: palette.emeraldText,
              }}
            >
              {clean}
            </Text>
          );
        }
        return <Text key={idx}>{clean}</Text>;
      })}
    </Text>
  );
}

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
    // Smooth non-overshooting 2D flip (scaleX) — zero 3D tilt/flicker on iOS & Android
    Animated.timing(flipAnim, {
      toValue: next ? 1 : 0,
      duration: 280,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: true,
    }).start();
  };

  const frontScaleX = flipAnim.interpolate({
    inputRange: [0, 0.5, 1],
    outputRange: [1, 0.02, 0.02],
  });
  const backScaleX = flipAnim.interpolate({
    inputRange: [0, 0.5, 1],
    outputRange: [0.02, 0.02, 1],
  });
  const frontOpacity = flipAnim.interpolate({
    inputRange: [0, 0.48, 0.5, 1],
    outputRange: [1, 1, 0, 0],
  });
  const backOpacity = flipAnim.interpolate({
    inputRange: [0, 0.5, 0.52, 1],
    outputRange: [0, 0, 1, 1],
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

          <View style={{ width: '100%', marginTop: SPACING.xl }}>
            <TactileButton
              title="Done"
              variant="primary"
              fullWidth
              palette={palette}
              onPress={closeModal}
            />
          </View>
        </ScrollView>
      </View>
    );
  }

  const collocationItems = (card.collocations || '')
    .split(/[,;•]+/)
    .map((s) => s.trim())
    .filter(Boolean);

  const normalizedExamples = (Array.isArray(card.examples) ? card.examples : [])
    .slice(0, 2)
    .map((ex: unknown) => {
      if (typeof ex === 'string') return { form: 'Example', sentence: ex };
      if (ex && typeof ex === 'object') {
        const rec = ex as { form?: string; sentence?: string; example?: string };
        return {
          form: rec.form || 'Example',
          sentence: rec.sentence || rec.example || '',
        };
      }
      return { form: '', sentence: '' };
    })
    .filter((e) => e.sentence.trim().length > 0);
  const contextText = card.context || card.primary_context || '';

  return (
    <View
      style={[
        styles.root,
        {
          backgroundColor: palette.background,
          paddingTop: insets.top,
          paddingBottom: Math.max(SPACING.md, insets.bottom + 8),
        },
      ]}
    >
      <AmbientGlow tintKey="flash" palette={palette} />
      <SessionTopBar
        progress={idx / Math.max(1, total)}
        progressLabel={`${idx + 1}/${total}`}
        barColor={palette.amber}
        palette={palette}
        onClose={closeModal}
      />

      <View style={styles.stage}>
        <View style={styles.cardSlot}>
          {/* Subtle physical deck stack peeking underneath */}
          {idx + 1 < total ? (
            <View
              pointerEvents="none"
              style={[
                styles.deckGhost,
                {
                  backgroundColor: palette.surfaceElevated,
                  borderColor: palette.border,
                },
              ]}
            />
          ) : null}

          {/* Front Face */}
          <Animated.View
            pointerEvents={flipped ? 'none' : 'auto'}
            style={[
              styles.face,
              {
                backgroundColor: palette.surface,
                borderColor: palette.border,
                borderBottomColor: palette.borderLip,
                opacity: frontOpacity,
                zIndex: flipped ? 1 : 2,
                transform: [{ scaleX: frontScaleX }],
              },
            ]}
          >
            <Pressable onPress={toggleFlip} style={styles.frontFill}>
              <View style={styles.faceTop}>
                <BadgePill
                  label={toSentenceCase(card.type || 'expression')}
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
                <Text style={[styles.termTitle, { color: palette.textPrimary }]}>{toSentenceCase(card.term)}</Text>
                {card.pronunciation ? (
                  <View style={[styles.ipaPill, { backgroundColor: palette.cobaltSoft }]}>
                    <Text style={[styles.ipa, { color: palette.cobaltText }]}>{card.pronunciation}</Text>
                  </View>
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
                <RotateCw size={14} color={palette.textMuted} strokeWidth={2.5} />
                <Text style={[styles.tapHint, { color: palette.textMuted }]}>Tap card to reveal meaning</Text>
              </View>
            </Pressable>
          </Animated.View>

          {/* Back Face — keep overflow: 'hidden' off the rotating Animated.View to avoid Fabric flip clipping */}
          <Animated.View
            pointerEvents={flipped ? 'auto' : 'none'}
            style={[
              styles.face,
              {
                backgroundColor: palette.surface,
                borderColor: palette.border,
                borderBottomColor: palette.cobalt,
                borderBottomWidth: 5,
                padding: 0,
                opacity: backOpacity,
                zIndex: flipped ? 2 : 1,
                transform: [{ scaleX: backScaleX }],
              },
            ]}
          >
            <View style={styles.backInner}>
            {/* Clean Back Header (tap to flip back) */}
            <Pressable
              onPress={toggleFlip}
              style={[styles.backHeader, { borderBottomColor: palette.border, backgroundColor: palette.surfaceElevated }]}
            >
              <View style={{ flex: 1, gap: 4 }}>
                <View style={styles.backTitleRow}>
                  <Text numberOfLines={2} style={[styles.backTerm, { color: palette.textPrimary }]}>
                    {toSentenceCase(card.term)}
                  </Text>
                </View>
                <View style={styles.backMetaRow}>
                  {card.type ? (
                    <BadgePill label={toSentenceCase(card.type)} bg={palette.amberSoft} fg={palette.amberText} />
                  ) : null}
                  {card.pronunciation ? (
                    <Text style={[styles.backIpa, { color: palette.cobaltText }]}>{card.pronunciation}</Text>
                  ) : null}
                  <RegisterBadge text={card.social_register} palette={palette} />
                </View>
              </View>
              <View style={[styles.flipCircle, { backgroundColor: palette.surface, borderColor: palette.border }]}>
                <RotateCw size={15} color={palette.textSecondary} strokeWidth={2.5} />
              </View>
            </Pressable>

            {/* Scrollable Body — zero clipping, effortless scroll */}
            <ScrollView
              showsVerticalScrollIndicator={false}
              contentContainerStyle={styles.backScroll}
            >
              {/* Spanish Meaning Strip */}
              <View style={[styles.meaningStrip, { backgroundColor: palette.cobaltSoft, borderLeftColor: palette.cobalt }]}>
                <Text style={[styles.miniLabel, { color: palette.cobaltText }]}>Spanish meaning</Text>
                <Text style={[styles.meaningText, { color: palette.textPrimary }]}>{card.meaning || '—'}</Text>
              </View>

              {/* English Definition */}
              {card.definition ? (
                <View style={styles.infoBlock}>
                  <Text style={[styles.miniLabel, { color: palette.textMuted }]}>Definition</Text>
                  <Text style={[styles.defText, { color: palette.textSecondary }]}>
                    {card.definition}
                  </Text>
                </View>
              ) : null}

              {/* Context Slot (uniform across all cards) */}
              {contextText ? (
                <View style={styles.infoBlock}>
                  <Text style={[styles.miniLabel, { color: palette.textMuted }]}>Context</Text>
                  <Text style={[styles.defText, { color: palette.textSecondary }]}>{contextText}</Text>
                </View>
              ) : null}

              {/* Collocations as clean chips */}
              {collocationItems.length > 0 ? (
                <View style={styles.infoBlock}>
                  <Text style={[styles.miniLabel, { color: palette.textMuted }]}>Collocations</Text>
                  <View style={styles.collocWrap}>
                    {collocationItems.map((col, ci) => (
                      <View
                        key={ci}
                        style={[
                          styles.collocChip,
                          { backgroundColor: palette.surfaceElevated, borderColor: palette.border },
                        ]}
                      >
                        <Text style={[styles.collocText, { color: palette.textPrimary }]}>{col}</Text>
                      </View>
                    ))}
                  </View>
                </View>
              ) : null}

              {/* Examples with rich HTML tag parsing & crisp pill tags */}
              {normalizedExamples.length > 0 ? (
                <View style={styles.infoBlock}>
                  <Text style={[styles.miniLabel, { color: palette.textMuted }]}>Examples</Text>
                  <View style={{ gap: SPACING.sm }}>
                    {normalizedExamples.map((ex, ei) => (
                      <View
                        key={ei}
                        style={[
                          styles.exampleBox,
                          { backgroundColor: palette.surfaceElevated, borderColor: palette.border },
                        ]}
                      >
                        {ex.form ? (
                          <View style={[styles.exBadge, { backgroundColor: palette.emeraldSoft }]}>
                            <Text style={[styles.exForm, { color: palette.emeraldText }]}>{ex.form}</Text>
                          </View>
                        ) : null}
                        <RichExampleText text={ex.sentence} palette={palette} />
                      </View>
                    ))}
                  </View>
                </View>
              ) : null}

              <View style={{ paddingTop: 2, alignSelf: 'flex-start' }}>
                <AudioPlayChip label="Pronounce" kind="term" term={card.term} palette={palette} />
              </View>
            </ScrollView>
            </View>
          </Animated.View>
        </View>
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
          <View style={styles.ratingWrap}>
            <Text style={[styles.ratePrompt, { color: palette.textMuted }]}>
              How well did you recall this?
            </Text>
            <View style={styles.ratingGrid}>
              {(
                [
                  {
                    rating: 1 as const,
                    label: 'Again',
                    sub: '<1d',
                    bg: palette.coral,
                    lip: palette.coralLip,
                    fg: '#FFFFFF',
                    subFg: 'rgba(255,255,255,0.88)',
                  },
                  {
                    rating: 2 as const,
                    label: 'Hard',
                    sub: 'Soon',
                    bg: palette.amber,
                    lip: palette.amberLip,
                    fg: palette.isDark ? '#071226' : '#0A0E27',
                    subFg: palette.isDark ? 'rgba(7,18,38,0.78)' : 'rgba(10,14,39,0.76)',
                  },
                  {
                    rating: 3 as const,
                    label: 'Good',
                    sub: 'Normal',
                    bg: palette.emerald,
                    lip: palette.emeraldLip,
                    fg: palette.cyanOnSolid,
                    subFg: palette.isDark ? 'rgba(7,18,38,0.78)' : 'rgba(255,255,255,0.88)',
                  },
                  {
                    rating: 4 as const,
                    label: 'Easy',
                    sub: 'Later',
                    bg: palette.sky,
                    lip: palette.skyLip,
                    fg: palette.cyanOnSolid,
                    subFg: palette.isDark ? 'rgba(7,18,38,0.78)' : 'rgba(255,255,255,0.88)',
                  },
                ]
              ).map((btn) => (
                <Pressable
                  key={btn.rating}
                  disabled={Boolean(busyAction)}
                  accessibilityRole="button"
                  accessibilityLabel={`Rate ${btn.label}`}
                  onPress={() => void rate(btn.rating)}
                  style={[
                    styles.ratePill,
                    {
                      backgroundColor: btn.bg,
                      borderBottomColor: btn.lip,
                      opacity: busyAction ? 0.55 : 1,
                    },
                  ]}
                >
                  <Text style={[styles.rateLabel, { color: btn.fg }]}>{btn.label}</Text>
                  <Text style={[styles.rateSub, { color: btn.subFg }]}>{btn.sub}</Text>
                </Pressable>
              ))}
            </View>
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
    paddingHorizontal: SPACING.lg,
    paddingVertical: SPACING.md,
    justifyContent: 'center',
  },
  cardSlot: {
    flex: 1,
    maxHeight: 580,
    marginBottom: 10,
    position: 'relative',
  },
  deckGhost: {
    position: 'absolute',
    top: 12,
    left: 14,
    right: 14,
    bottom: -7,
    zIndex: 0,
    borderRadius: RADIUS.xl,
    borderWidth: 1.5,
    opacity: 0.5,
  },
  backInner: {
    flex: 1,
    borderRadius: RADIUS.xl - 2,
    overflow: 'hidden',
  },
  face: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    borderRadius: RADIUS.xl,
    borderWidth: 1.5,
    borderBottomWidth: 5,
    padding: SPACING.lg,
    backfaceVisibility: 'hidden',
  },
  frontFill: {
    flex: 1,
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
    gap: 12,
  },
  termTitle: {
    fontSize: 36,
    fontWeight: '900',
    textAlign: 'center',
    letterSpacing: -0.6,
  },
  ipaPill: {
    borderRadius: RADIUS.pill,
    paddingHorizontal: 14,
    paddingVertical: 5,
  },
  ipa: {
    fontSize: 15.5,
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
  backHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
    paddingHorizontal: SPACING.lg,
    paddingVertical: SPACING.md,
    borderBottomWidth: 1.5,
  },
  backTitleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  backTerm: {
    fontSize: 22,
    fontWeight: '900',
    letterSpacing: -0.4,
  },
  backMetaRow: {
    flexDirection: 'row',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: 7,
  },
  backIpa: {
    fontSize: 12.5,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
  flipCircle: {
    width: 34,
    height: 34,
    borderRadius: RADIUS.pill,
    borderWidth: 1.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
  backScroll: {
    padding: SPACING.lg,
    gap: SPACING.md,
    paddingBottom: SPACING.xl,
  },
  meaningStrip: {
    borderRadius: RADIUS.md,
    borderLeftWidth: 4.5,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.sm + 4,
    gap: 3,
  },
  miniLabel: {
    fontSize: 10.5,
    fontWeight: '900',
    letterSpacing: 0.7,
    marginBottom: 4,
  },
  meaningText: {
    fontSize: 17.5,
    fontWeight: '800',
    lineHeight: 23.5,
  },
  defText: {
    fontSize: 14.5,
    lineHeight: 21,
    fontWeight: '600',
  },
  infoBlock: {
    gap: 2,
  },
  collocWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
  },
  collocChip: {
    borderWidth: 1,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  collocText: {
    fontSize: 12.5,
    fontWeight: '700',
  },
  exampleBox: {
    borderRadius: RADIUS.md,
    borderWidth: 1,
    padding: SPACING.sm + 4,
    gap: 6,
  },
  exBadge: {
    alignSelf: 'flex-start',
    borderRadius: RADIUS.pill,
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
  exForm: {
    fontSize: 10.5,
    fontWeight: '900',
    letterSpacing: 0.3,
  },
  exSent: {
    fontSize: 14,
    lineHeight: 20.5,
    fontStyle: 'italic',
  },
  footer: {
    paddingHorizontal: SPACING.lg,
    paddingTop: SPACING.xs,
  },
  ratingWrap: {
    gap: 7,
  },
  ratePrompt: {
    textAlign: 'center',
    fontSize: 11.5,
    fontWeight: '700',
  },
  ratingGrid: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  ratePill: {
    flex: 1,
    borderRadius: RADIUS.lg,
    borderBottomWidth: 3.5,
    paddingVertical: 10,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 1,
  },
  rateLabel: {
    color: '#FFFFFF',
    fontSize: 13.5,
    fontWeight: '900',
  },
  rateSub: {
    color: 'rgba(255,255,255,0.85)',
    fontSize: 10.5,
    fontWeight: '700',
    fontFamily: MONO_FONT,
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
