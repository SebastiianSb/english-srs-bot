import { ScrollView, StyleSheet, Text, View } from 'react-native';
import React from 'react';
import { AmbientGlow } from '../components/ui/AmbientGlow';
import {
  BadgePill,
  CategoryTile,
  TactileCard,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { MODULE_CATEGORIES, PRACTICE_MODULES } from '../data/modules';
import { RADIUS, SPACING, getCategoryTone, toSentenceCase } from '../theme/colors';

export function ModulesScreen() {
  const { palette, state, openModal } = useApp();

  return (
    <View style={{ flex: 1, backgroundColor: palette.background }}>
      <AmbientGlow tintKey="modules" palette={palette} />
      <ScrollView
        style={{ flex: 1 }}
        contentContainerStyle={styles.content}
        showsVerticalScrollIndicator={false}
      >
      <View style={styles.header}>
        <Text style={[styles.eyebrow, { color: palette.textMuted }]}>All 20 modes</Text>
        <Text style={[styles.title, { color: palette.textPrimary }]}>Practice modules</Text>
        <Text style={[styles.subtitle, { color: palette.textSecondary }]}>
          Open any module’s space first — start only when you decide.
        </Text>
      </View>

      {state.active_challenge ? (
        <TactileCard
          palette={palette}
          accentColor={palette.cobalt}
          lipColor={palette.cobaltLip}
          onPress={() => openModal({ type: 'session' })}
        >
          <View style={styles.resumeRow}>
            <View style={{ flex: 1, gap: 2 }}>
              <BadgePill label="In progress" bg={palette.cobaltSoft} fg={palette.cobaltText} />
              <Text style={[styles.resumeTitle, { color: palette.textPrimary }]}>
                {toSentenceCase(state.active_challenge.session_title)}
              </Text>
              <Text style={[styles.resumeSub, { color: palette.textSecondary }]}>
                Step {state.active_challenge.step} of {state.active_challenge.total_steps} · Tap to resume
              </Text>
            </View>
          </View>
        </TactileCard>
      ) : null}

      {MODULE_CATEGORIES.map((cat) => {
        const tone = getCategoryTone(cat.id, palette);
        const items = PRACTICE_MODULES.filter((m) => m.category === cat.id);
        return (
          <View key={cat.id} style={styles.categoryBlock}>
            <View style={styles.catHeader}>
              <View style={[styles.catDot, { backgroundColor: tone.solid }]} />
              <View style={{ flex: 1 }}>
                <Text style={[styles.catTitle, { color: palette.textPrimary }]}>{cat.title}</Text>
                <Text style={[styles.catSub, { color: palette.textMuted }]}>{cat.subtitle}</Text>
              </View>
              <BadgePill label={`${items.length}`} bg={tone.soft} fg={tone.text} mono />
            </View>

            <View style={styles.grid}>
              {items.map((mod) => (
                <TactileCard
                  key={mod.command}
                  palette={palette}
                  padding={SPACING.md}
                  style={styles.gridItem}
                  onPress={() => openModal({ type: 'module', command: mod.command })}
                >
                  <View style={styles.tileTop}>
                    <CategoryTile
                      category={mod.category}
                      icon={mod.icon}
                      palette={palette}
                      size={44}
                    />
                    <BadgePill label={toSentenceCase(mod.badge)} bg={tone.soft} fg={tone.text} />
                  </View>
                  <Text numberOfLines={1} style={[styles.modTitle, { color: palette.textPrimary }]}>
                    {toSentenceCase(mod.title)}
                  </Text>
                  <Text numberOfLines={2} style={[styles.modSub, { color: palette.textSecondary }]}>
                    {mod.subtitle}
                  </Text>
                </TactileCard>
              ))}
            </View>
          </View>
        );
      })}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  content: {
    padding: SPACING.lg,
    paddingBottom: SPACING.xxxl,
    gap: SPACING.xl,
  },
  header: {
    gap: 2,
  },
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
  subtitle: {
    fontSize: 14,
    fontWeight: '600',
    marginTop: 2,
  },
  resumeRow: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  resumeTitle: {
    fontSize: 17,
    fontWeight: '900',
    marginTop: 6,
  },
  resumeSub: {
    fontSize: 13,
    fontWeight: '600',
  },
  categoryBlock: {
    gap: SPACING.md,
  },
  catHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  catDot: {
    width: 10,
    height: 28,
    borderRadius: RADIUS.pill,
  },
  catTitle: {
    fontSize: 18,
    fontWeight: '900',
  },
  catSub: {
    fontSize: 12.5,
    fontWeight: '600',
  },
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.sm,
  },
  gridItem: {
    width: '48.6%',
  },
  tileTop: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    marginBottom: SPACING.md,
  },
  modTitle: {
    fontSize: 15,
    fontWeight: '900',
    marginBottom: 3,
  },
  modSub: {
    fontSize: 12,
    lineHeight: 16.5,
    fontWeight: '600',
  },
});
