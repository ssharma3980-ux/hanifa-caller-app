package in.hanifa.caller;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.provider.ContactsContract;
import android.text.Editable;
import android.text.InputFilter;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public final class MainActivity extends Activity {
    private static final int PICK = 10, CALL = 11;
    private static final int GREEN = 0xff08634f, DARK = 0xff173c34;
    private EditText input;
    private Button call, dial;
    private TextView preview, status;
    private LinearLayout panel;
    private String pending;
    private boolean launching;

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    private void add(View view, int margin) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.topMargin = dp(margin);
        panel.addView(view, params);
    }

    private TextView label(String text, int size, int color) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextColor(color);
        view.setTextSize(size);
        add(view, 14);
        return view;
    }

    private Button button(String title, boolean primary, View.OnClickListener listener) {
        Button b = new Button(this);
        b.setText(title);
        b.setAllCaps(false);
        b.setTextSize(17);
        b.setTextColor(primary ? Color.WHITE : GREEN);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(primary ? GREEN : 0xffdcefe6);
        bg.setCornerRadius(dp(14));
        b.setBackground(bg);
        b.setMinHeight(dp(54));
        b.setOnClickListener(listener);
        add(b, 12);
        return b;
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        ScrollView scroll = new ScrollView(this);
        panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(24),dp(44),dp(24),dp(42));
        scroll.addView(panel);
        scroll.setOnApplyWindowInsetsListener((v, insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                         insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            return insets;
        });
        setContentView(scroll);
        label("HANIFA SCHOOL   /   BORSAD", 14, GREEN);
        button("Fee register  ·  Scan photo or PDF",false,v -> startActivity(new Intent(this,Register.class)));
        label("Call a parent", 32, DARK);
        label("Choose a contact or enter one number. Check the number before calling.", 16, DARK);
        input = new EditText(this);
        input.setHint("Parent mobile number");
        input.setInputType(InputType.TYPE_CLASS_PHONE);
        input.setSingleLine(true);
        input.setFilters(new InputFilter[]{new InputFilter.LengthFilter(32)});
        input.setTextSize(22);
        input.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        add(input,18);
        button("Choose from contacts",false,v -> chooseContact());
        preview = label("",21,DARK);
        call = button("Call parent",true,v -> callNow());
        dial = button("Open dialer instead",false,v -> launch(Intent.ACTION_DIAL,number()));
        status = label("",15,GREEN);
        label("Use your active SIM and speak directly. Normal carrier charges may apply. Your phone may ask you to choose a SIM.",14,DARK);
        input.addTextChangedListener(new TextWatcher() {
            public void onTextChanged(CharSequence s,int start,int before,int count) {}
            public void beforeTextChanged(CharSequence s,int start,int count,int after) {}
            public void afterTextChanged(Editable s) { status.setText(""); update(); }
        });
        // A website may only prefill. Never initiate a call from an incoming intent.
        Uri uri = getIntent().getData();
        if (Intent.ACTION_VIEW.equals(getIntent().getAction()) && uri!=null &&
            "hanifacaller".equals(uri.getScheme()) && "number".equals(uri.getHost()) &&
            uri.getQuery()==null && uri.getFragment()==null && uri.getPathSegments().size()==1) {
            input.setText(Phone.normalize(uri.getLastPathSegment()));
        }
        update();
    }

    private String number() { return Phone.normalize(input.getText().toString()); }

    private void update() {
        String n = number();
        preview.setText(n.isEmpty() ? "10 mobile digits or +country code" : n);
        boolean ready = !n.isEmpty() && !launching && pending==null;
        call.setEnabled(ready);
        dial.setEnabled(ready);
        call.setAlpha(ready ? 1f : .45f);
        dial.setAlpha(ready ? 1f : .45f);
    }

    private void chooseContact() {
        try {
            startActivityForResult(new Intent(Intent.ACTION_PICK,
                ContactsContract.CommonDataKinds.Phone.CONTENT_URI),PICK);
        } catch (ActivityNotFoundException | SecurityException e) {
            status.setText("Contacts unavailable. Enter a number manually.");
        }
    }

    @Override protected void onActivityResult(int code,int result,Intent data) {
        super.onActivityResult(code,result,data);
        if (code!=PICK || result!=RESULT_OK || data==null || data.getData()==null) return;
        input.setText("");
        Uri uri=data.getData();
        if (!"content".equals(uri.getScheme()) || !ContactsContract.AUTHORITY.equals(uri.getAuthority())) {
            status.setText("Enter this contact manually.");
            return;
        }
        try (Cursor c=getContentResolver().query(uri,
                new String[]{ContactsContract.CommonDataKinds.Phone.NUMBER},null,null,null)) {
            if (c!=null && c.moveToFirst()) input.setText(Phone.normalize(c.getString(0)));
        } catch (RuntimeException ignored) { /* allow manual entry below */ }
        if (number().isEmpty()) status.setText("Cannot read that number. Please enter it manually.");
    }

    private void callNow() {
        String n=number();
        if (launching || pending!=null || n.isEmpty()) return;
        if (checkSelfPermission(Manifest.permission.CALL_PHONE)==PackageManager.PERMISSION_GRANTED) {
            launch(Intent.ACTION_CALL,n);
        } else {
            pending=n;
            update();
            requestPermissions(new String[]{Manifest.permission.CALL_PHONE},CALL);
        }
    }

    @Override public void onRequestPermissionsResult(int code,String[] permissions,int[] grants) {
        super.onRequestPermissionsResult(code,permissions,grants);
        if (code!=CALL) return;
        String target=pending;
        pending=null;
        update();
        if (grants.length==1 && grants[0]==PackageManager.PERMISSION_GRANTED) {
            if (target!=null && target.equals(number())) launch(Intent.ACTION_CALL,target);
        } else status.setText("Direct calling needs Phone permission. You can still use Open dialer instead.");
    }

    private void launch(String action,String n) {
        if (launching || n.isEmpty() || !n.equals(number())) return;
        launching=true;
        update();
        try {
            startActivity(new Intent(action,Uri.fromParts("tel",n,null)));
        } catch (SecurityException | ActivityNotFoundException e) {
            launching=false;
            update();
            status.setText("Unable to start this action. Check the SIM and phone app.");
        }
    }

    @Override protected void onResume() {
        super.onResume();
        launching=false;
        update();
    }
}
