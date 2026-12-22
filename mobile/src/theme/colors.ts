import { Platform } from 'react-native';

export type ThemeMode = 'system' | 'light' | 'dark';
export type ResolvedTheme = 'light' | 'dark';
export type ModuleCategory = 'vocab' | 'quizzes' | 'speaking' | 'writing';

export interface Palette {
  isDark: boolean;
  background: string;
  surface: string;
  surfaceElevated: string;
  surfaceMuted: string;
  border: string;
  borderLip: string;
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  textInverse: string;
  tabBarBg: string;
  tabBarBorder: string;
  overlay: string;
  // Brand & semantic colors (Cobalt & Mint Coach)
  cobalt: string;
  cobaltLip: string;
  cobaltSoft: string;
  cobaltText: string;
  emerald: string;
  emeraldLip: string;
  emeraldSoft: string;
  emeraldText: string;
  amber: string;
  amberLip: string;
  amberSoft: string;
  amberText: string;
  coral: string;
  coralLip: string;
  coralSoft: string;
  coralText: string;
  violet: string;
  violetLip: string;
  violetSoft: string;
  violetText: string;
  sky: string;
  skyLip: string;
  skySoft: string;
  skyText: string;
}

export const LIGHT_PALETTE: Palette = {
  isDark: false,
  background: '#F4F6FA',
  surface: '#FFFFFF',
  surfaceElevated: '#F8FAFC',
  surfaceMuted: '#EDF1F7',
  border: '#DCE3EE',
  borderLip: '#C6D1E1',
  textPrimary: '#0F172A',
  textSecondary: '#475569',
  textMuted: '#64748B',
  textInverse: '#FFFFFF',
  tabBarBg: '#FFFFFF',
  tabBarBorder: '#DCE3EE',
  overlay: 'rgba(15, 23, 42, 0.5)',

  cobalt: '#2563EB',
  cobaltLip: '#1D4ED8',
  cobaltSoft: '#EFF6FF',
  cobaltText: '#1E40AF',

  emerald: '#10B981',
  emeraldLip: '#059669',
  emeraldSoft: '#ECFDF5',
  emeraldText: '#047857',

  amber: '#F59E0B',
  amberLip: '#D97706',
  amberSoft: '#FFFBEB',
  amberText: '#B45309',

  coral: '#F43F5E',
  coralLip: '#BE123C',
  coralSoft: '#FFF1F2',
  coralText: '#BE123C',

  violet: '#7C3AED',
  violetLip: '#5B21B6',
  violetSoft: '#F5F3FF',
  violetText: '#5B21B6',

  sky: '#0EA5E9',
  skyLip: '#0284C7',
  skySoft: '#F0F9FF',
  skyText: '#0369A1',
};

export const DARK_PALETTE: Palette = {
  isDark: true,
  background: '#0F172A',
  surface: '#1E293B',
  surfaceElevated: '#263449',
  surfaceMuted: '#162033',
  border: '#334155',
  borderLip: '#090F1D',
  textPrimary: '#F8FAFC',
  textSecondary: '#CBD5E1',
  textMuted: '#94A3B8',
  textInverse: '#FFFFFF',
  tabBarBg: '#162033',
  tabBarBorder: '#263449',
  overlay: 'rgba(2, 6, 23, 0.72)',

  cobalt: '#3B82F6',
  cobaltLip: '#1D4ED8',
  cobaltSoft: '#172554',
  cobaltText: '#93C5FD',

  emerald: '#10B981',
  emeraldLip: '#047857',
  emeraldSoft: '#064E3B',
  emeraldText: '#6EE7B7',

  amber: '#F59E0B',
  amberLip: '#B45309',
  amberSoft: '#451A03',
  amberText: '#FCD34D',

  coral: '#FB7185',
  coralLip: '#BE123C',
  coralSoft: '#4C0519',
  coralText: '#FDA4AF',

  violet: '#8B5CF6',
  violetLip: '#5B21B6',
  violetSoft: '#2E1065',
  violetText: '#C4B5FD',

  sky: '#38BDF8',
  skyLip: '#0369A1',
  skySoft: '#0C4A6E',
  skyText: '#7DD3FC',
};

export function getPalette(theme: ResolvedTheme): Palette {
  return theme === 'dark' ? DARK_PALETTE : LIGHT_PALETTE;
}

export interface CategoryTone {
  solid: string;
  lip: string;
  soft: string;
  text: string;
  label: string;
}

export function getCategoryTone(category: ModuleCategory, p: Palette): CategoryTone {
  switch (category) {
    case 'vocab':
      return { solid: p.cobalt, lip: p.cobaltLip, soft: p.cobaltSoft, text: p.cobaltText, label: 'Vocabulary' };
    case 'quizzes':
      return { solid: p.amber, lip: p.amberLip, soft: p.amberSoft, text: p.amberText, label: 'Quizzes & Speed' };
    case 'speaking':
      return { solid: p.emerald, lip: p.emeraldLip, soft: p.emeraldSoft, text: p.emeraldText, label: 'Speaking & Ear' };
    case 'writing':
      return { solid: p.violet, lip: p.violetLip, soft: p.violetSoft, text: p.violetText, label: 'Writing & Drills' };
  }
}

export const MONO_FONT = Platform.select({
  ios: 'Menlo',
  android: 'monospace',
  default: 'monospace',
});

export const SPACING = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
  xxxl: 32,
} as const;

export const RADIUS = {
  sm: 10,
  md: 14,
  lg: 18,
  xl: 22,
  pill: 999,
} as const;
