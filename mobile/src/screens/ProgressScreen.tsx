import { Award, BarChart3, CalendarDays, Flame, Pencil, Plus, RotateCcw, Settings, ShieldAlert } from 'lucide-react-native';
import React from 'react';
import { Alert, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import { AmbientGlow } from '../components/ui/AmbientGlow';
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
  const { palette, state, loading, refreshAll, openModal, runAction } = useApp();

  const handleResetSchedule = () => {
    Alert.alert(
      'Reset Schedule',
      'Restore all default automated schedule times across all platforms?',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Reset',
          style: 'destructive',
          onPress: () => {
            void runAction({ action: 'schedule_reset' });
          },
        },
      ],
    );
  };

  return (
    <View style={{ flex: 1, backgroundColor: palette.background }}>
      <AmbientGlow tintKey="progress" palette={palette} />
      <ScrollView
        style={{ flex: 1 }}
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
          <Text style={[styles.eyebrow, { color: palette.textMuted }]}>Analytics & settings</Text>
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

      {/* Full Weekly Schedule (Editable & synced across all platforms) */}
      <View style={styles.schedHeader}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: SPACING.sm, flex: 1, flexWrap: 'wrap' }}>
          <CalendarDays size={20} color={palette.cobalt} strokeWidth={2.5} />
          <Text style={[styles.schedTitle, { color: palette.textPrimary }]}>Schedule</Text>
          <BadgePill label={state.schedule_data.day_mode} bg={palette.cobaltSoft} fg={palette.cobaltText} />
        </View>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
          <Pressable
            onPress={handleResetSchedule}
            style={[styles.schedIconBtn, { backgroundColor: palette.surface, borderColor: palette.border }]}
            hitSlop={6}
          >
            <RotateCcw size={15} color={palette.textSecondary} strokeWidth={2.4} />
          </Pressable>
          <Pressable
            onPress={() => {
              triggerHaptic('light');
              openModal({ type: 'schedule' });
            }}
            style={[styles.addSlotBtn, { backgroundColor: palette.emerald, borderBottomColor: palette.emeraldLip }]}
          >
            <Plus size={14} color="#FFFFFF" strokeWidth={2.8} />
            <Text style={styles.addSlotText}>Add</Text>
          </Pressable>
        </View>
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
              {grp.items.length === 0 ? (
                <Text style={[styles.schedItemMeta, { color: palette.textMuted }]}>
                  No slots scheduled. Tap + Add to create one.
                </Text>
              ) : (
                grp.items.map((it, idx) => (
                  <Pressable
                    key={it.id || `${it.time}-${idx}`}
                    onPress={() => {
                      triggerHaptic('light');
                      openModal({ type: 'schedule', item: it });
                    }}
                    style={[
                      styles.schedItem,
                      {
                        borderTopColor: palette.border,
                        opacity: it.enabled === false ? 0.55 : 1,
                      },
                    ]}
                  >
                    <Text style={[styles.schedTime, { color: palette.cobaltText }]}>{it.time}</Text>
                    <View style={{ flex: 1 }}>
                      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                        <Text style={[styles.schedItemTitle, { color: palette.textPrimary }]}>{it.label}</Text>
                        {it.enabled === false ? (
                          <BadgePill label="PAUSED" bg={palette.amberSoft} fg={palette.amberText} />
                        ) : null}
                      </View>
                      <Text style={[styles.schedItemMeta, { color: palette.textMuted }]}>
                        {it.cmd} · {it.note}
                      </Text>
                    </View>
                    <Pencil size={14} color={palette.textMuted} strokeWidth={2.3} style={{ marginTop: 2 }} />
                  </Pressable>
                ))
              )}
            </View>
          </TactileCard>
        ))}
      </View>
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
    justifyContent: 'space-between',
    gap: SPACING.sm,
    flexWrap: 'wrap',
    marginTop: SPACING.xs,
  },
  schedIconBtn: {
    width: 34,
    height: 34,
    borderRadius: RADIUS.pill,
    borderWidth: 1.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
  addSlotBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    borderRadius: RADIUS.pill,
    borderBottomWidth: 3,
    paddingHorizontal: 12,
    paddingVertical: 7,
  },
  addSlotText: {
    color: '#FFFFFF',
    fontSize: 12.5,
    fontWeight: '900',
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
