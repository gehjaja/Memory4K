package cn.memory4k.lab;

import android.content.Context;
import android.content.ContentValues;
import android.database.sqlite.SQLiteDatabase;
import android.database.Cursor;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.*;
import java.io.*;
import org.json.*;

final class Lab {
    private final SQLiteDatabase db;
    final Inference model;
    final Research study;
    private final JSONObject rules;

    static JSONObject obj(Object... fields) throws JSONException {
        JSONObject r=new JSONObject();
        for(int i=0;i<fields.length;i+=2) r.put((String)fields[i],fields[i+1]==null?JSONObject.NULL:fields[i+1]);
        return r;
    }
    static void require(boolean ok,String msg){ if(!ok)throw new IllegalArgumentException(msg); }
    static int size(String value) {
        require(StandardCharsets.UTF_8.newEncoder().canEncode(value),"文字含无效编码，请检查输入。");
        return value.getBytes(StandardCharsets.UTF_8).length;
    }
    static String now(){return new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss",Locale.ROOT).format(new Date());}
    static JSONObject copy(JSONObject o) throws JSONException {return new JSONObject(o.toString());}
    static String read(InputStream stream,int limit)throws IOException{
        try(InputStream in=stream;ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] buf=new byte[8192];
            int n;
            while((n=in.read(buf))!=-1){
                if(n+out.size()>limit)throw new IOException("response too large");
                out.write(buf,0,n);
            }
            return new String(out.toByteArray(),StandardCharsets.UTF_8);
        }
    }

    Lab(Context ctx)throws Exception{
        rules=new JSONObject(read(ctx.getAssets().open("rules.json"),50000));
        model=new Inference(ctx,rules);
        study=new Research(this,rules.getJSONObject("study"));
        db=ctx.openOrCreateDatabase("fourkb.db",Context.MODE_PRIVATE,null);
        db.execSQL("CREATE TABLE IF NOT EXISTS vault(kind TEXT NOT NULL,id INTEGER NOT NULL,owner INTEGER NOT NULL,body TEXT NOT NULL,capacity INTEGER,memory TEXT,PRIMARY KEY(kind,id),CHECK(kind!='branch' OR (capacity IS NOT NULL AND capacity IN (1024,4096,16384) AND memory IS NOT NULL AND length(CAST(memory AS BLOB))<=capacity)))");
        db.execSQL("CREATE INDEX IF NOT EXISTS owners ON vault(kind,owner,id)");
        db.beginTransaction();
        try{
            if(next("branch")==1){
                for(String k:new String[]{"local","openai","gemini","deepseek"}) insert("slot",0,rules.getJSONObject("templates").getJSONObject(k));
                insert("branch",0,obj("name","主分支","parent",null,"persona",rules.getString("persona"),
                       "memory","","cap",4096,"slot",1,"rev",0,"manual",0,"ttl",0,"dates","[]"));
            }
            study.migrate();
            db.setTransactionSuccessful();
        }finally{db.endTransaction();}
    }
    private int next(String kind){
        try(Cursor c=db.rawQuery("SELECT coalesce(max(id),0)+1 FROM vault WHERE kind=?",new String[]{kind})){
            c.moveToFirst();return c.getInt(0);
        }
    }
    private JSONObject unpack(Cursor c)throws Exception{
        JSONObject value=new JSONObject(c.getString(0));
        if(!c.isNull(1))value.put("memory",c.getString(1));
        return value;
    }
    JSONObject get(String kind,int id)throws Exception{
        try(Cursor c=db.rawQuery("SELECT body,memory FROM vault WHERE kind=? AND id=?",new String[]{kind,""+id})){
            require(c.moveToFirst(),"记录不存在，请重开应用。");
            return unpack(c);
        }
    }
    JSONArray all(String kind,int owner)throws Exception{
        JSONArray result=new JSONArray();
        String cond=owner<0?"":" AND owner="+owner;
        try(Cursor c=db.rawQuery("SELECT body,memory FROM vault WHERE kind=?"+cond+" ORDER BY id "+(kind.equals("probe")||kind.equals("observation")?"DESC":"ASC"),new String[]{kind})){
            while(c.moveToNext())result.put(unpack(c));
        }
        return result;
    }
    void save(String kind,int id,int owner,JSONObject value)throws Exception{
        JSONObject record=copy(value).put("id",id);
        ContentValues cv=new ContentValues();
        cv.put("id",id);cv.put("kind",kind);cv.put("owner",owner);
        if(kind.equals("branch")){
            String text=record.getString("memory");
            int cap=record.getInt("cap");
            require(size(text)<=cap,"超过 "+cap+" 字节，原记忆未改变。");
            cv.put("memory",text);cv.put("capacity",cap);record.remove("memory");
        }
        cv.put("body",record.toString());
        if(db.insertWithOnConflict("vault",null,cv,SQLiteDatabase.CONFLICT_REPLACE)<0)throw new IOException("store");
    }
    int insert(String kind,int owner,JSONObject value)throws Exception{
        int id=next(kind);save(kind,id,owner,value);return id;
    }
    void update(JSONObject b)throws Exception{
        b.put("rev",b.getInt("rev")+1);
        save("branch",b.getInt("id"),0,b);
    }
    private JSONObject state(JSONObject b)throws Exception{
        int bid=b.getInt("id");
        JSONArray slots=all("slot",-1),branches=all("branch",-1);
        JSONObject extras=study.view(b,branches);
        for(int i=0;i<slots.length();i++)slots.put(i,Inference.visible(slots.getJSONObject(i)));
        for(int i=0;i<branches.length();i++){
            JSONObject row=branches.getJSONObject(i);
            for(String key:new String[]{"memory","persona","dates","origin","study"})row.remove(key);
        }
        return extras.put("branch",b).put("branches",branches).put("slots",slots).put("events",all("event",bid))
                .put("reviews",all("review",bid)).put("shots",all("probe",-1)).put("origin",b.opt("origin"))
                .put("probes",new JSONArray(rules.getJSONArray("probes").toString())).put("templates",copy(rules.getJSONObject("templates")))
                .put("used",size(b.getString("memory"))).put("ready",model.ready());
    }
    static JSONArray ages(JSONObject b,String text,long t)throws Exception{
        String[] old=b.getString("memory").split("\n",-1);
        JSONArray dates=new JSONArray(b.getString("dates")),next=new JSONArray();
        Map<String,Long> saved=new HashMap<>();
        for(int i=0;i<old.length;i++)saved.put(old[i],dates.optLong(i,t));
        if(!text.isEmpty())for(String line:text.split("\n",-1))next.put(saved.getOrDefault(line,t));
        return next;
    }
    static String decay(JSONObject b,long t)throws Exception{
        String text=b.getString("memory");
        if(b.getInt("ttl")==0||b.getInt("manual")!=0)return text;
        JSONArray dates=ages(b,text,t);
        List<String> lines=new ArrayList<>();
        int i=0;
        for(String line:text.split("\n",-1))if(t-dates.optLong(i++,t)<86400L*b.getInt("ttl"))lines.add(line);
        return String.join("\n",lines);
    }
    int log(int bid,String label,String user,String reply,String old,String text,String action,String reason,String draft)throws Exception{
        return insert("event",bid,obj("branch",bid,"stamp",now(),"model",label,"input",user,"reply",reply,
                    "before",old,"after",text,"action",action,"reason",reason,"proposal",draft));
    }
    JSONObject create(JSONObject b,String op,JSONObject p)throws Exception{
        boolean clone=op.equals("clone"),blank=op.equals("new");
        String name=p.getString("name").trim();
        require(!name.isEmpty()&&name.length()<=40,"分支名应为 1 至 40 字。");
        JSONArray branches=all("branch",-1);
        for(int i=0;i<branches.length();i++)require(!name.equals(branches.getJSONObject(i).getString("name")),"分支名称已使用。");
        int cap=p.optInt("cap",b.getInt("cap")),bid=b.getInt("id");
        require(cap==1024||cap==4096||cap==16384,"仅支持 1、4、16 KB。");
        String persona=blank?p.optString("persona","").trim():b.getString("persona");
        if(persona.isEmpty()) persona=rules.getString("persona");
        require(size(persona)<=2048,"人格不得超过 2048 字节。");
        String memory=blank?"":b.getString("memory");
        JSONObject origin=obj("source",null,"point","current","source_rev",b.getInt("rev"));
        boolean portable=op.equals("portable");
        if(portable){
            require(p.opt("cap") instanceof Integer&&"memory4k-1".equals(p.optString("format"))&&p.opt("memory") instanceof String&&p.opt("persona") instanceof String,"无效的记忆文件。");
            persona=p.getString("persona");
            require(!persona.trim().isEmpty()&&size(persona)<=2048,"人格应为 1 至 2048 字节。");
            memory=p.getString("memory");blank=true;
        }
        if(op.equals("example")){
            JSONArray sample=rules.getJSONObject("study").getJSONArray("example");
            memory=sample.getString(0);
            if(p.optBoolean("six")){
                StringBuilder buf=new StringBuilder();
                for(int i=0;i<sample.length();i++){if(i>0)buf.append("\n");buf.append(sample.getString(i));}
                memory=buf.toString();
            }
            cap=b.getInt("cap");blank=true;
        }
        if(op.equals("replay")){
            JSONObject event=get("event",p.getInt("event"));
            String point=p.getString("point");
            require(event.getInt("branch")==bid&&(point.equals("before")||point.equals("after")),"只能回放当前分支的已保存状态。");
            memory=event.getString(point);
            origin.put("source",event.getInt("id")).put("point",point);
        }
        require(size(memory)<=cap,"当前记忆超过目标容量。");
        JSONObject row=obj("name",name,"persona",persona,"parent",blank?null:bid,"memory",memory,"cap",cap,
                "manual",b.getInt("manual"),"slot",b.getInt("slot"),"rev",0,"ttl",clone?b.getInt("ttl"):0,
                "dates","[]","origin",blank?null:origin);
        row.put("dates",ages(clone?b:row,memory,System.currentTimeMillis()/1000).toString());
        JSONObject meta=study.initial(memory,0);
        if(clone){
            JSONObject oldMeta=b.getJSONObject("study");
            meta.put("tags",oldMeta.getJSONArray("tags")).put("serial",oldMeta.getInt("serial"));
        }
        row.put("study",meta);
        if(op.equals("example"))row.put("manual",0);
        int target=insert("branch",0,row);
        if(op.equals("example"))log(target,"实验者","","","",memory,"载入样本","告别实验的起始材料，独立于真实对话。",null);
        if(portable)log(target,"实验者","","","",memory,"导入记忆",p.optString("via").equals("lan")?"从局域网直传创建独立分支":"从记忆文件创建独立分支",null);
        return obj("branch",target);
    }
    private JSONObject probe(JSONObject b,JSONObject p)throws Exception{
        JSONArray ids=new JSONArray();
        List<JSONObject> targets=new ArrayList<>();
        targets.add(b);
        if(p.has("other")){
            JSONObject other=get("branch",p.getInt("other"));
            require(other.getInt("id")!=b.getInt("id")&&other.getInt("rev")==p.getInt("otherRev"),"对照分支已变化，请重试。");
            targets.add(other);
        }
        for(JSONObject branch:targets){
            int id=branch.getInt("id");
            JSONObject slot=get("slot",branch.getInt("slot"));
            String memory=branch.getString("memory"),persona=branch.getString("persona");
            JSONArray questions=rules.getJSONArray("probes"),answers=new JSONArray();
            int cap=branch.getInt("cap");
            for(int i=0;i<questions.length();i++)answers.put(model.probe(slot,persona,memory,cap,questions.getString(i)));
            ids.put(insert("probe",id,obj("branch",id,"stamp",now(),"model",Inference.label(slot),"rev",branch.getInt("rev"),
                    "persona",persona,"memory",memory,"cap",cap,"questions",questions,"answers",answers)));
        }
        return obj("shots",ids,"shot",ids.getInt(0));
    }

    // All bridge operations use a single worker. No logs are read on the chat path.
    JSONObject dispatch(String op,JSONObject p)throws Exception{
        JSONObject b=get("branch",p.optInt("branch",1));
        int bid=b.getInt("id");
        if(op.equals("state"))return state(b);
        if(op.equals("ping")||op.equals("dry")){
            long start=System.currentTimeMillis();
            JSONObject slot=get("slot",p.getInt("slot"));
            String result;
            if(op.equals("ping"))result=model.call(slot,"只回复 OK。","Ping",0);
            else{
                String[] turn=model.turn(slot,rules.getString("persona"),"",4096,"请记住，我喜欢观星。",false);
                result=turn[0]+" · "+turn[2]+" · "+size(turn[1])+" B · "+turn[3];
            }
            return obj("result",result,"ms",System.currentTimeMillis()-start);
        }
        require(p.getInt("rev")==b.getInt("rev"),"分支已经变化，请刷新。");
        JSONObject r;
        db.beginTransaction();
        try{
            if(p.has("ticket")&&Arrays.asList("observe","groupObserve","groupChat").contains(op))
                study.progress=new Research.Progress(p.getString("ticket"));
            r=mutate(b,bid,op,p);
            if(study.progress!=null)study.progress.check();
            db.setTransactionSuccessful();
        }finally{study.progress=null;db.endTransaction();}
        JSONArray due=(JSONArray)r.remove("_due");
        if(due!=null && due.length()>0){
            JSONArray ids=new JSONArray();
            for(int i=0;i<due.length();i++){
                try{ids.put(dispatch("observe",due.getJSONObject(i)).getJSONArray("ids").getInt(0));}
                catch(Exception e){r.put("warning","对话已保存，定期观察未完成，请检查服务后手动重试。");}
            }
            r.put("scheduled",ids);
        }
        return r;
    }
    private JSONObject mutate(JSONObject b,int bid,String op,JSONObject p)throws Exception{
        long t=System.currentTimeMillis()/1000;
        String old=b.getString("memory");
        int cap=b.getInt("cap");
        switch(op){
            case "probe":return probe(b,p);
            case "clone":case "new":case "replay":case "portable":case "example":return create(b,op,p);
            case "save":{
                int sid=p.getInt("slot");
                JSONObject config=Inference.configure(p.getJSONObject("config"),sid==0?new JSONObject():get("slot",sid),rules);
                if(sid==0)sid=insert("slot",0,config);
                else{
                    save("slot",sid,0,config);
                    JSONArray rows=all("branch",-1);
                    for(int i=0;i<rows.length();i++){
                        JSONObject row=rows.getJSONObject(i);
                        if(row.getInt("slot")==sid){study.reset(row);update(row);}
                    }
                }
                return obj("slot",sid);
            }
            case "mode":b.put("manual",p.getBoolean("manual")?1:0);break;
            case "switch":get("slot",p.getInt("slot"));study.reset(b);b.put("slot",p.getInt("slot"));break;
            case "decay":{
                int ttl=p.getInt("days");
                require(ttl>=0&&ttl<=3650&&p.getDouble("days")==ttl,"请输入 0 至 3650 的整数。");
                b.put("ttl",ttl).put("dates",ages(b,old,t).toString());break;
            }
            case "edit":case "reject":{
                require(b.getInt("manual")==1,"先切换到人工干预。");
                boolean reject=op.equals("reject");
                String text=reject?old:p.getString("memory"),verdict="",action="人工修改";
                int source=p.optInt("proposal",0);
                require(!reject||source>0,"未找到提案。");
                if(source>0){
                    JSONObject event=get("event",source);
                    require(event.getInt("branch")==bid&&!event.isNull("proposal")&&old.equals(event.getString("before")),"提案不适用。");
                    JSONArray reviews=all("review",bid),events=all("event",bid);
                    for(int i=0;i<reviews.length();i++)require(reviews.getJSONObject(i).getInt("proposal")!=source,"已处理该提案。");
                    for(int i=0;i<events.length();i++){
                        JSONObject e=events.getJSONObject(i);
                        require(e.getInt("id")<=source||e.getString("before").equals(e.getString("after")),"提案已过期。");
                    }
                    verdict=reject?"已驳回":text.equals(event.getString("proposal"))?"已采纳":"修改后采纳";
                    action=reject?"驳回提案":verdict;
                }
                require(size(text)<=cap,"超出 "+cap+" 字节，原记忆未改变。");
                String reason=p.optString("reason","").trim();
                int step=-1;
                if(verdict.equals("已采纳")){
                    JSONObject mark=get("event",source).optJSONObject("mark");
                    if(mark!=null){
                        step=mark.optInt("step",-1);
                        if(mark.has("drops"))b.getJSONObject("study").put("_drops",mark.getJSONArray("drops"));
                    }
                }
                int target=study.change(b,"实验者","","",text,action,reason.isEmpty()?action:reason,step,true,t);
                if(source>0)insert("review",bid,obj("proposal",source,"resolution",target,"verdict",verdict));
                break;
            }
            default:return study.run(b,op,p,t);
        }
        update(b);
        return obj("branch",bid);
    }
}
