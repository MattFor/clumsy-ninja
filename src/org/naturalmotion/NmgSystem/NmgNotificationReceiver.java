package org.naturalmotion.NmgSystem;

import android.app.*;
import android.content.*;
import android.content.res.Resources;
import android.net.Uri;
import android.util.Log;

import org.json.JSONObject;

import java.util.HashSet;
import java.util.Set;

/** Plans the reminders, shows them, and plans them all again after a restart of the phone or an update of the game. */
public class NmgNotificationReceiver extends BroadcastReceiver {
    private static final String TAG = "NmgNotification", PLANNED = "ScheduledLocalJsons", CHANNEL = "reminders";

    @Override
    public void onReceive(Context context, Intent intent) {
        String action = String.valueOf(intent.getAction());
        if (action.equals(Intent.ACTION_BOOT_COMPLETED) || action.equals(Intent.ACTION_MY_PACKAGE_REPLACED)) planAgain(context);
        else if (intent.hasExtra("id")) show(context, intent.getStringExtra("id"));
    }

    static void plan(Context context, String json, float seconds) {
        try {
            JSONObject planned = new JSONObject(json);
            if (!planned.has("timestamp")) planned.put("timestamp", Long.toString(System.currentTimeMillis() + (long) (seconds * 1000)));
            String id = planned.getString("id");
            Set<String> all = planned(context);
            all.removeIf(other -> id.equals(id(other)));
            all.add(planned.toString());
            save(context, all);
            // not exact: an exact alarm needs one more permission, and a reminder can be some minutes late
            context.getSystemService(AlarmManager.class).setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, planned.getLong("timestamp"), alarm(context, id));
        } catch (Exception e) {
            Log.e(TAG, "not planned", e);
        }
    }

    static void cancel(Context context, String id) {
        Set<String> all = planned(context);
        all.removeIf(other -> id.equals(id(other)));
        save(context, all);
        context.getSystemService(AlarmManager.class).cancel(alarm(context, id));
    }

    static void cancelAll(Context context) {
        for (String json : planned(context)) context.getSystemService(AlarmManager.class).cancel(alarm(context, id(json)));
        save(context, new HashSet<>());
        context.getSystemService(NotificationManager.class).cancelAll();
    }

    /** Android forgets all alarms at a restart of the phone. */
    private static void planAgain(Context context) {
        for (String json : planned(context)) plan(context, json, 0);
    }

    private static void show(Context context, String id) {
        for (String json : planned(context)) if (id.equals(id(json))) show(context, id, json);
    }

    private static void show(Context context, String id, String json) {
        try {
            Set<String> rest = planned(context);
            rest.remove(json);
            save(context, rest);
            JSONObject planned = new JSONObject(json);
            NotificationManager manager = context.getSystemService(NotificationManager.class);
            manager.createNotificationChannel(new NotificationChannel(CHANNEL, "Reminders", NotificationManager.IMPORTANCE_DEFAULT));
            Intent game = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
            // the game takes the action from the extra when the intent has none
            game.setAction(null).setData(address(id)).setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            game.putExtra("intentAction", action(context)).putExtra("id", id).putExtra("payload", planned.optString("payload"));
            Resources resources = context.getResources();
            int icon = context.getApplicationInfo().icon;
            int small = resources.getIdentifier("notification_icon_small", "drawable", resources.getResourcePackageName(icon));
            String text = planned.optString("message");
            // one tag for all, as in the game: a new reminder takes the place of the one before it
            manager.notify("NM", 0, new Notification.Builder(context, CHANNEL).setSmallIcon(small != 0 ? small : icon)
                    .setContentTitle(context.getApplicationInfo().loadLabel(context.getPackageManager())).setContentText(text)
                    .setStyle(new Notification.BigTextStyle().bigText(text)).setAutoCancel(true)
                    .setContentIntent(PendingIntent.getActivity(context, 0, game, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE)).build());
        } catch (Exception e) {
            Log.e(TAG, "not shown", e);
        }
    }

    private static Uri address(String id) {
        return Uri.parse("id://" + Uri.encode(id));
    }

    private static String action(Context context) {
        return context.getPackageName() + ".intent.action.LOCAL_NOTIFICATION";
    }

    private static PendingIntent alarm(Context context, String id) {
        Intent intent = new Intent(action(context), address(id), context, NmgNotificationReceiver.class);
        return PendingIntent.getBroadcast(context, 0, intent.putExtra("id", id), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    private static SharedPreferences store(Context context) {
        return context.getSharedPreferences(TAG, Context.MODE_PRIVATE);
    }

    private static Set<String> planned(Context context) {
        return new HashSet<>(store(context).getStringSet(PLANNED, new HashSet<>()));
    }

    private static void save(Context context, Set<String> all) {
        store(context).edit().putStringSet(PLANNED, all).commit();
    }

    private static String id(String json) {
        try {
            return new JSONObject(json).optString("id");
        } catch (Exception e) {
            return "";
        }
    }
}
