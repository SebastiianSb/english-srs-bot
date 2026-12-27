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
  const pair = getAmbientGlow(tintKey, palette.styleId);
  const pOp = Math.min(0.62, (palette.isDark ? 0.44 : 0.34) * intensity);
  const sOp = Math.min(0.52, (palette.isDark ? 0.35 : 0.27) * intensity);
  const lOp = pOp * (palette.isDark ? 0.44 : 0.50);

  return (
    <View pointerEvents="none" style={styles.wrap}>
      <Svg width="100%" height="100%" viewBox="0 0 400 840" preserveAspectRatio="xMidYMid slice">
        <Defs>
          <RadialGradient id={`gp_${uid}`} cx="24%" cy="13%" rx="70%" ry="42%">
            <Stop offset="0%" stopColor={pair.primary} stopOpacity={pOp} />
            <Stop offset="48%" stopColor={pair.primary} stopOpacity={pOp * 0.42} />
            <Stop offset="100%" stopColor={pair.primary} stopOpacity={0} />
          </RadialGradient>
          <RadialGradient id={`gs_${uid}`} cx="84%" cy="22%" rx="62%" ry="38%">
            <Stop offset="0%" stopColor={pair.secondary} stopOpacity={sOp} />
            <Stop offset="52%" stopColor={pair.secondary} stopOpacity={sOp * 0.38} />
            <Stop offset="100%" stopColor={pair.secondary} stopOpacity={0} />
          </RadialGradient>
          <RadialGradient id={`gl_${uid}`} cx="18%" cy="68%" rx="62%" ry="34%">
            <Stop offset="0%" stopColor={pair.primary} stopOpacity={lOp} />
            <Stop offset="55%" stopColor={pair.primary} stopOpacity={lOp * 0.3} />
            <Stop offset="100%" stopColor={pair.primary} stopOpacity={0} />
          </RadialGradient>
        </Defs>
        <Rect x="0" y="0" width="400" height="840" fill={`url(#gp_${uid})`} />
        <Rect x="0" y="0" width="400" height="840" fill={`url(#gs_${uid})`} />
        <Rect x="0" y="0" width="400" height="840" fill={`url(#gl_${uid})`} />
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
    bottom: 0,
    zIndex: 0,
  },
});
