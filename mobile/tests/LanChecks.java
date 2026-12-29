package cn.memory4k.lab;

import android.app.Instrumentation;
import android.os.Bundle;
import android.net.Uri;
import org.json.*;
import java.io.*;
import java.security.MessageDigest;
import static cn.memory4k.lab.Lab.*;

public class LanChecks extends Instrumentation {
    @Override public void onCreate(Bundle b){super.onCreate(b);start();}
    @Override public void onStart(){
        Bundle result=new Bundle();
        try{
            File image=new File(getTargetContext().getExternalFilesDir(null),"code.png");
            String code=Scanner.decodeImage(getTargetContext(),Uri.fromFile(image));
            image.delete();
            String mode=code.split("\\|")[1];
            JSONObject data=obj("format","memory4k-1","persona","测试安卓","memory","手机回传🌱","cap",4096,"key","NEVER_SEND");
            String[] fields=code.split("\\|");
            fields[4]=fields[4].charAt(0)=='a'?"b"+fields[4].substring(1):"a"+fields[4].substring(1);
            boolean rejected=false;
            try{Transfer.exchange(obj("code",String.join("|",fields),"payload",data),input->{throw new AssertionError("certificate mismatch");});}
            catch(IllegalArgumentException e){rejected=e.getMessage().contains("身份");}
            if(!rejected)throw new AssertionError("expected wrong pin to fail at TLS");
            JSONObject value=Transfer.exchange(obj("code",code,"payload",data),input->{
                MessageDigest digest=MessageDigest.getInstance("SHA-256");
                byte[] buffer=new byte[1024*1024];long total=0;int n;
                while((n=input.read(buffer))!=-1){total+=n;digest.update(buffer,0,n);}
                StringBuilder hash=new StringBuilder();
                for(byte x:digest.digest())hash.append(String.format(java.util.Locale.ROOT,"%02x",x&255));
                if(total!=Inference.LENGTH||!hash.toString().equals(Inference.HASH))throw new AssertionError("model not verified");
            });
            if(mode.equals("send")){
                JSONObject item=new JSONObject(value.getString("text"));
                if(item.length()!=4||!item.getString("memory").equals("电脑记忆🌙")||!item.getString("persona").equals("测试电脑"))
                    throw new AssertionError("unexpected payload");
            }
            if(mode.equals("receive")&&!"OK".equals(value.optString("text")))throw new AssertionError("missing ack");
            result.putString("stream","\nPASS Android LAN "+mode+" with pinned TLS and QR\n");
            finish(-1,result);
        }catch(Throwable e){result.putString("stream","\nFAIL "+android.util.Log.getStackTraceString(e));finish(0,result);}
    }
}
