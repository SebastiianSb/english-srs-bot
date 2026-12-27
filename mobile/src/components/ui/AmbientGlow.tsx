import React, { useId } from 'react';
import { StyleSheet, View } from 'react-native';
import Svg, { Defs, RadialGradient, Rect, Stop } from 'react-native-svg';
import { Palette, getAmbientGlow } from '../../theme/colors';

/**
 * Renders a very soft, non-invasive blurred ambient glow at the top of a screen
 * or module workspace, matching the approved Palette 04 preview.
 */
export function AmbientGlow({
  tintKey,
  palette,
  intensity = 1,
}: {
  tintKey: string;
  palette: Palette;
  intensity?: number;
}) {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, '');
  const pair = getAmbientGlow(tintKey);
  const pOp = Math.min(0.45, (palette.isDark ? 0.30 : 0.16) * intensity);
  const sOp = Math.min(0.35, (palette.isDark ? 0.22 : 0.12) * intensity);

  return (
    <View pointerEvents="none" style={styles.wrap}>
      <Svg width="100%" height={360} viewBox="0 0 400 360" preserveAspectRatio="xMidYMin slice">
        <Defs>
          <RadialGradient id={`gp_${uid}`} cx="32%" cy="10%" rx="58%" ry="58%">
            <Stop offset="0%" stopColor={pair.primary} stopOpacity={pOp} />
            <Stop offset="55%" stopColor={pair.primary} stopOpacity={pOp * 0.28} />
            <Stop offset="100%" stopColor={palette.background} stopOpacity={0} />
          </RadialGradient>
          <RadialGradient id={`gs_${uid}`} cx="74%" cy="18%" rx="52%" ry="52%">
            <Stop offset="0%" stopColor={pair.secondary} stopOpacity={sOp} />
            <Stop offset="60%" stopColor={pair.secondary} stopOpacity={sOp * 0.22} />
            <Stop offset="100%" stopColor={palette.background} stopOpacity={0} />
          </RadialGradient>
        </Defs>
        <Rect x="0" y="0" width="400" height="360" fill={`url(#gp_${uid})`} />
        <Rect x="0" y="0" width="400" height="360" fill={`url(#gs_${uid})`} />
      </Svg>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    height: 360,
    zIndex: 0,
  },
});
