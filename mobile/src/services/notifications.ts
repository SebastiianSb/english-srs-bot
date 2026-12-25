import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';
import { ScheduleItem } from '../types/api';
import { NotificationPrefs } from './storage';

const REMINDER_DEFS: {
  key: keyof Omit<NotificationPrefs, 'enabled'>;
  bogotaHour: number;
  bogotaMinute: number;
  title: string;
  body: string;
}[] = [
  {
    key: 'quiz7am',
    bogotaHour: 7,
    bogotaMinute: 0,
    title: 'Contextual Recall Quiz',
    body: '10 quick MCQs are ready to kick off your C1 streak.',
  },
  {
    key: 'review8am',
    bogotaHour: 8,
    bogotaMinute: 0,
    title: 'Early Spaced Review',
    body: 'Warm up retrieval-first recall before new vocabulary.',
  },
  {
    key: 'new9am',
    bogotaHour: 9,
    bogotaMinute: 0,
    title: 'Daily C1 / Street Session',
    body: '3 fresh context-matched terms ready for 7 quick steps.',
  },
  {
    key: 'read1020am',
    bogotaHour: 10,
    bogotaMinute: 20,
    title: 'Morning Context Reading',
    body: 'Deep article + HVPT audio + 3 comprehension checks.',
  },
  {
    key: 'listen2pm',
    bogotaHour: 14,
    bogotaMinute: 0,
    title: 'Listening-First Challenge',
    body: 'Train your ear before revealing the transcript.',
  },
  {
    key: 'review310pm',
    bogotaHour: 15,
    bogotaMinute: 10,
    title: 'Afternoon FSRS Review',
    body: 'Lock in today’s terms with active recall.',
  },
  {
    key: 'review6pm',
    bogotaHour: 18,
    bogotaMinute: 0,
    title: 'Evening Spaced Review',
    body: '6:00 PM retrieval-first recall to wrap up your weekday streak.',
  },
];

// America/Bogota is always UTC-5 (no DST). Convert to device local hour/minute.
function bogotaToLocalTime(bogotaHour: number, bogotaMinute: number): { hour: number; minute: number } {
  const localOffsetMin = -new Date().getTimezoneOffset(); // e.g. -300 for UTC-5
  const bogotaOffsetMin = -300;
  const deltaMin = localOffsetMin - bogotaOffsetMin;
  const total = ((bogotaHour * 60 + bogotaMinute + deltaMin) % 1440 + 1440) % 1440;
  return { hour: Math.floor(total / 60), minute: total % 60 };
}

const ANDROID_CHANNEL_ID = 'study-reminders-v2';

async function ensureAndroidChannel(): Promise<void> {
  if (Platform.OS !== 'android') return;
  try {
    await Notifications.deleteNotificationChannelAsync('study-reminders');
  } catch {
    // ignore if old channel didn't exist
  }
  await Notifications.setNotificationChannelAsync(ANDROID_CHANNEL_ID, {
    name: 'Study Reminders',
    importance: Notifications.AndroidImportance.HIGH,
    sound: 'default',
    enableVibrate: true,
    vibrationPattern: [0, 250, 150, 250],
  });
}

export function configureNotificationHandler(): void {
  if (Platform.OS === 'web') return;
  Notifications.setNotificationHandler({
    handleNotification: async () => ({
      shouldPlaySound: true,
      shouldSetBadge: false,
      shouldShowBanner: true,
      shouldShowList: true,
    }),
  });
}

export async function syncLocalNotifications(
  prefs: NotificationPrefs,
  promptIfMissing = true,
  dynamicEntries?: ScheduleItem[],
): Promise<boolean> {
  if (Platform.OS === 'web') return false;

  await Notifications.cancelAllScheduledNotificationsAsync();
  if (!prefs.enabled) return true;

  const perm = await Notifications.getPermissionsAsync();
  let granted = perm.granted;
  if (!granted && promptIfMissing) {
    const req = await Notifications.requestPermissionsAsync();
    granted = req.granted;
  }
  if (!granted) return false;

  await ensureAndroidChannel();

  if (dynamicEntries && dynamicEntries.length > 0) {
    const seen = new Set<string>();
    for (const ent of dynamicEntries) {
      if (ent.enabled === false) continue;
      if (typeof ent.hour !== 'number' || typeof ent.minute !== 'number') continue;
      const dedupeKey = `${ent.hour}:${ent.minute}`;
      if (seen.has(dedupeKey)) continue;
      seen.add(dedupeKey);
      const { hour, minute } = bogotaToLocalTime(ent.hour, ent.minute);
      await Notifications.scheduleNotificationAsync({
        content: {
          title: ent.label || 'English SRS Study Reminder',
          body: `${ent.cmd || '/review'} · ${ent.note || 'Scheduled session ready'}`,
          sound: 'default',
        },
        trigger: {
          type: Notifications.SchedulableTriggerInputTypes.DAILY,
          hour,
          minute,
          ...(Platform.OS === 'android' ? { channelId: ANDROID_CHANNEL_ID } : {}),
        },
      });
    }
    return true;
  }

  for (const item of REMINDER_DEFS) {
    if (!prefs[item.key]) continue;
    const { hour, minute } = bogotaToLocalTime(item.bogotaHour, item.bogotaMinute);
    await Notifications.scheduleNotificationAsync({
      content: {
        title: item.title,
        body: item.body,
        sound: 'default',
      },
      trigger: {
        type: Notifications.SchedulableTriggerInputTypes.DAILY,
        hour,
        minute,
        ...(Platform.OS === 'android' ? { channelId: ANDROID_CHANNEL_ID } : {}),
      },
    });
  }
  return true;
}

export async function sendTestNotification(): Promise<{ ok: boolean; message: string }> {
  if (Platform.OS === 'web') {
    return { ok: false, message: 'Test notifications work on iOS and Android devices.' };
  }

  const perm = await Notifications.getPermissionsAsync();
  let granted = perm.granted;
  if (!granted) {
    const req = await Notifications.requestPermissionsAsync();
    granted = req.granted;
  }
  if (!granted) {
    return { ok: false, message: 'Notification permission denied by device.' };
  }

  await ensureAndroidChannel();

  await Notifications.scheduleNotificationAsync({
    content: {
      title: 'English SRS · Preview Reminder',
      body: 'Read-only test: your daily study reminders will appear like this (no changes made to your SRS bank).',
      sound: 'default',
    },
    trigger: {
      type: Notifications.SchedulableTriggerInputTypes.TIME_INTERVAL,
      seconds: 2,
      repeats: false,
      ...(Platform.OS === 'android' ? { channelId: ANDROID_CHANNEL_ID } : {}),
    },
  });

  return { ok: true, message: 'Test notification scheduled in 2s. You can lock or minimize the app to preview it.' };
}

export { REMINDER_DEFS };
