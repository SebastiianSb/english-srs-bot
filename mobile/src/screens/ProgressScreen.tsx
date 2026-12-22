import { Award, BarChart3, CalendarDays, Flame, Settings, ShieldAlert } from 'lucide-react-native';
import React from 'react';
import { Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import {
  MasteryRingCard,
  StabilityBucketsChart,
  UpcomingLoadChart,
} from '../components/charts/NativeProgressCharts';
import {
  BadgePill,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { MONO_FONT, RADIUS, SPACING } from '../theme/colors';

export function ProgressScreen() {
  const { palette, state, loading, refreshAll, openModal } = useApp();

  return (
    <ScrollView
      style={{ flex: 1, backgroundColor: palette.background }}
      contentContainerStyle={styles.content}
      refreshControl={
        <RefreshControl
          refreshing={loading}
          onRefresh={() => void refreshAll(false)}
          tintColor={palette.cobalt}
        />
      }
      showsVerticalScrollIndicator={false}
    >
      <View style={styles.headerRow}>
        <View>
          <Text style={[styles.eyebrow, { color: palette.textMuted }]}>ANALYTICS & SETTINGS</Text>
          <Text style={[styles.title, { color: palette.textPrimary }]}>Progress</Text>
        </View>
        <Pressable
          onPress={() => {
            triggerHaptic('light');
            openModal({ type: 'settings' });
          }}
          style={[styles.settingsBtn, { backgroundColor: palette.surface, borderColor: palette.border, borderBottomColor: palette.borderLip }]}
        >
          <Settings size={18} color={palette.textPrimary} strokeWidth={2.4} />
          <Text style={[styles.settingsText, { color: palette.textPrimary }]}>Settings</Text>
        </Pressable>
      </View>

      {/* Top KPI Grid */}
      <View style={styles.kpiGrid}>
        <View style={[styles.kpiTile, { backgroundColor: palette.amberSoft, borderColor: palette.amber }]}>
          <Flame size={20} color={palette.amber} strokeWidth={2.6} />
          <Text style={[styles.kpiVal, { color: palette.textPrimary }]}>{state.streak_current}d</Text>
          <Text style={[styles.kpiLbl, { color: palette.amberText }]}>Active Streak</Text>
        </View>

        <View style={[styles.kpiTile, { backgroundColor: palette.emeraldSoft, borderColor: palette.emerald }]}>
          <Award size={20} color={palette.emerald} strokeWidth={2.6} />
          <Text style={[styles.kpiVal, { color: palette.textPrimary }]}>{state.stats.streak_best}d</Text>
          <Text style={[styles.kpiLbl, { color: palette.emeraldText }]}>Best Streak</Text>
        </View>

        <View style={[styles.kpiTile, { backgroundColor: palette.coralSoft, borderColor: palette.coral }]}>
          <ShieldAlert size={20} color={palette.coral} strokeWidth={2.6} />
          <Text style={[styles.kpiVal, { color: palette.textPrimary }]}>{state.stats.leeches_count}</Text>
          <Text style={[styles.kpiLbl, { color: palette.coralText }]}>Leeches</Text>
        </View>
      </View>

      {/* Native Light/Dark Adaptive Vector Charts */}
      <MasteryRingCard stats={state.stats} palette={palette} />
      <UpcomingLoadChart stats={state.stats} palette={palette} />
      <StabilityBucketsChart stats={state.stats} palette={palette} />

      {/* Full Server Report PNG Button */}
      <TactileButton
        title="View Full 4-Panel Server Chart"
        variant="secondary"
        fullWidth
        palette={palette}
        icon={<BarChart3 size={18} color={palette.cobalt} strokeWidth={2.5} />}
        onPress={() => openModal({ type: 'chart' })}
      />

      {/* Telemetry Summary */}
      {state.stats.telemetry_text ? (
        <TactileCard palette={palette}>
          <Text style={[styles.cardHead, { color: palette.textPrimary }]}>FSRS & Skill Telemetry</Text>
          <Text style={[styles.telemetryText, { color: palette.textSecondary }]}>
            {state.stats.telemetry_text}
          </Text>
        </TactileCard>
      ) : null}

      {/* Full Weekly Schedule (Read-only, Colombia timezone) */}
      <View style={styles.schedHeader}>
        <CalendarDays size={20} color={palette.cobalt} strokeWidth={2.5} />
        <Text style={[styles.schedTitle, { color: palette.textPrimary }]}>Colombia Schedule</Text>
        <BadgePill label={state.schedule_data.day_mode} bg={palette.cobaltSoft} fg={palette.cobaltText} />
      </View>

      <View style={{ gap: SPACING.md }}>
        {state.schedule_data.groups.map((grp) => (
          <TactileCard
            key={grp.id}
            palette={palette}
            accentColor={grp.active_today ? palette.emerald : palette.border}
            lipColor={grp.active_today ? palette.emeraldLip : palette.borderLip}
          >
            <View style={styles.grpHead}>
              <Text style={[styles.grpTitle, { color: palette.textPrimary }]}>{grp.title}</Text>
              {grp.active_today ? (
                <BadgePill label="ACTIVE" bg={palette.emeraldSoft} fg={palette.emeraldText} />
              ) : null}
            </View>
            <Text style={[styles.grpSub, { color: palette.textMuted }]}>{grp.subtitle}</Text>

            <View style={{ marginTop: SPACING.md, gap: SPACING.sm }}>
              {grp.items.map((it, idx) => (
                <View key={`${it.time}-${idx}`} style={[styles.schedItem, { borderTopColor: palette.border }]}>
                  <Text style={[styles.schedTime, { color: palette.cobaltText }]}>{it.time}</Text>
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.schedItemTitle, { color: palette.textPrimary }]}>{it.label}</Text>
                    <Text style={[styles.schedItemMeta, { color: palette.textMuted }]}>
                      {it.cmd} · {it.note}
                    </Text>
                  </View>
                </View>
              ))}
            </View>
          </TactileCard>
        ))}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: {
    padding: SPACING.lg,
    paddingBottom: SPACING.xxxl,
    gap: SPACING.lg,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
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
  settingsBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    borderWidth: 1.5,
    borderBottomWidth: 3.5,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 14,
    paddingVertical: 9,
  },
  settingsText: {
    fontSize: 13,
    fontWeight: '800',
  },
  kpiGrid: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  kpiTile: {
    flex: 1,
    borderWidth: 1.5,
    borderRadius: RADIUS.lg,
    paddingVertical: SPACING.md,
    alignItems: 'center',
    gap: 4,
  },
  kpiVal: {
    fontSize: 21,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  kpiLbl: {
    fontSize: 11,
    fontWeight: '800',
  },
  cardHead: {
    fontSize: 16,
    fontWeight: '900',
    marginBottom: 8,
  },
  telemetryText: {
    fontSize: 13.5,
    lineHeight: 21,
    fontWeight: '600',
    fontFamily: MONO_FONT,
  },
  schedHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
    flexWrap: 'wrap',
    marginTop: SPACING.xs,
  },
  schedTitle: {
    fontSize: 19,
    fontWeight: '900',
  },
  grpHead: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  grpTitle: {
    fontSize: 14.5,
    fontWeight: '900',
  },
  grpSub: {
    fontSize: 12,
    fontWeight: '600',
    marginTop: 2,
  },
  schedItem: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: SPACING.md,
    borderTopWidth: 1,
    paddingTop: SPACING.sm,
  },
  schedTime: {
    width: 78,
    fontSize: 11.5,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  schedItemTitle: {
    fontSize: 13.5,
    fontWeight: '800',
  },
  schedItemMeta: {
    fontSize: 12,
    fontWeight: '600',
    marginTop: 1,
  },
});
