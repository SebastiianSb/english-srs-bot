import React, { useEffect, useMemo, useRef } from 'react';
import { Animated, Easing, StyleSheet, View, ViewStyle, StyleProp } from 'react-native';

const CONFETTI_COLORS = [
  '#2563EB', // Cobalt
  '#10B981', // Emerald
  '#F59E0B', // Amber
  '#F43F5E', // Coral
  '#7C3AED', // Violet
  '#0EA5E9', // Sky
];

interface PieceSpec {
  id: number;
  startX: number;
  driftX: number;
  peakY: number;
  fallY: number;
  spin: number;
  width: number;
  height: number;
  color: string;
  delay: number;
}

export function ConfettiBurst({
  triggerKey,
  count = 26,
}: {
  triggerKey: string | number | boolean;
  count?: number;
}) {
  const anim = useRef(new Animated.Value(0)).current;

  const pieces = useMemo<PieceSpec[]>(() => {
    return Array.from({ length: count }).map((_, i) => {
      const spread = (i / Math.max(1, count - 1) - 0.5) * 2;
      const randA = ((i * 37) % 100) / 100;
      const randB = ((i * 53 + 17) % 100) / 100;
      return {
        id: i,
        startX: spread * 140,
        driftX: spread * (160 + randA * 90) + (randB - 0.5) * 60,
        peakY: -(120 + randA * 140),
        fallY: 280 + randB * 190,
        spin: (randA > 0.5 ? 1 : -1) * (360 + randB * 540),
        width: 7 + (i % 3) * 3,
        height: 10 + ((i + 1) % 3) * 3,
        color: CONFETTI_COLORS[i % CONFETTI_COLORS.length],
        delay: (i % 5) * 0.03,
      };
    });
  }, [count]);

  useEffect(() => {
    if (!triggerKey) return;
    anim.setValue(0);
    Animated.timing(anim, {
      toValue: 1,
      duration: 1450,
      easing: Easing.out(Easing.quad),
      useNativeDriver: true,
    }).start();
  }, [triggerKey, anim]);

  if (!triggerKey) return null;

  return (
    <View pointerEvents="none" style={styles.confettiWrap}>
      {pieces.map((p) => {
        const translateY = anim.interpolate({
          inputRange: [0, 0.28, 1],
          outputRange: [0, p.peakY, p.fallY],
        });
        const translateX = anim.interpolate({
          inputRange: [0, 1],
          outputRange: [p.startX * 0.15, p.driftX],
        });
        const rotate = anim.interpolate({
          inputRange: [0, 1],
          outputRange: ['0deg', `${p.spin}deg`],
        });
        const opacity = anim.interpolate({
          inputRange: [0, 0.12, 0.72, 1],
          outputRange: [0, 1, 1, 0],
        });
        const scale = anim.interpolate({
          inputRange: [0, 0.15, 1],
          outputRange: [0.4, 1.1, 0.8],
        });
        return (
          <Animated.View
            key={p.id}
            style={{
              position: 'absolute',
              top: '32%',
              left: '50%',
              width: p.width,
              height: p.height,
              borderRadius: p.id % 4 === 0 ? 99 : 3,
              backgroundColor: p.color,
              opacity,
              transform: [{ translateX }, { translateY }, { rotate }, { scale }],
            }}
          />
        );
      })}
    </View>
  );
}

export function ShakeContainer({
  triggerKey,
  children,
  style,
}: {
  triggerKey: number;
  children: React.ReactNode;
  style?: StyleProp<ViewStyle>;
}) {
  const x = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    if (!triggerKey) return;
    x.setValue(0);
    Animated.sequence([
      Animated.timing(x, { toValue: -8, duration: 50, useNativeDriver: true }),
      Animated.timing(x, { toValue: 8, duration: 55, useNativeDriver: true }),
      Animated.timing(x, { toValue: -6, duration: 50, useNativeDriver: true }),
      Animated.timing(x, { toValue: 6, duration: 50, useNativeDriver: true }),
      Animated.timing(x, { toValue: -3, duration: 40, useNativeDriver: true }),
      Animated.timing(x, { toValue: 0, duration: 45, useNativeDriver: true }),
    ]).start();
  }, [triggerKey, x]);

  return (
    <Animated.View style={[style, { transform: [{ translateX: x }] }]}>
      {children}
    </Animated.View>
  );
}

export function SlideUpEntrance({
  children,
  triggerKey,
  distance = 28,
  style,
}: {
  children: React.ReactNode;
  triggerKey?: string | number | boolean;
  distance?: number;
  style?: StyleProp<ViewStyle>;
}) {
  const anim = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    anim.setValue(0);
    Animated.spring(anim, {
      toValue: 1,
      friction: 8,
      tension: 85,
      useNativeDriver: true,
    }).start();
  }, [triggerKey, anim]);

  const translateY = anim.interpolate({
    inputRange: [0, 1],
    outputRange: [distance, 0],
  });

  return (
    <Animated.View style={[style, { opacity: anim, transform: [{ translateY }] }]}>
      {children}
    </Animated.View>
  );
}

export function PopScaleBadge({
  children,
  triggerKey,
  style,
}: {
  children: React.ReactNode;
  triggerKey?: string | number | boolean;
  style?: StyleProp<ViewStyle>;
}) {
  const scale = useRef(new Animated.Value(0.65)).current;

  useEffect(() => {
    scale.setValue(0.65);
    Animated.spring(scale, {
      toValue: 1,
      friction: 5,
      tension: 120,
      useNativeDriver: true,
    }).start();
  }, [triggerKey, scale]);

  return (
    <Animated.View style={[style, { transform: [{ scale }] }]}>
      {children}
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  confettiWrap: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    overflow: 'hidden',
    zIndex: 50,
  },
});
