package dev.motion.receiver;

import android.os.SystemClock;
import android.view.InputDevice;
import android.view.InputEvent;
import android.view.MotionEvent;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

/** Runs from app_process as the ADB shell user. */
final class Touch {
    private final Object input;
    private final Method inject;
    private final Object displays;
    private final Method getDisplayInfo;
    private final Field logicalWidth;
    private final Field logicalHeight;
    private final Field rotation;
    private final MotionEvent.PointerProperties[] properties = {new MotionEvent.PointerProperties()};
    private final MotionEvent.PointerCoords[] coordinates = {new MotionEvent.PointerCoords()};
    private int width;
    private int height;
    private int displayRotation = -1;
    private long nextDisplayCheck;
    private boolean down;
    private long downTime;
    private float x;
    private float y;

    Touch() throws ReflectiveOperationException {
        Class<?> manager;
        try {
            manager = Class.forName("android.hardware.input.InputManagerGlobal");
        } catch (ClassNotFoundException ignored) {
            manager = Class.forName("android.hardware.input.InputManager");
        }
        input = manager.getMethod("getInstance").invoke(null);
        inject = manager.getMethod("injectInputEvent", InputEvent.class, int.class);

        Class<?> displayManager = Class.forName("android.hardware.display.DisplayManagerGlobal");
        displays = displayManager.getMethod("getInstance").invoke(null);
        getDisplayInfo = displayManager.getMethod("getDisplayInfo", int.class);
        Class<?> info = Class.forName("android.view.DisplayInfo");
        logicalWidth = info.getField("logicalWidth");
        logicalHeight = info.getField("logicalHeight");
        rotation = info.getField("rotation");
        properties[0].id = 0;
        properties[0].toolType = MotionEvent.TOOL_TYPE_FINGER;
        coordinates[0].size = 1;
        updateDisplay(SystemClock.uptimeMillis());
    }

    void sample(int nx, int ny, boolean pressed, long now) throws ReflectiveOperationException {
        if (!pressed) {
            release(now);
            return;
        }
        if (now >= nextDisplayCheck) updateDisplay(now);
        float nextX = nx * ((width - 1) / 65535f);
        float nextY = ny * ((height - 1) / 65535f);
        if (!down) {
            x = nextX;
            y = nextY;
            downTime = now;
            event(MotionEvent.ACTION_DOWN, now, 1);
            down = true;
        } else if (nextX != x || nextY != y) {
            x = nextX;
            y = nextY;
            event(MotionEvent.ACTION_MOVE, now, 0);
        }
    }

    void release(long now) throws ReflectiveOperationException {
        if (down) {
            event(MotionEvent.ACTION_UP, now, 1);
            down = false;
        }
    }

    private void updateDisplay(long now) throws ReflectiveOperationException {
        Object info = getDisplayInfo.invoke(displays, 0);
        if (info == null) throw new IllegalStateException("Default display unavailable");
        int newWidth = logicalWidth.getInt(info);
        int newHeight = logicalHeight.getInt(info);
        int newRotation = rotation.getInt(info);
        if (newWidth != width || newHeight != height || newRotation != displayRotation) {
            release(now);
        }
        width = newWidth;
        height = newHeight;
        displayRotation = newRotation;
        if (width <= 0 || height <= 0) throw new IllegalStateException("Invalid display size");
        nextDisplayCheck = now + 1000;
    }

    private void event(int action, long now, int mode) throws ReflectiveOperationException {
        MotionEvent.PointerCoords point = coordinates[0];
        point.x = x;
        point.y = y;
        point.pressure = action == MotionEvent.ACTION_UP ? 0 : 1;
        MotionEvent motion = MotionEvent.obtain(downTime, now, action, 1, properties, coordinates,
                0, 0, 1, 1, 0, 0, InputDevice.SOURCE_TOUCHSCREEN, 0);
        try {
            if (!Boolean.TRUE.equals(inject.invoke(input, motion, mode))) {
                throw new IllegalStateException("Touch injection rejected (action " + action + ")");
            }
        } finally {
            motion.recycle();
        }
    }
}
