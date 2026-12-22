import React, { useMemo } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, G, Rect, Text as SvgText } from 'react-native-svg';
import { MONO_FONT, Palette, RADIUS, SPACING } from '../../theme/colors';
import { StatsPayload } from '../../types/api';
import { ProgressBar, TactileCard } from '../ui/TactilePrimitives';

const WDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

function localDateKey(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function MasteryRingCard({ stats, palette }: { stats: StatsPayload; palette: Palette }) {
  const total = Math.max(1, stats.total);
  const masteredPct = stats.total > 0 ? Math.round((stats.mastered / stats.total) * 100) : 0;
  const radius = 38;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference * (1 - stats.mastered / total);

  return (
    <TactileCard palette={palette}>
      <Text style={[styles.cardHeading, { color: palette.textPrimary }]}>Mastery Breakdown</Text>
      <View style={styles.ringRow}>
        <View style={styles.ringWrap}>
          <Svg width={96} height={96}>
            <G rotation="-90" origin="48, 48">
              <Circle
                cx={48}
                cy={48}
                r={radius}
                stroke={palette.surfaceMuted}
                strokeWidth={11}
                fill="none"
              />
              <Circle
                cx={48}
                cy={48}
                r={radius}
                stroke={palette.emerald}
                strokeWidth={11}
                strokeDasharray={circumference}
                strokeDashoffset={strokeDashoffset}
                strokeLinecap="round"
                fill="none"
              />
            </G>
            <SvgText
              x={48}
              y={53}
              textAnchor="middle"
              fontSize={18}
              fontWeight="800"
              fill={palette.textPrimary}
            >
              {masteredPct}%
            </SvgText>
          </Svg>
        </View>

        <View style={styles.barsCol}>
          {[
            { label: 'Mastered (≥21d)', count: stats.mastered, color: palette.emerald },
            { label: 'Reviewing (3–20d)', count: stats.reviewing, color: palette.cobalt },
            { label: 'Learning (1–2d)', count: stats.learning, color: palette.amber },
          ].map((row) => (
            <View key={row.label} style={{ gap: 4 }}>
              <View style={styles.barLabelRow}>
                <Text style={[styles.barLabel, { color: palette.textSecondary }]}>{row.label}</Text>
                <Text style={[styles.barValue, { color: palette.textPrimary }]}>
                  {row.count}
                </Text>
              </View>
              <ProgressBar
                progress={stats.total > 0 ? row.count / stats.total : 0}
                palette={palette}
                color={row.color}
                height={10}
              />
            </View>
          ))}
        </View>
      </View>
    </TactileCard>
  );
}

export function UpcomingLoadChart({ stats, palette }: { stats: StatsPayload; palette: Palette }) {
  const days = useMemo(() => {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const todayKey = localDateKey(today);
    const buckets: { key: string; label: string; count: number; isToday: boolean }[] = [];
    const indexByKey = new Map<string, number>();

    for (let i = 0; i < 10; i++) {
      const d = new Date(today);
      d.setDate(today.getDate() + i);
      const key = localDateKey(d);
      indexByKey.set(key, i);
      buckets.push({
        key,
        label: i === 0 ? 'Now' : `${WDAYS[d.getDay()]}`,
        count: 0,
        isToday: i === 0,
      });
    }

    for (const w of stats.words) {
      const nrd = (w.next_review_date || '').slice(0, 10);
      if (!nrd) continue;
      if (nrd <= todayKey) {
        buckets[0].count += 1;
      } else {
        const idx = indexByKey.get(nrd);
        if (idx !== undefined) buckets[idx].count += 1;
      }
    }
    return buckets;
  }, [stats.words]);

  const maxVal = Math.max(4, ...days.map((d) => d.count));
  const chartW = 310;
  const chartH = 128;
  const barW = 20;
  const gap = 11;

  return (
    <TactileCard palette={palette}>
      <Text style={[styles.cardHeading, { color: palette.textPrimary }]}>Upcoming Review Load</Text>
      <Text style={[styles.cardSub, { color: palette.textMuted }]}>Next 10 days based on FSRS intervals</Text>
      <View style={styles.svgCenter}>
        <Svg width="100%" height={chartH + 26} viewBox={`0 0 ${chartW} ${chartH + 26}`}>
          {days.map((d, idx) => {
            const x = 6 + idx * (barW + gap);
            const h = Math.max(d.count > 0 ? 10 : 4, Math.round((d.count / maxVal) * (chartH - 24)));
            const y = chartH - h;
            const fill = d.isToday && d.count > 0 ? palette.coral : d.count > 0 ? palette.cobalt : palette.surfaceMuted;
            return (
              <G key={d.key}>
                <Rect x={x} y={y} width={barW} height={h} rx={6} fill={fill} />
                {d.count > 0 ? (
                  <SvgText
                    x={x + barW / 2}
                    y={y - 5}
                    fontSize={10.5}
                    fontWeight="800"
                    textAnchor="middle"
                    fill={palette.textPrimary}
                  >
                    {d.count}
                  </SvgText>
                ) : null}
                <SvgText
                  x={x + barW / 2}
                  y={chartH + 16}
                  fontSize={9.5}
                  fontWeight={d.isToday ? '800' : '600'}
                  textAnchor="middle"
                  fill={d.isToday ? palette.coralText : palette.textMuted}
                >
                  {d.label}
                </SvgText>
              </G>
            );
          })}
        </Svg>
      </View>
    </TactileCard>
  );
}

export function StabilityBucketsChart({ stats, palette }: { stats: StatsPayload; palette: Palette }) {
  const buckets = useMemo(() => {
    const defs = [
      { label: '1d', color: palette.coral, test: (iv: number) => iv <= 1 },
      { label: '2–6d', color: palette.amber, test: (iv: number) => iv >= 2 && iv <= 6 },
      { label: '7–20d', color: palette.cobalt, test: (iv: number) => iv >= 7 && iv <= 20 },
      { label: '21–60d', color: palette.emerald, test: (iv: number) => iv >= 21 && iv <= 60 },
      { label: '60d+', color: palette.violet, test: (iv: number) => iv > 60 },
    ];
    return defs.map((b) => ({
      ...b,
      count: stats.words.filter((w) => b.test(w.interval_days || 1)).length,
    }));
  }, [palette, stats.words]);

  const maxVal = Math.max(4, ...buckets.map((b) => b.count));

  return (
    <TactileCard palette={palette}>
      <Text style={[styles.cardHeading, { color: palette.textPrimary }]}>FSRS Stability Distribution</Text>
      <Text style={[styles.cardSub, { color: palette.textMuted }]}>How deeply each term is retained</Text>
      <View style={styles.bucketRow}>
        {buckets.map((b) => {
          const pct = Math.max(8, Math.round((b.count / maxVal) * 100));
          return (
            <View key={b.label} style={styles.bucketCol}>
              <Text style={[styles.bucketCount, { color: palette.textPrimary }]}>{b.count}</Text>
              <View style={[styles.bucketTrack, { backgroundColor: palette.surfaceMuted }]}>
                <View
                  style={{
                    width: '100%',
                    height: `${pct}%`,
                    backgroundColor: b.color,
                    borderRadius: RADIUS.sm,
                  }}
                />
              </View>
              <Text style={[styles.bucketLabel, { color: palette.textMuted }]}>{b.label}</Text>
            </View>
          );
        })}
      </View>
    </TactileCard>
  );
}

const styles = StyleSheet.create({
  cardHeading: {
    fontSize: 16,
    fontWeight: '800',
  },
  cardSub: {
    fontSize: 12.5,
    fontWeight: '600',
    marginTop: 2,
    marginBottom: SPACING.md,
  },
  ringRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.lg,
    marginTop: SPACING.md,
  },
  ringWrap: {
    width: 96,
    height: 96,
    alignItems: 'center',
    justifyContent: 'center',
  },
  barsCol: {
    flex: 1,
    gap: SPACING.md,
  },
  barLabelRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  barLabel: {
    fontSize: 12.5,
    fontWeight: '700',
  },
  barValue: {
    fontSize: 13,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  svgCenter: {
    alignItems: 'center',
    marginTop: SPACING.xs,
  },
  bucketRow: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-between',
    gap: SPACING.sm,
    height: 132,
  },
  bucketCol: {
    flex: 1,
    alignItems: 'center',
    gap: 6,
  },
  bucketCount: {
    fontSize: 12.5,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  bucketTrack: {
    width: '100%',
    height: 82,
    borderRadius: RADIUS.sm,
    justifyContent: 'flex-end',
    overflow: 'hidden',
  },
  bucketLabel: {
    fontSize: 11,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
});
