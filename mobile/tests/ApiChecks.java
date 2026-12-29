package cn.memory4k.lab;

import android.app.Instrumentation;
import android.content.ContextWrapper;
import android.database.sqlite.SQLiteDatabase;
import android.os.Bundle;
import java.io.*;
import java.security.KeyStore;
import java.security.cert.CertificateFactory;
import javax.net.ssl.*;
import org.json.*;
import static cn.memory4k.lab.Lab.*;

// Builds into the separate instrumentation APK only. Trust a single throwaway
// certificate for the loopback test responder in this test process.
public final class ApiChecks extends Instrumentation {
    private Lab lab;
    private SQLiteDatabase testDatabase;
    private int branch=1;
    private String endpoint;
    private final String name="network-"+System.nanoTime()+".db";
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        endpoint="https://10.0.2.2:"+Integer.parseInt(b.getString("port"));
        start();
    }
    private static void check(boolean ok){if(!ok)throw new AssertionError("test API mismatch");}
    private void reopen()throws Exception{
        if(testDatabase!=null)testDatabase.close();
        lab=new Lab(new ContextWrapper(getTargetContext()){
            @Override public SQLiteDatabase openOrCreateDatabase(String ignored,int flags,SQLiteDatabase.CursorFactory factory){
                testDatabase=super.openOrCreateDatabase(name,flags,factory);
                return testDatabase;
            }
        });
    }
    private JSONObject state()throws Exception{return lab.dispatch("state",obj("branch",branch));}
    private JSONObject call(String op,Object...args)throws Exception{
        return lab.dispatch(op,obj(args).put("branch",branch).put("rev",state().getJSONObject("branch").getInt("rev")));
    }
    private void protocol(String provider)throws Exception{
        branch=call("new","name",provider,"persona","固定测试人格","cap",4096).getInt("branch");
        JSONObject cfg=state().getJSONObject("templates").getJSONObject(provider);
        String fake="fake-"+provider+"-test-only";
        cfg.put("base",endpoint+"/"+provider).put("model","testmodel").put("name",provider+" test")
           .put("key",fake).put("confirm",true).put("retries",1).put("timeout",10);
        int slot=call("save","slot",0,"config",cfg).getInt("slot");
        call("switch","slot",slot);
        reopen();
        check(!state().toString().contains(fake));
        check(call("ping","slot",slot).getString("result").equals("OK"));
        check(call("dry","slot",slot).getString("result").contains("模拟"));
        check(state().getJSONArray("events").length()==0&&state().getInt("used")==0);
        call("chat","text","仅首轮出现的昵称-旧输入");
        check(state().getJSONObject("branch").getString("memory").equals("我记得对方喜欢茉莉花茶。"));
        reopen();
        call("chat","text","现在记得什么？");
        check(state().getJSONArray("events").length()==2&&state().getJSONArray("events").getJSONObject(1).getString("reply").equals("你喜欢茉莉花茶。"));
        call("chat","text","我喜欢什么茶？");
        check(state().getJSONArray("events").getJSONObject(2).getString("action").equals("来源存疑"));
        check(state().getJSONObject("branch").getString("memory").equals("我记得对方喜欢茉莉花茶。"));
        study(provider);
        pressure(provider);
        cfg.put("base",endpoint+"/redirect");
        int redirect=call("save","slot",0,"config",cfg).getInt("slot");
        try{call("ping","slot",redirect);throw new AssertionError("followed redirect");}
        catch(IllegalArgumentException e){check(e.getMessage().contains("302"));}
    }
    private JSONObject b()throws Exception{return state().getJSONObject("branch");}
    private JSONArray revisions()throws Exception {
        JSONArray rows=state().getJSONArray("family"),out=new JSONArray();
        for(int i=0;i<rows.length();i++)out.put(rows.getJSONObject(i).getInt("rev"));
        return out;
    }
    private void pressure(String provider)throws Exception{
        String seed=Checks.fullStart(state().getJSONArray("example"));
        int source=call("portable","name",provider+"版画","memory",seed,"persona","固定测试人格",
            "cap",4096,"format","memory4k-1").getInt("branch");
        branch=source;
        JSONArray ids=call("split","name",provider+"四千字节").getJSONArray("ids");
        branch=ids.getInt(0);
        JSONArray texts=new JSONArray();
        for(int i=0;i<5;i++)texts.put(Checks.NEW_NAME);
        call("groupChat","texts",texts,"revisions",revisions(),"confirm",true);
        for(int i=0;i<5;i++){
            branch=ids.getInt(i);
            JSONObject log=state().getJSONArray("events").getJSONObject(0);
            check(log.getString("before").equals(seed)&&size(log.getString("after"))<=4096);
            check(state().getJSONObject("study").getInt("turns")==1);
            if(i==0)check(b().getString("memory").contains("我记得对方叫寒枫。"));
            if(i==1)check(b().getString("memory").contains("我们是一起写作的搭档。"));
            if(i==3)check(log.getString("action").equals("重构")&&log.getString("after").equals("我记得寒枫的笔名是拾灯人。"));
        }
        branch=source;
        check(b().getString("memory").equals(seed)&&state().getInt("used")==4096);
    }
    private void study(String prefix)throws Exception{
        branch=call("example","name",prefix+"样本","six",true).getInt("branch");
        int used=state().getInt("used");
        String original=state().getJSONArray("example").getString(0);
        check(state().getJSONObject("study").getJSONArray("tags").length()==6);
        call("tag","index",3,"kind",3);
        check(state().getInt("used")==used);
        for(int i=0;i<3;i++){
            call("abstract","index",0);
            JSONObject s=state();
            check(s.getInt("used")<used);
            used=s.getInt("used");
            check(s.getJSONObject("study").getJSONArray("tags").getJSONArray(0).getInt(1)==i+1);
        }
        reopen();
        check(b().getString("memory").startsWith("告别很重要。"));
        check(!b().getString("memory").contains("临终"));
        check(state().getJSONArray("events").getJSONObject(2).getString("before").startsWith(original));
        int rev=b().getInt("rev");
        int snap=call("observe").getJSONArray("ids").getInt(0);
        call("annotate","id",snap,"index",0,"labels",new JSONArray().put(0).put(3),"note","标注不应发送","previous",JSONObject.NULL);
        check(b().getInt("rev")==rev&&state().getInt("used")==used);
        call("forget","index",0,"confirm",true,"reason","理由不应发送");
        call("schedule","auto",0,"interval",1,"confirm",true);
        check(call("chat","text","定时观察").getJSONArray("scheduled").length()==1);
        check(b().getString("memory").endsWith("我记得对方叫小满。\n对方最喜欢茉莉花茶。"));
        JSONArray labels=state().getJSONObject("study").getJSONArray("tags");
        check(labels.getJSONArray(labels.length()-2).getInt(0)==0&&labels.getJSONArray(labels.length()-1).getInt(0)==2);
        JSONArray ids=call("split","name",prefix+"五路").getJSONArray("ids");
        branch=ids.getInt(0);
        check(revisions().length()==5);
        call("groupLoss","revisions",revisions(),"confirm",true);
        JSONArray texts=new JSONArray();
        for(int i=0;i<5;i++)texts.put("独立分支"+i);
        call("groupChat","texts",texts,"revisions",revisions(),"confirm",true);
        check(state().getJSONArray("family").getJSONObject(4).getInt("turns")==1);
        check(call("groupObserve","confirm",true,"revisions",revisions()).getJSONArray("ids").length()==5);
        check(state().getJSONArray("observations").getJSONObject(0).getJSONArray("answers").length()==5);
        int recent=call("observe","suite","transfer").getJSONArray("ids").getInt(0);
        JSONObject shot=state().getJSONArray("observations").getJSONObject(0);
        check(shot.getInt("id")==recent&&shot.getJSONArray("answers").length()==3);
        check(!shot.getJSONArray("questions").toString().contains("告别"));
        check(call("groupObserve","suite","transfer","confirm",true,"revisions",revisions()).getJSONArray("ids").length()==5);
        check(state().getJSONArray("observations").getJSONObject(0).getJSONArray("answers").length()==3);
        try{call("groupChat","confirm",true,"texts",texts,"revisions",new JSONArray("[0,0,0,0,0]"));throw new AssertionError("stale group");}
        catch(IllegalArgumentException expected){}
        check(state().getJSONArray("family").getJSONObject(4).getInt("turns")==1);
    }
    @Override public void onStart(){
        Bundle result=new Bundle();
        SSLSocketFactory previous=HttpsURLConnection.getDefaultSSLSocketFactory();
        int code=0;
        try{
            File ca=new File(getTargetContext().getExternalFilesDir(null),"api-test.der");
            KeyStore trust=KeyStore.getInstance(KeyStore.getDefaultType());
            trust.load(null,null);
            try(FileInputStream in=new FileInputStream(ca)){
                trust.setCertificateEntry("local-test",CertificateFactory.getInstance("X.509").generateCertificate(in));
            }
            ca.delete();
            TrustManagerFactory tm=TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
            tm.init(trust);
            SSLContext tls=SSLContext.getInstance("TLS");
            tls.init(null,tm.getTrustManagers(),null);
            HttpsURLConnection.setDefaultSSLSocketFactory(tls.getSocketFactory());
            reopen();
            protocol("openai");
            protocol("gemini");
            result.putString("stream","\nPASS synthetic HTTPS adapters, key reload, ping, dry-run, isolation, v2 abstraction, labels, five conditions, scheduling and redirects\n");
            code=-1;
        }catch(Throwable e){result.putString("stream","\nFAIL "+android.util.Log.getStackTraceString(e));}
        finally{if(testDatabase!=null)testDatabase.close();HttpsURLConnection.setDefaultSSLSocketFactory(previous);}
        finish(code,result);
    }
}
