package com.gta6.ifruit;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Typeface;
import android.util.AttributeSet;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Standby-only, read-only instrument panel. All bearings are relative to the player. */
public final class DriveDashboard extends LinearLayout {
    private static final int MINT = 0xff7bf4cf;
    private final TextView speed, units, distance, caption;
    private final android.content.SharedPreferences prefs;
    private boolean miles;
    private final Pointer pointer;
    private Handset.Drive current;

    public DriveDashboard(Context context, AttributeSet attrs) {
        super(context, attrs);
        prefs = context.getSharedPreferences("ifruit", Context.MODE_PRIVATE);
        miles = prefs.getBoolean("drive_miles", false);
        setOnClickListener(v -> {
            miles = !miles;
            prefs.edit().putBoolean("drive_miles", miles).apply();
            render(current);
        });
        setFocusable(true);
        setGravity(Gravity.CENTER);
        setOrientation(HORIZONTAL);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);
        LinearLayout left = column(.85f);
        speed = label(left, 38, MINT);
        units = label(left, 14, 0xffdbd4f3);
        pointer = new Pointer(context);
        addView(pointer, new LayoutParams(0, 0, .65f));
        LinearLayout right = column(1.35f);
        distance = label(right, 32, 0xfffcfaff);
        caption = label(right, 16, 0xffdbd4f3);
    }

    private LinearLayout column(float weight) {
        LinearLayout box = new LinearLayout(getContext());
        box.setOrientation(VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        addView(box, new LayoutParams(0, LayoutParams.MATCH_PARENT, weight));
        return box;
    }

    private TextView label(LinearLayout box, int max, int color) {
        TextView text = new TextView(getContext());
        text.setGravity(Gravity.CENTER);
        text.setMaxLines(1);
        text.setIncludeFontPadding(false);
        text.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        text.setTextColor(color);
        text.setAutoSizeTextTypeUniformWithConfiguration(10, max, 1, TypedValue.COMPLEX_UNIT_SP);
        box.addView(text, new LayoutParams(LayoutParams.MATCH_PARENT, 0, max > 20 ? 2 : 1));
        return text;
    }

    @Override protected void onMeasure(int w, int h) {
        float density = getResources().getDisplayMetrics().density;
        int width = Math.min(MeasureSpec.getSize(w), Math.round(610 * density));
        boolean wide = width >= 450 * density;
        int height = Math.round((wide ? 114 : 86) * density);
        int pad = Math.round((wide ? 16 : 10) * density);
        setPadding(pad, pad, pad, pad);
        pointer.getLayoutParams().height = height - 2 * pad;
        super.onMeasure(MeasureSpec.makeMeasureSpec(width, MeasureSpec.EXACTLY),
                MeasureSpec.makeMeasureSpec(height, MeasureSpec.EXACTLY));
    }

    boolean present() { return current != null; }

    boolean update(Handset.Drive reading) {
        boolean changed = present() != (reading != null);
        if (current == reading) return false;
        current = reading;
        if (reading == null) {
            if (changed) {
                setContentDescription(null);
                speed.setText("");
                distance.setText("");
                caption.setText("");
                pointer.point(Double.NaN);
            }
        } else {
            render(reading);
        }
        return changed;
    }

    private void render(Handset.Drive reading) {
        if (reading == null) return;
        Handset.Drive.Display d = new Handset.Drive.Display(reading, miles);
        if (!d.speed.contentEquals(speed.getText())) speed.setText(d.speed);
        if (!d.units.contentEquals(units.getText())) units.setText(d.units);
        if (!d.distance.contentEquals(distance.getText())) distance.setText(d.distance);
        if (!d.caption.contentEquals(caption.getText())) caption.setText(d.caption);
        pointer.point(d.bearing);
        String description = d.description + (miles ? ". Tap for kilometres" : ". Tap for miles");
        if (!description.equals(getContentDescription())) setContentDescription(description);
    }

    private static final class Pointer extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path arrow = new Path();
        private double angle = Double.NaN;

        Pointer(Context context) {
            super(context);
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
            arrow.moveTo(0, -32);
            arrow.lineTo(21, 23);
            arrow.lineTo(0, 14);
            arrow.lineTo(-21, 23);
            arrow.close();
        }

        void point(double degrees) {
            if (Double.compare(angle, degrees) == 0) return;
            angle = degrees;
            invalidate();
        }

        @Override protected void onDraw(Canvas canvas) {
            float scale = Math.min(getWidth(), getHeight()) / 100f;
            canvas.save();
            canvas.translate(getWidth() / 2f, getHeight() / 2f);
            canvas.scale(scale, scale);
            paint.setColor(0xff322e51);
            canvas.drawCircle(0, 0, 46, paint);
            paint.setColor(MINT);
            if (Double.isFinite(angle)) {
                canvas.rotate((float) angle);
                canvas.drawPath(arrow, paint);
            } else {
                canvas.drawCircle(0, 0, 9, paint);
            }
            canvas.restore();
        }
    }
}
