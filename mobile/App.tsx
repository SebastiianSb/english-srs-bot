import { StatusBar } from 'expo-status-bar';
import {
  BarChart2,
  BookOpen,
  Database,
  Home,
  LayoutGrid,
} from 'lucide-react-native';
import React, { useEffect } from 'react';
import {
  ActivityIndicator,
  BackHandler,
  Modal,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { SafeAreaProvider, useSafeAreaInsets } from 'react-native-safe-area-context';
import { triggerHaptic } from './src/components/ui/TactilePrimitives';
import { AppProvider, useApp } from './src/context/AppContext';
import { ActiveSessionModal } from './src/screens/ActiveSessionModal';
import { BankScreen } from './src/screens/BankScreen';
import { FlashcardsModal } from './src/screens/FlashcardsModal';
import { ModulesScreen } from './src/screens/ModulesScreen';
import { ProgressScreen } from './src/screens/ProgressScreen';
import { ReadScreen } from './src/screens/ReadScreen';
import { ModuleWorkspaceModal } from './src/screens/ModuleWorkspaceModal';
import { ScheduleEditorModal } from './src/screens/ScheduleEditorModal';
import {
  ChartViewerModal,
  SessionHistoryModal,
  SettingsModal,
  WordDetailModal,
} from './src/screens/SecondaryModals';
import { TodayScreen } from './src/screens/TodayScreen';
import { VocabQuizModal } from './src/screens/VocabQuizModal';
import { RADIUS, SPACING } from './src/theme/colors';
import { TabId } from './src/types/api';

const TABS: { id: TabId; label: string; icon: typeof Home }[] = [
  { id: 'today', label: 'Today', icon: Home },
  { id: 'modules', label: 'Modules', icon: LayoutGrid },
  { id: 'read', label: 'Read', icon: BookOpen },
  { id: 'bank', label: 'Bank', icon: Database },
  { id: 'progress', label: 'Progress', icon: BarChart2 },
];

function AppShell() {
  const insets = useSafeAreaInsets();
  const {
    ready,
    palette,
    resolvedTheme,
    activeTab,
    setActiveTab,
    modal,
    closeModal,
    toast,
  } = useApp();

  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (modal) {
        closeModal();
        return true;
      }
      if (activeTab !== 'today') {
        setActiveTab('today');
        return true;
      }
      return false;
    });
    return () => sub.remove();
  }, [activeTab, closeModal, modal, setActiveTab]);

  if (!ready) {
    return (
      <View style={[styles.boot, { backgroundColor: palette.background }]}>
        <ActivityIndicator size="large" color={palette.cobalt} />
      </View>
    );
  }

  return (
    <View style={[styles.root, { backgroundColor: palette.background }]}>
      <StatusBar style={resolvedTheme === 'dark' ? 'light' : 'dark'} />

      {/* Main Solid Active Tab Content */}
      <View style={{ flex: 1, paddingTop: insets.top }}>
        {activeTab === 'today' ? <TodayScreen /> : null}
        {activeTab === 'modules' ? <ModulesScreen /> : null}
        {activeTab === 'read' ? <ReadScreen /> : null}
        {activeTab === 'bank' ? <BankScreen /> : null}
        {activeTab === 'progress' ? <ProgressScreen /> : null}
      </View>

      {/* Solid 5-Tab Bottom Bar (Non-overlapping, Tactile Active Pill) */}
      <View
        style={[
          styles.tabBar,
          {
            backgroundColor: palette.tabBarBg,
            borderTopColor: palette.tabBarBorder,
            paddingBottom: Math.max(8, insets.bottom),
          },
        ]}
      >
        {TABS.map(({ id, label, icon: Icon }) => {
          const active = activeTab === id;
          return (
            <Pressable
              key={id}
              onPress={() => {
                triggerHaptic('light');
                setActiveTab(id);
              }}
              style={styles.tabItem}
            >
              <View
                style={[
                  styles.tabIconWrap,
                  active
                    ? {
                        backgroundColor: palette.cobaltSoft,
                        borderColor: palette.cobalt,
                        borderWidth: 1.5,
                      }
                    : undefined,
                ]}
              >
                <Icon
                  size={20}
                  color={active ? palette.cobalt : palette.textMuted}
                  strokeWidth={active ? 2.6 : 2.1}
                />
              </View>
              <Text
                numberOfLines={1}
                style={[
                  styles.tabLabel,
                  { color: active ? palette.cobaltText : palette.textMuted },
                ]}
              >
                {label}
              </Text>
            </Pressable>
          );
        })}
      </View>

      {/* Dedicated Full-Screen Module Modals */}
      <Modal
        visible={modal !== null}
        animationType="slide"
        presentationStyle="fullScreen"
        onRequestClose={closeModal}
      >
        {modal?.type === 'session' ? <ActiveSessionModal /> : null}
        {modal?.type === 'module' ? <ModuleWorkspaceModal command={modal.command} /> : null}
        {modal?.type === 'flash' ? <FlashcardsModal /> : null}
        {modal?.type === 'vquiz' ? <VocabQuizModal /> : null}
        {modal?.type === 'settings' ? <SettingsModal /> : null}
        {modal?.type === 'chart' ? <ChartViewerModal /> : null}
        {modal?.type === 'history' ? <SessionHistoryModal /> : null}
        {modal?.type === 'schedule' ? <ScheduleEditorModal item={modal.item} /> : null}
        {modal?.type === 'word' ? <WordDetailModal term={modal.term} /> : null}

        {/* Toast rendered inside full-screen modals so feedback is never hidden behind them */}
        {toast ? (
          <View
            pointerEvents="none"
            style={[
              styles.toastWrap,
              {
                top: insets.top + 10,
                backgroundColor:
                  toast.tone === 'success'
                    ? palette.emerald
                    : toast.tone === 'error'
                      ? palette.coral
                      : palette.surfaceElevated,
                borderColor:
                  toast.tone === 'success'
                    ? palette.emeraldLip
                    : toast.tone === 'error'
                      ? palette.coralLip
                      : palette.cobalt,
                borderWidth: 1.5,
              },
            ]}
          >
            <Text
              numberOfLines={3}
              style={[
                styles.toastText,
                {
                  color:
                    toast.tone === 'info'
                      ? palette.textPrimary
                      : palette.isDark
                        ? '#071226'
                        : '#FFFFFF',
                },
              ]}
            >
              {toast.text}
            </Text>
          </View>
        ) : null}
      </Modal>

      {/* Toast on main tabs */}
      {toast && !modal ? (
        <View
          pointerEvents="none"
          style={[
            styles.toastWrap,
            {
              top: insets.top + 10,
              backgroundColor:
                toast.tone === 'success'
                  ? palette.emerald
                  : toast.tone === 'error'
                    ? palette.coral
                    : palette.surfaceElevated,
              borderColor:
                toast.tone === 'success'
                  ? palette.emeraldLip
                  : toast.tone === 'error'
                    ? palette.coralLip
                    : palette.cobalt,
              borderWidth: 1.5,
            },
          ]}
        >
          <Text
            numberOfLines={3}
            style={[
              styles.toastText,
              {
                color:
                  toast.tone === 'info'
                    ? palette.textPrimary
                    : palette.isDark
                      ? '#071226'
                      : '#FFFFFF',
              },
            ]}
          >
            {toast.text}
          </Text>
        </View>
      ) : null}
    </View>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <AppProvider>
        <AppShell />
      </AppProvider>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  boot: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  root: {
    flex: 1,
  },
  tabBar: {
    flexDirection: 'row',
    borderTopWidth: 1.5,
    paddingTop: 8,
    paddingHorizontal: SPACING.xs,
  },
  tabItem: {
    flex: 1,
    alignItems: 'center',
    gap: 3,
  },
  tabIconWrap: {
    width: 44,
    height: 30,
    borderRadius: RADIUS.md,
    alignItems: 'center',
    justifyContent: 'center',
  },
  tabLabel: {
    fontSize: 10.5,
    fontWeight: '800',
  },
  toastWrap: {
    position: 'absolute',
    left: SPACING.lg,
    right: SPACING.lg,
    borderRadius: RADIUS.lg,
    paddingHorizontal: SPACING.lg,
    paddingVertical: SPACING.md,
    zIndex: 999,
  },
  toastText: {
    fontSize: 13.5,
    fontWeight: '800',
    textAlign: 'center',
  },
});
