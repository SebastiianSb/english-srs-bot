import { Award, BarChart3, CalendarDays, Flame, Mic, Pencil, Plus, RotateCcw, Settings, ShieldAlert } from 'lucide-react-native';
import React, { useMemo } from 'react';
import { Alert, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import { AmbientGlow } from '../components/ui/AmbientGlow';
import {
  MasteryRingCard,
  StabilityBucketsChart,
  UpcomingLoadChart,
} from '../components/charts/NativeProgressCharts';
import {
  BadgePill,
  ProgressBar,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { MONO_FONT, RADIUS, SPACING, getReadableOnColor, toSentenceCase } from '../theme/colors';

interface SkillBarMetric {
  label: string;
  score: number;
  outOf: number;
  focus: boolean;
}

interface StatTileMetric {
  label: string;
  value: string;
  sub?: string;
}

interface HabitChip {
  label: string;
  progress?: string;
}

interface ParsedTelemetry {
  skills: SkillBarMetric[];
  tiles: StatTileMetric[];
  pronunciation: { score: string; acc?: string; flu?: string; pro?: string } | null;
  masteredHabits: HabitChip[];
  activeHabits: HabitChip[];
  extras: string[];
}

function humanizeHabit(raw: string): string {
  const cleaned = raw.trim().replace(/_/g, ' ').replace(/\s+/g, ' ');
  return toSentenceCase(cleaned);
}

function parseTelemetry(raw: string): ParsedTelemetry {
  const res: ParsedTelemetry = {
    skills: [],
    tiles: [],
    pronunciation: null,
    masteredHabits: [],
    activeHabits: [],
    extras: [],
  };
  const lines = String(raw || '')
    .split(/\r?\n/)
    .map((ln) => ln.replace(/^[\s•\-*]+/, '').trim())
    .filter(Boolean);

  for (const ln of lines) {
    if (/^expression\s*&\s*fluency\s*skills$/i.test(ln)) continue;

    // Spelling & Grammar: 8.2/10 (🎯 Focus)
    const skillM = ln.match(/^([^:]+):\s*(\d+(?:\.\d+)?)\s*\/\s*(\d+(?:\.\d+)?)\s*(.*)$/);
    if (skillM && Number(skillM[3]) <= 10) {
      res.skills.push({
        label: toSentenceCase(skillM[1].trim()),
        score: Number(skillM[2]),
        outOf: Number(skillM[3]),
        focus: /focus/i.test(skillM[4]),
      });
      continue;
    }

    // Optional B2/C1 Grammar Applied: 106/288 (36.8%)
    const gramM = ln.match(/grammar applied:\s*(\d+)\s*\/\s*(\d+)(?:\s*\(([^)]+)\))?/i);
    if (gramM) {
      res.tiles.push({
        label: 'Grammar applied',
        value: gramM[3] ? gramM[3].trim() : `${gramM[1]}/${gramM[2]}`,
        sub: `${gramM[1]} of ${gramM[2]} used`,
      });
      continue;
    }

    // Connected Speech (/link): 7/11 (63.6% natural)
    const connM = ln.match(/connected speech[^:]*:\s*(\d+)\s*\/\s*(\d+)(?:\s*\(([^)]+)\))?/i);
    if (connM) {
      const pct = connM[3] ? connM[3].replace(/natural/i, '').trim() : `${connM[1]}/${connM[2]}`;
      res.tiles.push({
        label: 'Connected speech',
        value: pct,
        sub: `${connM[1]} of ${connM[2]} natural`,
      });
      continue;
    }

    // Azure Pronunciation (EMA): 87.0/100 (Acc 95.6 · Flu 91.8 · Pro 78.4)
    const pronM = ln.match(/pronunciation[^:]*:\s*(\d+(?:\.\d+)?\s*\/\s*100)(?:\s*\(([^)]+)\))?/i);
    if (pronM) {
      const sub = pronM[2] || '';
      res.pronunciation = {
        score: pronM[1].replace(/\s+/g, ''),
        acc: sub.match(/Acc\s+(\d+(?:\.\d+)?)/i)?.[1],
        flu: sub.match(/Flu\s+(\d+(?:\.\d+)?)/i)?.[1],
        pro: sub.match(/Pro\s+(\d+(?:\.\d+)?)/i)?.[1],
      };
      continue;
    }

    // Memory Recall Rate: 88.7%
    const recallM = ln.match(/memory recall rate:\s*(\d+(?:\.\d+)?%)/i);
    if (recallM) {
      res.tiles.push({
        label: 'Memory recall',
        value: recallM[1],
        sub: 'Average retention',
      });
      continue;
    }

    // Mastered ES→EN Habits: article_usage, false_friend, ...
    const mastM = ln.match(/mastered[^:]*habits:\s*(.+)$/i);
    if (mastM) {
      const parts = mastM[1].split(',').map((p) => p.trim()).filter(Boolean);
      for (const p of parts) {
        if (/^none$/i.test(p)) continue;
        res.masteredHabits.push({ label: humanizeHabit(p) });
      }
      continue;
    }

    // Habits In Progress: syntax_calque (0/5 clean), verb_collocation (0/5 clean)
    const progM = ln.match(/habits in progress:\s*(.+)$/i);
    if (progM) {
      const parts = progM[1].split(',').map((p) => p.trim()).filter(Boolean);
      for (const p of parts) {
        if (/^none$/i.test(p)) continue;
        const pm = p.match(/^([^(]+?)(?:\s*\(([^)]+)\))?$/);
        const label = humanizeHabit(pm?.[1] || p);
        const frac = pm?.[2]?.replace(/\s*clean/i, '').trim();
        res.activeHabits.push({ label, progress: frac });
      }
      continue;
    }

    res.extras.push(ln);
  }
  return res;
}

export function ProgressScreen() {
  const { palette, state, loading, refreshAll, openModal, runAction } = useApp();
  const telemetry = useMemo(
    () => parseTelemetry(state.stats.telemetry_text),
    [state.stats.telemetry_text],
  );
  const hasStructuredTelemetry =
    telemetry.skills.length > 0 ||
    telemetry.tiles.length > 0 ||
    Boolean(telemetry.pronunciation) ||
    telemetry.masteredHabits.length > 0 ||
    telemetry.activeHabits.length > 0;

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

      {/* Human-Readable Skills & Fluency Card */}
      {state.stats.telemetry_text ? (
        <TactileCard palette={palette}>
          <Text style={[styles.cardHead, { color: palette.textPrimary }]}>Skills & fluency</Text>

          {hasStructuredTelemetry ? (
            <View style={{ gap: SPACING.md }}>
              {telemetry.skills.length > 0 ? (
                <View style={{ gap: SPACING.sm }}>
                  {telemetry.skills.map((sk) => {
                    const pct = Math.max(0, Math.min(1, sk.score / Math.max(1, sk.outOf)));
                    const barColor =
                      pct >= 0.8 ? palette.emerald : pct >= 0.65 ? palette.cobalt : palette.amber;
                    return (
                      <View key={sk.label} style={{ gap: 5 }}>
                        <View style={styles.skillRow}>
                          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, flex: 1 }}>
                            <Text style={[styles.skillLabel, { color: palette.textPrimary }]}>
                              {sk.label}
                            </Text>
                            {sk.focus ? (
                              <BadgePill label="Focus" bg={palette.amberSoft} fg={palette.amberText} />
                            ) : null}
                          </View>
                          <Text style={[styles.skillScore, { color: palette.textSecondary }]}>
                            {`${sk.score} / ${sk.outOf}`}
                          </Text>
                        </View>
                        <ProgressBar progress={pct} palette={palette} color={barColor} height={8} />
                      </View>
                    );
                  })}
                </View>
              ) : null}

              {telemetry.pronunciation ? (
                <View
                  style={[
                    styles.pronBox,
                    { backgroundColor: palette.emeraldSoft, borderColor: palette.emerald },
                  ]}
                >
                  <View style={styles.skillRow}>
                    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 7 }}>
                      <Mic size={16} color={palette.emeraldText} strokeWidth={2.5} />
                      <Text style={[styles.skillLabel, { color: palette.textPrimary }]}>
                        Pronunciation score
                      </Text>
                    </View>
                    <Text style={[styles.pronScore, { color: palette.emeraldText }]}>
                      {telemetry.pronunciation.score}
                    </Text>
                  </View>
                  <View style={styles.chipWrap}>
                    {telemetry.pronunciation.acc ? (
                      <BadgePill
                        label={`Accuracy ${telemetry.pronunciation.acc}`}
                        bg={palette.surface}
                        fg={palette.textSecondary}
                        mono
                      />
                    ) : null}
                    {telemetry.pronunciation.flu ? (
                      <BadgePill
                        label={`Fluency ${telemetry.pronunciation.flu}`}
                        bg={palette.surface}
                        fg={palette.textSecondary}
                        mono
                      />
                    ) : null}
                    {telemetry.pronunciation.pro ? (
                      <BadgePill
                        label={`Prosody ${telemetry.pronunciation.pro}`}
                        bg={palette.surface}
                        fg={palette.textSecondary}
                        mono
                      />
                    ) : null}
                  </View>
                </View>
              ) : null}

              {telemetry.tiles.length > 0 ? (
                <View style={styles.telTileGrid}>
                  {telemetry.tiles.map((t) => (
                    <View
                      key={t.label}
                      style={[
                        styles.telTile,
                        { backgroundColor: palette.surfaceMuted, borderColor: palette.border },
                      ]}
                    >
                      <Text style={[styles.telTileLbl, { color: palette.textMuted }]}>{t.label}</Text>
                      <Text style={[styles.telTileVal, { color: palette.textPrimary }]}>{t.value}</Text>
                      {t.sub ? (
                        <Text style={[styles.telTileSub, { color: palette.textSecondary }]}>{t.sub}</Text>
                      ) : null}
                    </View>
                  ))}
                </View>
              ) : null}

              {telemetry.masteredHabits.length > 0 ? (
                <View style={{ gap: 6 }}>
                  <Text style={[styles.habitHead, { color: palette.emeraldText }]}>
                    Mastered ES→EN habits
                  </Text>
                  <View style={styles.chipWrap}>
                    {telemetry.masteredHabits.map((h) => (
                      <BadgePill
                        key={h.label}
                        label={h.label}
                        bg={palette.emeraldSoft}
                        fg={palette.emeraldText}
                      />
                    ))}
                  </View>
                </View>
              ) : null}

              {telemetry.activeHabits.length > 0 ? (
                <View style={{ gap: 6 }}>
                  <Text style={[styles.habitHead, { color: palette.amberText }]}>
                    Habits you are practicing
                  </Text>
                  <View style={styles.chipWrap}>
                    {telemetry.activeHabits.map((h) => (
                      <BadgePill
                        key={h.label}
                        label={h.progress ? `${h.label} · ${h.progress}` : h.label}
                        bg={palette.amberSoft}
                        fg={palette.amberText}
                      />
                    ))}
                  </View>
                </View>
              ) : null}

              {telemetry.extras.length > 0 ? (
                <Text style={[styles.telTileSub, { color: palette.textMuted }]}>
                  {telemetry.extras.join('\n')}
                </Text>
              ) : null}
            </View>
          ) : (
            <Text style={[styles.telemetryText, { color: palette.textSecondary }]}>
              {state.stats.telemetry_text}
            </Text>
          )}
        </TactileCard>
      ) : null}

      {/* Full Weekly Schedule (Editable & synced across all platforms) */}
      <View style={styles.schedHeader}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: SPACING.sm, flex: 1, flexWrap: 'wrap' }}>
          <CalendarDays size={20} color={palette.cobalt} strokeWidth={2.5} />
          <Text style={[styles.schedTitle, { color: palette.textPrimary }]}>Schedule</Text>
          <BadgePill label={toSentenceCase(state.schedule_data.day_mode)} bg={palette.cobaltSoft} fg={palette.cobaltText} />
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
            <Plus size={14} color={getReadableOnColor(palette.emerald)} strokeWidth={2.8} />
            <Text style={[styles.addSlotText, { color: getReadableOnColor(palette.emerald) }]}>Add</Text>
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
                <BadgePill label="Active" bg={palette.emeraldSoft} fg={palette.emeraldText} />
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
                          <BadgePill label="Paused" bg={palette.amberSoft} fg={palette.amberText} />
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
    fontSize: 16.5,
    fontWeight: '900',
    marginBottom: 10,
  },
  skillRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  skillLabel: {
    fontSize: 13.5,
    fontWeight: '800',
  },
  skillScore: {
    fontSize: 12.5,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  pronBox: {
    borderWidth: 1.5,
    borderRadius: RADIUS.lg,
    padding: SPACING.md,
    gap: SPACING.sm,
  },
  pronScore: {
    fontSize: 14,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  telTileGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.sm,
  },
  telTile: {
    flexBasis: '46%',
    flexGrow: 1,
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    padding: SPACING.md,
    gap: 2,
  },
  telTileLbl: {
    fontSize: 11.5,
    fontWeight: '700',
  },
  telTileVal: {
    fontSize: 18,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  telTileSub: {
    fontSize: 11.5,
    fontWeight: '600',
  },
  habitHead: {
    fontSize: 12,
    fontWeight: '800',
  },
  chipWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
  },
  telemetryText: {
    fontSize: 13,
    lineHeight: 20,
    fontWeight: '600',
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
