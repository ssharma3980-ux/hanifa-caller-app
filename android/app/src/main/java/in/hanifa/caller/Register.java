package in.hanifa.caller;

import android.app.*;
import android.os.Bundle;
import android.content.*;
import android.view.*;
import android.widget.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.text.InputType;
import org.json.*;
import java.time.*;
import java.util.*;

public final class Register extends Activity {
    private static final int GREEN=0xff08634f,INK=0xff163c33;
    private LinearLayout panel;
    private ScrollView scroll;
    private SharedPreferences prefs;
    private List<FeeRow> queue=new ArrayList<>();
    private boolean scanning;
    private String message="";

    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private void add(View v){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);
        p.topMargin=dp(10);panel.addView(v,p);
    }
    private TextView text(String value,int size){
        TextView v=new TextView(this);v.setText(value);v.setTextSize(size);v.setTextColor(INK);
        add(v);return v;
    }
    private void button(String label,boolean primary,Runnable action){
        Button b=new Button(this);b.setText(label);b.setAllCaps(false);
        GradientDrawable bg=new GradientDrawable();
        bg.setColor(primary?GREEN:0xffddede4);bg.setCornerRadius(dp(14));
        b.setBackground(bg);b.setTextColor(primary?0xffffffff:GREEN);b.setMinHeight(dp(50));
        b.setOnClickListener(v->action.run());add(b);
    }
    private EditText field(String label,String value,int type){
        text(label,14);
        EditText e=new EditText(this);e.setSingleLine();e.setInputType(type);
        e.setText(value);e.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);add(e);return e;
    }
    private void clear(String title){
        panel.removeAllViews();scroll.scrollTo(0,0);
        text("HANIFA SCHOOL    /    ACCOUNTS",13).setTextColor(GREEN);
        text(title,29);
    }
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        prefs=getSharedPreferences("fees",MODE_PRIVATE);
        scroll=new ScrollView(this);panel=new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);panel.setPadding(dp(20),dp(32),dp(20),dp(52));
        scroll.addView(panel);setContentView(scroll);
        scroll.setOnApplyWindowInsetsListener((v,i)->{
            v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),
                i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());return i;});
        home();
    }
    private void home(){
        clear("Fee register");
        text("Saved on this phone. Automatic calls require the school server and Exotel. Local entries never call on their own.",14);
        if(!message.isEmpty())text(message,16).setTextColor(GREEN);
        if(scanning){text("Reading the document…",19);add(new ProgressBar(this));return;}
        if(!queue.isEmpty())button("Review "+queue.size()+" remaining",true,()->form(queue.get(0),true));
        else button("Scan photo or PDF",true,this::choose);
        button("+  Enter one fee",false,()->form(new FeeRow(""),false));
        button("Connect to school server",false,()->Cloud.settings(this,prefs));
        text("Use upright printed rows, for example Name  8A  Mobile  Amount  DD/MM/YYYY. Up to 10 pages or 15 MB. Check each field against the original.",13);
        List<JSONObject> rows=new ArrayList<>();
        for(Map.Entry<String,?> e:prefs.getAll().entrySet())if(e.getKey().startsWith("fee-")){
            try{rows.add(new JSONObject((String)e.getValue()));}catch(Exception ignored){}
        }
        rows.sort(Comparator.comparing(o->o.optString("date")));
        String today=LocalDate.now(ZoneId.of("Asia/Kolkata")).toString();
        text("Saved records  ·  "+rows.size(),20);
        for(JSONObject row:rows){
            String key=row.optString("key"),date=row.optString("date");
            boolean paid=row.optBoolean("paid");
            String tag=paid?"Paid":date.equals(today)?"Due today":date.compareTo(today)<0?"Overdue":"Upcoming";
            text(row.optString("name")+"  ·  "+row.optString("grade"),19);
            text(tag+"   ·   ₹"+row.optString("amount")+"   ·   "+date,15);
            if(!paid){
                button("Review call   "+row.optString("phone"),true,()->startActivity(
                    new Intent(this,MainActivity.class).setAction(Intent.ACTION_VIEW)
                        .setData(Uri.parse("hanifacaller://number/"+row.optString("phone")))));
                if(!row.has("remote"))button("Submit for school review",false,()->Cloud.send(this,prefs,row,this::home));
                else text("Submitted to server · #"+row.optString("remote")+" · Approval and scheduling in Fee Desk",14);
                button("Mark paid locally",false,()->confirm("This only updates the phone. Also mark paid in the school server to stop scheduled calls.",()->{
                    try{row.put("paid",true);prefs.edit().putString(key,row.toString()).apply();home();}catch(JSONException ignored){}
                }));
            }else text(row.optString("phone"),15);
            button("Remove local record",false,()->confirm("Remove this copy from the phone? This does not cancel server calls.",()->{prefs.edit().remove(key).apply();home();}));
        }
    }
    private void confirm(String msg,Runnable action){
        new AlertDialog.Builder(this).setMessage(msg).setNegativeButton("Cancel",null)
            .setPositiveButton("Confirm",(d,w)->action.run()).show();
    }
    private void choose(){
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE);
        i.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"image/*","application/pdf"});
        try{startActivityForResult(i,3);}catch(ActivityNotFoundException ex){message="Choose manual entry on this phone.";home();}
    }
    @Override protected void onActivityResult(int code,int result,Intent data){
        super.onActivityResult(code,result,data);
        if(code!=3||result!=RESULT_OK||data==null||data.getData()==null)return;
        scanning=true;message="";home();
        new Thread(()->{
            try{
                List<FeeRow> found=Scan.read(getContentResolver(),data.getData(),getCacheDir());
                runOnUiThread(()->{
                    if(isDestroyed()||isFinishing())return;
                    scanning=false;queue=found;
                    message=found.size()+" possible rows. Check for missed or misread numbers.";
                    if(found.isEmpty())home();else form(found.get(0),true);
                });
            }catch(Exception ex){runOnUiThread(()->{scanning=false;message="Could not read this file. Try a smaller, upright image or enter manually.";home();});}
        }).start();
    }
    private void form(FeeRow row,boolean scanned){
        clear(scanned?"Check row · "+queue.size()+" left":"New fee");
        if(scanned)text("Compare with the original document before saving.\n"+row.source,15);
        EditText student=field("Student",row.name,1);
        EditText grade=field("Class",row.grade,1);
        EditText number=field("Parent mobile",row.phone,InputType.TYPE_CLASS_PHONE);
        EditText amount=field("Fee in whole rupees",row.amount,InputType.TYPE_CLASS_NUMBER);
        EditText date=field("Due date · YYYY-MM-DD",row.date,1);
        button("Save checked record",true,()->{
            String n=Phone.normalize(number.getText().toString()),name=student.getText().toString().trim(),
                group=grade.getText().toString().trim(),day=date.getText().toString().trim();
            if(n.isEmpty()){number.setError("Check number");return;}
            if(name.isEmpty()||name.length()>60){student.setError("Enter 1–60 characters");return;}
            if(group.isEmpty()||group.length()>12){grade.setError("Enter 1–12 characters");return;}
            int fee;
            try{fee=Integer.parseInt(amount.getText().toString());if(fee<1||fee>9999999)throw new NumberFormatException();}
            catch(Exception e){amount.setError("Enter 1 to 9999999");return;}
            try{int year=LocalDate.parse(day).getYear();if(year<2000||year>2100)throw new IllegalArgumentException();}
            catch(Exception e){date.setError("Use YYYY-MM-DD");return;}
            String key="fee-"+UUID.nameUUIDFromBytes((name+"|"+group+"|"+n+"|"+day+"|"+fee).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            if(prefs.contains(key)){Toast.makeText(this,"Already saved",Toast.LENGTH_SHORT).show();return;}
            try{
                JSONObject o=new JSONObject().put("key",key).put("name",name).put("grade",group).put("phone",n).put("amount",fee).put("date",day);
                prefs.edit().putString(key,o.toString()).apply();message="Saved locally. No call placed.";next(scanned);
            }catch(JSONException ignored){}
        });
        if(scanned)button("Skip this row",false,()->next(true));
        button("Return to register",false,this::home);
    }
    private void next(boolean scanned){
        if(scanned)queue.remove(0);
        if(scanned&&!queue.isEmpty())form(queue.get(0),true);else home();
    }
}
