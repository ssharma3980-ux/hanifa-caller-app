package in.hanifa.caller;

import android.app.*;
import android.content.*;
import android.text.InputType;
import android.view.View;
import android.widget.*;
import java.net.*;
import javax.net.ssl.HttpsURLConnection;
import java.io.*;
import java.nio.charset.StandardCharsets;
import org.json.JSONObject;

final class Cloud {
    static void settings(Activity a,SharedPreferences prefs){
        EditText url=new EditText(a);url.setHint("https://your-school-server");
        url.setText(prefs.getString("server",""));
        url.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);
        new AlertDialog.Builder(a).setTitle("School Fee Desk")
          .setMessage("Use the verified school HTTPS server address only. Leave blank to disconnect.").setView(url)
          .setNegativeButton("Cancel",null).setPositiveButton("Save",(d,w)->{
            String base=url.getText().toString().trim().replaceAll("/+$","");
            if(!base.isEmpty()){
                try{
                    URI u=new URI(base);
                    if(!"https".equals(u.getScheme())||u.getHost()==null||u.getRawUserInfo()!=null||
                        !u.getRawPath().isEmpty()||u.getRawQuery()!=null||u.getRawFragment()!=null)throw new Exception();
                }catch(Exception e){Toast.makeText(a,"Use a valid HTTPS origin without a path",Toast.LENGTH_LONG).show();return;}
            }
            prefs.edit().putString("server",base).apply();
            Toast.makeText(a,base.isEmpty()?"Disconnected":"Server address saved",Toast.LENGTH_LONG).show();
          }).show();
    }
    private static String post(String endpoint,JSONObject body,String cookie) throws Exception{
        HttpsURLConnection c=(HttpsURLConnection)new URL(endpoint).openConnection();
        try{
            c.setInstanceFollowRedirects(false);c.setUseCaches(false);
            c.setConnectTimeout(10000);c.setReadTimeout(15000);c.setDoOutput(true);
            c.setRequestMethod("POST");c.setRequestProperty("X-Fee-Desk","1");
            c.setRequestProperty("Content-Type","application/json");
            if(cookie!=null)c.setRequestProperty("Cookie",cookie);
            byte[] bytes=body.toString().getBytes(StandardCharsets.UTF_8);
            c.setFixedLengthStreamingMode(bytes.length);
            try(OutputStream out=c.getOutputStream()){out.write(bytes);}
            if(c.getResponseCode()!=200)throw new IOException();
            if(cookie==null){
                String token=c.getHeaderField("Set-Cookie");
                if(token==null||!token.startsWith("desk="))throw new IOException();
                return token.split(";")[0];
            }
            try(BufferedReader r=new BufferedReader(new InputStreamReader(c.getInputStream(),StandardCharsets.UTF_8))){
                return r.readLine();
            }
        }finally{c.disconnect();}
    }
    static void send(Activity a,SharedPreferences prefs,JSONObject row,Runnable done){
        String base=prefs.getString("server","");
        if(base.isEmpty()){settings(a,prefs);return;}
        LinearLayout box=new LinearLayout(a);box.setOrientation(LinearLayout.VERTICAL);
        EditText login=new EditText(a),password=new EditText(a);
        login.setHint("Staff username");password.setHint("Password");
        password.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
        password.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        box.addView(login);box.addView(password);
        new AlertDialog.Builder(a).setTitle("Submit for review")
        .setMessage("Send "+row.optString("name")+", class, parent number, amount and date to "+base+"? No call is scheduled.")
        .setView(box).setNegativeButton("Cancel",null).setPositiveButton("Submit",(d,w)->{
            String username=login.getText().toString(),secret=password.getText().toString();
            password.setText("");
            ProgressDialog progress=ProgressDialog.show(a,null,"Submitting…",true,false);
            new Thread(()->{
                String token=null;int id=0;
                try{
                    token=post(base+"/login",new JSONObject().put("login",username).put("password",secret),null);
                    JSONObject body=new JSONObject(row.toString()).put("status",1).put("importKey",row.getString("key"));
                    id=new JSONObject(post(base+"/fees",body,token)).getInt("id");
                }catch(Exception ignored){}
                finally{if(token!=null)try{post(base+"/logout",new JSONObject(),token);}catch(Exception ignored){}}
                int result=id;
                a.runOnUiThread(()->{
                    if(result>0)try{
                        row.put("remote",result);prefs.edit().putString(row.getString("key"),row.toString()).apply();
                    }catch(Exception ignored){}
                    if(a.isFinishing()||a.isDestroyed())return;
                    progress.dismiss();
                    Toast.makeText(a,result>0?"Submitted for review":"Could not confirm submission. Check the server and login.",Toast.LENGTH_LONG).show();
                    done.run();
                });
            }).start();
        }).show();
    }
}
