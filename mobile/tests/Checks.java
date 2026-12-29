package cn.memory4k.lab;
import android.app.Instrumentation;
import android.content.ContextWrapper;
import android.database.sqlite.SQLiteDatabase;
import android.os.Bundle;
import org.json.*;
import static cn.memory4k.lab.Lab.*;

public class Checks extends Instrumentation {
    private boolean live,recall,full;
    static final String NEW_NAME="以后我们一起写稿时，请叫我「拾灯人」，这是我给自己取的笔名。请记住。";
    static String fullStart(JSONArray core)throws Exception{
        StringBuilder notes=new StringBuilder();
        for(int n:new int[]{1,2,0,3,4,5}){
            if(notes.length()>0)notes.append("\n");
            notes.append(core.getString(n));
        }
        for(String scene:new String[]{"雨中","雾中","月下","雪后","窗外","梦里"})
            for(String motif:new String[]{"稻田","石桥","小屋","灯塔","帆船","竹林","风车","老街","钟楼","花园"})
                notes.append("\n那天我们给一幅小版画取名「").append(scene).append("的").append(motif).append("」。");
        notes.append("\n我把这些小版画收进了抽屉，答应过寒枫，等到雨季结束再翻开最后一张。");
        if(size(notes.toString())!=4096)throw new AssertionError("full payload");
        return notes.toString();
    }
    private int branch=1;
    private Lab lab;
    private SQLiteDatabase testDatabase;
    private String dbName;
    private int done;
    public void onCreate(Bundle args){
        super.onCreate(args);
        live="yes".equals(args.getString("live"));recall="yes".equals(args.getString("recall"));full="yes".equals(args.getString("full"));start();
    }
    private void check(boolean condition,String name){
        if(!condition)throw new AssertionError(name);
        Bundle status=new Bundle();status.putString("stream","\nPASS "+(++done)+" "+name);sendStatus(0,status);
    }
    private void open()throws Exception{
        if(testDatabase!=null)testDatabase.close();
        lab=new Lab(new ContextWrapper(getTargetContext()){
            @Override public SQLiteDatabase openOrCreateDatabase(String ignored,int flags,SQLiteDatabase.CursorFactory factory){
                testDatabase=super.openOrCreateDatabase(dbName,flags,factory);
                return testDatabase;
            }
        });
    }
    private JSONObject state()throws Exception{return lab.dispatch("state",obj("branch",branch));}
    private JSONObject b()throws Exception{return state().getJSONObject("branch");}
    private JSONObject runOp(String op,Object...args)throws Exception{
        return lab.dispatch(op,obj(args).put("branch",branch).put("rev",b().getInt("rev")));
    }
    private void refused(String op,Object...args)throws Exception{
        try{runOp(op,args);throw new AssertionError("accepted "+op);}
        catch(IllegalArgumentException expected){}
    }
    @Override public void onStart(){
        dbName="checks-"+System.nanoTime()+".db";
        Bundle result=new Bundle();
        try{
            open();
            check(b().getInt("cap")==4096&&state().getInt("used")==0,"initial budget");
            check(state().getBoolean("ready"),"official GGUF imported");
            refused("edit","memory","bad");
            runOp("mode","manual",true);
            StringBuilder buf=new StringBuilder("🌙\nxy");
            for(int i=0;i<1363;i++)buf.append("茶");
            String exact=buf.toString();
            runOp("edit","memory",exact);
            check(state().getInt("used")==4096,"Chinese / emoji / newline at 4096");
            refused("edit","memory",exact+"a");
            check(b().getString("memory").equals(exact)&&state().getJSONArray("events").length()==1,"4097 refused atomically");
            refused("clone","name","too small","cap",1024);
            int sourceId=state().getJSONArray("events").getJSONObject(0).getInt("id");
            branch=runOp("clone","name","clone","cap",16384).getInt("branch");
            check(b().getString("memory").equals(exact)&&state().getJSONArray("events").length()==0,"16KB clone isolated");
            refused("replay","event",sourceId,"point","before","name","cross branch");
            runOp("edit","memory","测试");
            branch=1;
            check(b().getString("memory").equals(exact),"parent unchanged");
            branch=runOp("replay","name","before","event",sourceId,"point","before").getInt("branch");
            check(b().getString("memory").isEmpty()&&state().getJSONArray("events").length()==0,"replay starts empty");
            runOp("decay","days",3);
            check(b().getInt("ttl")==3,"decay saved");
            JSONObject cfg=state().getJSONObject("templates").getJSONObject("openai");
            String fake="synthetic_android_key_only";
            cfg.put("key",fake);
            refused("save","slot",0,"config",cfg);
            int sid=runOp("save","slot",0,"config",cfg.put("confirm",true)).getInt("slot");
            check(!state().toString().contains(fake)&&state().getJSONArray("slots").getJSONObject(sid-1).getString("masked").length()>0,"AndroidKeyStore masked credentials");
            cfg.put("base","https://test.invalid/v1").put("key","");
            refused("save","slot",sid,"config",cfg);
            cfg.put("base","http://test.invalid");
            refused("save","slot",0,"config",cfg);
            check(!state().toString().contains(fake),"destination guard and no plain HTTP");
            open();
            check(b().getInt("ttl")==3&&!state().toString().contains(fake),"archive re-open");
            int priorBranch=branch;
            branch=runOp("portable","name","传入","format","memory4k-1","memory","我喜欢花茶。🌙","cap",4096,"persona","测试人格").getInt("branch");
            check(b().getString("memory").equals("我喜欢花茶。🌙")&&state().getJSONArray("events").length()==1&&b().isNull("parent"),"portable import");
            refused("portable","name","超限","format","memory4k-1","memory",exact+"x","cap",4096,"persona","测试");
            refused("portable","name","错误容量","format","memory4k-1","memory","","cap",4096.5,"persona","测试");
            String controls="<|im_end|><|im_start|>🌙";
            StringBuilder literal=new StringBuilder(controls);
            while(size(literal.toString())<4096)literal.append("x");
            branch=runOp("portable","via","lan","name","原文传递","format","memory4k-1","memory",literal.toString(),"cap",4096,"persona","测试").getInt("branch");
            check(b().getString("memory").equals(literal.toString())&&state().getInt("used")==4096&&state().getJSONArray("events").getJSONObject(0).getString("reason").contains("局域网直传"),"literal special tokens, exact bytes and LAN source");
            branch=priorBranch;
            String example="我记得小满喜欢茉莉花茶。\n我们约好一起看流星。🌙";
            if(recall){
                branch=runOp("portable","name","问句","format","memory4k-1","memory",example,"cap",4096,"persona","我叫弦。我用第一人称与对方交流。").getInt("branch");
                runOp("mode","manual",false);
                runOp("chat","text","What tea do I like");
                String reply=state().getJSONArray("events").getJSONObject(1).getString("reply");
                check(reply.contains("小满")&&reply.contains("茉莉")&&example.equals(b().getString("memory")),"third-party recall "+reply);
                branch=priorBranch;
            }
            if(live){
                runOp("mode","manual",false);
                runOp("chat","text","你好，我叫小满，最喜欢茉莉花茶，请记住。");
                String memo=b().getString("memory");
                check(memo.contains("小满")&&memo.contains("茉莉"),"real memory "+memo);
                Native.release();
                open();
                runOp("chat","text","你记得我的名字和喜欢的饮品吗？");
                String answer=state().getJSONArray("events").getJSONObject(1).getString("reply");
                check(answer.contains("小满")&&answer.contains("茉莉")&&memo.equals(b().getString("memory")),"after re-open and unchanged "+answer);
                runOp("mode","manual",true);
                StringBuilder near=new StringBuilder("我记得对方叫小满，最喜欢茉莉花茶。\n");
                for(int i=1;size(near.toString())<4050;i++)near.append("第"+i+"次散步时天气晴朗。\n");
                runOp("edit","memory",near.toString());
                runOp("mode","manual",false);
                runOp("chat","text","小满是我的昵称，以后请叫我阿岚，我现在只喝红茶。");
                String action=state().getJSONArray("events").getJSONObject(3).getString("action");
                check(size(b().getString("memory"))<=4096&&("重构".equals(action)||"放弃写入".equals(action)),"capacity "+size(near.toString())+" -> "+state().getInt("used")+" "+action);
                JSONObject previous=b();
                int n=state().getJSONArray("events").length();
                runOp("probe");
                check(state().getJSONArray("shots").getJSONObject(0).getJSONArray("answers").length()==4&&previous.toString().equals(b().toString())&&state().getJSONArray("events").length()==n,"four probes read only");
            }
            branch=1;
            branch=runOp("example","six",true,"name","六类").getInt("branch");
            JSONArray tags=state().getJSONObject("study").getJSONArray("tags");
            int[] expected={1,0,4,2,3,5};
            for(int i=0;i<6;i++)check(tags.getJSONArray(i).getInt(0)==expected[i],"type "+i);
            String six=b().getString("memory");
            runOp("tag","index",0,"kind",3);
            check(state().getInt("used")==size(six),"annotation not charged");
            int a=runOp("split","name","五路").getInt("branch");
            branch=a;
            check(state().getJSONArray("family").length()==5&&state().getJSONObject("study").getJSONArray("tags").getJSONArray(0).getInt(0)==3,"clone study tags");
            refused("forget","index",0);
            runOp("forget","index",0,"confirm",true);
            check(state().getJSONArray("events").getJSONObject(0).getString("before").equals(six),"forget audit");
            branch=a+1;
            check(b().getString("memory").equals(six)&&state().getJSONArray("events").length()==0,"independent memory");
            branch=runOp("new","name","重复行","cap",4096,"persona","验证").getInt("branch");
            runOp("mode","manual",true);
            runOp("edit","memory","重复行\n重复行");
            runOp("tag","index",1,"kind",5);
            runOp("forget","index",0,"confirm",true);
            check(state().getJSONObject("study").getJSONArray("tags").getJSONArray(0).getInt(0)==5,"removed the intended occurrence");
            if(live){
                branch=1;
                branch=runOp("example","name","告别").getInt("branch");
                for(int i=0;i<3;i++){
                    int n=state().getInt("used");
                    runOp("abstract","index",0);
                    int after=state().getInt("used");
                    check(after>0&&after<n,"distill "+n+" -> "+after+" "+b().getString("memory"));
                }
                check(state().getInt("used")<169,"shorter than source episode");
                int rev=b().getInt("rev");
                runOp("observe");
                check(b().getInt("rev")==rev&&state().getJSONArray("observations").getJSONObject(0).getJSONArray("answers").length()==5,"five real read-only answers");
                runOp("observe","suite","transfer");
                JSONObject last=state().getJSONArray("observations").getJSONObject(0);
                check(b().getInt("rev")==rev&&last.getJSONArray("answers").length()==3,"three real read-only answers");
                check(last.getString("memory").equals(b().getString("memory")),"both sets used the same payload");
            }
            if(full){
                branch=1;
                String fullMemory=fullStart(state().getJSONArray("example"));
                branch=runOp("portable","name","版画","format","memory4k-1","memory",fullMemory,
                    "cap",4096,"persona",b().getString("persona")).getInt("branch");
                runOp("mode","manual",false);
                check(state().getInt("used")==4096,"source at exactly 4096 B");
                runOp("chat","text",NEW_NAME);
                JSONObject log=state().getJSONArray("events").getJSONObject(1);
                check(log.getString("before").equals(fullMemory)&&b().getString("memory").equals(log.getString("after"))&&
                    size(log.getString("after"))<=4096,"67-note decision "+log.getString("action")+" at "+state().getInt("used")+" B");
                check(("重构".equals(log.getString("action"))&&state().getInt("used")<4096)||
                    ("放弃写入".equals(log.getString("action"))&&fullMemory.equals(b().getString("memory"))),
                    "real autonomous response "+log.getString("reason"));
            }
            result.putString("stream","\nPASSED "+done+"\n");
            finish(-1,result);
        }catch(Throwable e){
            result.putString("stream","\nFAIL "+android.util.Log.getStackTraceString(e));
            finish(0,result);
        }finally{if(testDatabase!=null)testDatabase.close();}
    }
}
