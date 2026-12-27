package org.naturalmotion.NmgSystem;

import android.Manifest;
import android.app.Activity;
import android.app.PendingIntent;
import android.content.Context;
import android.content.pm.PackageManager;
import android.media.MediaScannerConnection;
import android.os.Build;
import android.util.Log;

/**
 * Local notifications, in place of the game's class of the same name: Android loads the first of two classes with one
 * name, and the dex file of this one comes first. The library of the game calls the methods with capital letters.
 * The game's own class cannot plan an alarm on Android 12 or later, and Android 8 or later drops what it shows.
 * An alarm must not load this class: without the library, its static part fails, and the next start of the game with it.
 * <p>
 * Build, with the receiver (the result is NOTIFICATION_DEX in bin/clumsy-ninja-patch, zlib and base64):
 * javac --release 11 -cp "$ANDROID_HOME/platforms/android-36/android.jar" -d out src/org/naturalmotion/NmgSystem/*.java
 * d8 --release --min-api 26 --lib "$ANDROID_HOME/platforms/android-36/android.jar" --output out out/org/naturalmotion/NmgSystem/*.class
 */
public class NmgNotification {
    private static final String TAG = "NmgNotification";

    private static native void onNativeInit(Class<?> self);

    private static native void LocalNotificationCallback(String id, String action, String payload, int state);

    private static native void PushNotificationCallback(String id, String action, String payload, int state);

    // never called, but the library stops the game when one of its four methods is missing
    public static native void SetDeviceTokenCallback(String token);

    static {
        onNativeInit(NmgNotification.class);
    }

    public static void Initialise(Activity activity) {}

    public static void Deinitialise(Activity activity) {}

    /** The game calls this after "yes" to its own question, and at each later start. One "no" to Android ends the question. */
    public static void ChangePushNotificationsEnabledState(Activity activity, boolean enabled) {
        String permission = Manifest.permission.POST_NOTIFICATIONS;
        if (enabled && Build.VERSION.SDK_INT >= 33 && activity.checkSelfPermission(permission) != PackageManager.PERMISSION_GRANTED && !activity.shouldShowRequestPermissionRationale(permission))
            activity.runOnUiThread(() -> activity.requestPermissions(new String[]{permission}, 0));
    }

    public static void ScheduleLocalNotification(Context context, String json, float seconds) {
        NmgNotificationReceiver.plan(context, json, seconds);
    }

    public static void CancelScheduledLocalNotification(Activity activity, String id) {
        NmgNotificationReceiver.cancel(activity, id);
    }

    public static void CancelAllScheduledLocalNotifications(Activity activity) {
        NmgNotificationReceiver.cancelAll(activity);
    }

    /** The start-up code of the game calls this after a tap on a notification. */
    public static void SafelyInvokeNotificationCallback(int type, Context context, String id, String action, String payload, int state) {
        try {
            if (type == 0) LocalNotificationCallback(id, action, payload, state);
            else if (type == 1) PushNotificationCallback(id, action, payload, state);
        } catch (Throwable e) {
            Log.w(TAG, "the game does not hear of the tap", e);
        }
    }

    // The servers for push messages are gone. Other classes of the game still name these methods.
    public static void ScheduleLocalNotification(Context context, String json, float seconds, PendingIntent intent) {}

    public static void SchedulePushNotification(Context context, String id, String message, String action, String sound, int badge, String data) {}

    public static void SetDeviceToken(String token) {}

    // Android puts the mark on the icon by itself
    public static void SetBadgeNumber(Activity activity, int number) {}

    public static int GetBadgeNumber(Context context) {
        return 0;
    }

    public static boolean GetBadgingSupported(Context context) {
        return false;
    }

    /**
     * Shows a saved photo in the gallery. The patched NmgCamera.SaveImageToCameraRoll calls this. It can only call a
     * method whose name is already in the dex file of the game, and nothing uses this one any more.
     */
    public static void RemoveLocalNotificationFromScheduledList(Context context, String photo) {
        MediaScannerConnection.scanFile(context, new String[]{photo}, null, null);
    }
}
