package clumsyninjapatch;

import android.app.Activity;
import android.app.Application;
import android.app.NativeActivity;
import android.content.res.AssetFileDescriptor;
import android.os.Build;
import android.os.Bundle;
import android.util.Log;
import android.view.WindowManager;
import android.widget.Toast;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.channels.FileChannel;

// The game draws at the size of the whole display. Android keeps a full-screen window below a display
// cutout, so the picture was squeezed into that window and a touch landed above the finger.
// This lets the game window cover the cutout. clumsy-ninja-patch names it as the application class.
// A copy made with --data-inside also has the data file of the game: this class puts it into the folder where the game
// looks for it. Only the game may write there, so an installer on the phone cannot do it.
//
// Build (the result is CUTOUT_DEX in bin/clumsy-ninja-patch, base64):
//   javac --release 8 -cp "$ANDROID_HOME/platforms/android-36/android.jar" -d out src/clumsyninjapatch/*.java
//   d8 --release --min-api 21 --lib "$ANDROID_HOME/platforms/android-36/android.jar" --output out out/clumsyninjapatch/*.class
public class CutoutFullScreenApplication extends Application implements Application.ActivityLifecycleCallbacks {
	@Override
	public void onCreate() {
		super.onCreate();
		if (Build.VERSION.SDK_INT < 28 || getProcessName().equals(getPackageName())) unpackData();
		registerActivityLifecycleCallbacks(this);
	}

	// shortcut: the data takes its 157 MB twice, until the game itself reads it from the package
	private void unpackData() {
		AssetFileDescriptor inside;
		try {
			inside = getAssets().openFd("port/data.obb");
		} catch (IOException e) {
			return; // the usual copy has no data inside
		}
		String name = "main.13300053." + getPackageName() + ".obb";
		File file = new File(getObbDir(), name), part = new File(getObbDir(), name + ".part");
		try (AssetFileDescriptor data = inside) {
			long size = data.getLength();
			if (file.length() == size) return;
			try (FileInputStream in = data.createInputStream(); FileOutputStream out = new FileOutputStream(part)) {
				FileChannel from = in.getChannel();
				long start = data.getStartOffset(), done = 0;
				while (done < size) {
					long more = from.transferTo(start + done, size - done, out.getChannel());
					if (more <= 0) throw new IOException("the package ends too early");
					done += more;
				}
				out.getFD().sync();
			}
			if (!part.renameTo(file)) throw new IOException("cannot name " + file);
		} catch (IOException e) {
			Log.e("ClumsyNinjaPatch", "data file", e);
			part.delete();
			Toast.makeText(this, "The game data needs 160 MB of free storage.", Toast.LENGTH_LONG).show();
		}
	}

	@Override
	public void onActivityCreated(Activity activity, Bundle state) {
		if (Build.VERSION.SDK_INT >= 28 && activity instanceof NativeActivity) {
			WindowManager.LayoutParams attrs = activity.getWindow().getAttributes();
			attrs.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
			activity.getWindow().setAttributes(attrs);
		}
	}

	@Override
	public void onActivityStarted(Activity activity) {}

	@Override
	public void onActivityResumed(Activity activity) {}

	@Override
	public void onActivityPaused(Activity activity) {}

	@Override
	public void onActivityStopped(Activity activity) {}

	@Override
	public void onActivitySaveInstanceState(Activity activity, Bundle state) {}

	@Override
	public void onActivityDestroyed(Activity activity) {}
}
