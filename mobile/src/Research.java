package cn.memory4k.lab;

import java.util.*;
import java.util.regex.*;
import org.json.*;
import static cn.memory4k.lab.Lab.*;

/** V2 experimental controls. Only raw live memory and the current task enter inference. */
final class Research {
    static final class Progress {
        final String ticket;
        volatile int done;
        volatile boolean stopped;
        Progress(String ticket){this.ticket=ticket;}
        void check(){require(!stopped,"已停止。本组结果没有保存。");}
    }
    volatile Progress progress;
    int status(String ticket,boolean cancel){
        Progress job=progress;
        if(job==null||!job.ticket.equals(ticket))return -1;
        if(cancel)job.stopped=true;
        return job.done;
    }
    final Lab lab;
    final JSONObject rules;
    final Pattern[] patterns;
    final JSONArray defs,policies;
    Research(Lab lab,JSONObject rules)throws Exception{
        this.lab=lab;this.rules=rules;
        policies=rules.getJSONArray("policies");
        defs=rules.getJSONArray("patterns");
        patterns=new Pattern[defs.length()];
        for(int i=0;i<patterns.length;i++)patterns[i]=Pattern.compile(defs.getJSONArray(i).getString(1),Pattern.CASE_INSENSITIVE);
    }
    static int integer(JSONObject obj,String key)throws Exception{
        require(obj.opt(key) instanceof Integer,"请输入整数。");
        return obj.getInt(key);
    }
    static String[] lines(String raw){return raw.isEmpty()?new String[0]:raw.split("\n",-1);}
    int kind(String text)throws Exception{
        for(int i=0;i<patterns.length;i++)if(patterns[i].matcher(text).find())return defs.getJSONArray(i).getInt(0);
        return 0;
    }
    JSONArray tag(String line,int serial)throws Exception{
        return new JSONArray().put(kind(line)).put(0).put(serial);
    }
    JSONObject initial(String raw,int turns)throws Exception{
        JSONArray tags=new JSONArray();
        for(String s:lines(raw))tags.put(tag(s,tags.length()+1));
        return obj("tags",tags,"turns",turns,"policy",3,"groupId",0,"seed",1,"serial",tags.length(),"auto",0,"interval",0);
    }
    void migrate()throws Exception{
        JSONArray rows=lab.all("branch",-1);
        for(int i=0;i<rows.length();i++){
            JSONObject row=rows.getJSONObject(i);
            if(row.has("study"))continue;
            int id=row.getInt("id"),turns=0;
            JSONArray events=lab.all("event",id);
            for(int j=0;j<events.length();j++)if(!events.getJSONObject(j).getString("input").isEmpty())turns++;
            row.put("study",initial(row.getString("memory"),turns));
            lab.save("branch",id,0,row);
        }
    }
    void reset(JSONObject b)throws Exception{b.getJSONObject("study").put("interval",0).put("auto",0);}
    JSONObject view(JSONObject b,JSONArray rows)throws Exception{
        JSONObject info=(JSONObject)b.remove("study");
        JSONArray family=new JSONArray(),groups=new JSONArray();
        int group=info.getInt("groupId");
        for(int i=0;i<rows.length();i++){
            JSONObject row=rows.getJSONObject(i),meta=row.getJSONObject("study");
            if(meta.getInt("groupId")==row.getInt("id")){
                String name=row.getString("name");
                groups.put(obj("id",row.getInt("id"),"name",name.substring(0,name.lastIndexOf(" · "))));
            }
            if(group==0||meta.getInt("groupId")!=group)continue;
            int id=row.getInt("id");
            String last="";
            JSONArray events=lab.all("event",id);
            for(int j=events.length()-1;j>=0;j--){
                JSONObject event=events.getJSONObject(j);
                if(!event.getString("input").isEmpty()){last=event.getString("reply");break;}
            }
            JSONObject latest=events.optJSONObject(events.length()-1);
            String why=latest!=null?latest.getString("action")+" · "+latest.getString("reason"):"";
            family.put(obj("why",why,"id",id,"name",row.getString("name"),"rev",row.getInt("rev"),"slot",row.getInt("slot"),
                "memory",row.getString("memory"),"manual",row.getInt("manual"),"policy",meta.getInt("policy"),"turns",meta.getInt("turns"),"last",last));
        }
        return obj("groups",groups,"example",rules.getJSONArray("example"),"study",info,"family",family,"observations",lab.all("observation",-1),
                   "questions",rules.getJSONArray("questions"),"transfer",rules.getJSONArray("transfer"),"axes",rules.getJSONArray("axes"),"types",rules.getJSONArray("types"),
                   "policies",policies,"patterns",defs);
    }
    void remap(JSONObject info,String before,String after,int step,JSONArray drops)throws Exception{
        String[] orig=lines(before),next=lines(after);
        JSONArray old=info.getJSONArray("tags"),tags=new JSONArray();
        Map<String,ArrayDeque<JSONArray>> saved=new HashMap<>();
        Set<Integer> omit=new HashSet<>();
        if(drops!=null)for(int i=0;i<drops.length();i++)omit.add(drops.getInt(i));
        for(int i=0;i<orig.length;i++)if(!omit.contains(i))saved.computeIfAbsent(orig[i],k->new ArrayDeque<>()).add(old.getJSONArray(i));
        int serial=info.getInt("serial");
        for(int i=0;i<next.length;i++){
            if(step>=0){
                JSONArray t=old.getJSONArray(i);
                tags.put(i==step?new JSONArray().put(kind(next[i])).put(t.getInt(1)+1).put(t.getInt(2)):t);
            }else{
                ArrayDeque<JSONArray> q=saved.get(next[i]);
                tags.put(q!=null&&!q.isEmpty()?q.removeFirst():tag(next[i],++serial));
            }
        }
        info.put("tags",tags).put("serial",serial);
    }
    int change(JSONObject b,String model,String input,String reply,String next,String action,String why,int step,boolean direct,long t)throws Exception{
        int id=b.getInt("id");
        JSONObject info=b.getJSONObject("study");
        String old=b.getString("memory"),draft=null;
        require(size(next)<=b.getInt("cap"),"超过容量，未写入。");
        if(b.getInt("manual")==1&&!old.equals(next)&&!direct){
            draft=next;next=old;action="暂缓 · "+action;
        }
        JSONObject e=obj("branch",id,"stamp",now(),"model",model,"input",input,"reply",reply,"before",old,"after",next,"action",action,"reason",why,"proposal",draft);
        JSONArray drops=(JSONArray)info.remove("_drops");
        if(!old.equals(next)||step>=0||drops!=null){
            JSONObject mark=obj("prior",info.getJSONArray("tags"),"step",step<0?null:step);
            if(drops!=null)mark.put("drops",drops);
            e.put("mark",mark);
        }
        if(!old.equals(next)){
            remap(info,old,next,step,drops);
            b.put("dates",ages(b,next,t).toString()).put("memory",next);
        }
        return lab.insert("event",id,e);
    }
    int pick(JSONObject info,JSONArray tags,List<Integer> choices)throws Exception{
        int policy=info.getInt("policy");
        if(policy==4){
            long seed=info.getLong("seed")*48271L%2147483647L;
            info.put("seed",seed);
            return choices.get((int)(seed%choices.size()));
        }
        int keep=policy==0?0:policy==1?4:-1,found=-1;
        long best=Long.MAX_VALUE;
        for(int idx:choices){
            JSONArray tag=tags.getJSONArray(idx);
            long cost=tag.getInt(2)+(tag.getInt(0)==keep?1L<<32:0);
            if(cost<best){found=idx;best=cost;}
        }
        return found;
    }
    String[] admit(JSONObject info,String raw,String add,int cap,String reply,String why)throws Exception{
        List<String> pool=new ArrayList<>(Arrays.asList(lines(raw)));
        int n=pool.size(),used=size(raw);
        JSONArray tags=new JSONArray(info.getJSONArray("tags").toString());
        Set<String> seen=new HashSet<>(pool);
        int serial=info.getInt("serial");
        for(String s:lines(add))if(!s.trim().isEmpty()&&seen.add(s)){
            used+=size(s)+(pool.isEmpty()?0:1);
            pool.add(s);tags.put(tag(s,++serial));
        }
        if(n==pool.size())return new String[]{reply,raw,"重复跳过",why};
        if(used<=cap)return new String[]{reply,String.join("\n",pool),"新增",why};
        int policy=info.getInt("policy");
        String label=policies.getString(policy)+(policy==4?" · 种子 "+info.getLong("seed"):"");
        ArrayList<Integer> alive=new ArrayList<>();
        for(int i=0;i<pool.size();i++)alive.add(i);
        JSONArray drops=new JSONArray();
        if(policy==4){
            while(used>cap){
                int idx=pick(info,tags,alive);
                alive.remove(Integer.valueOf(idx));
                if(idx<n)drops.put(idx);
                used-=size(pool.get(idx))+1;
            }
        }else{
            long[] rank=new long[pool.size()];
            int keep=policy==0?0:policy==1?4:-1;
            for(int i=0;i<rank.length;i++){
                JSONArray t=tags.getJSONArray(i);
                rank[i]=t.getInt(2)+(t.getInt(0)==keep?1L<<32:0);
            }
            List<Integer> order=new ArrayList<>(alive);
            order.sort((a,b)->Long.compare(rank[a],rank[b]));
            Set<Integer> removed=new HashSet<>();
            for(int idx:order){
                if(used<=cap)break;
                removed.add(idx);
                if(idx<n)drops.put(idx);
                used-=size(pool.get(idx))+1;
            }
            alive.removeAll(removed);
        }
        if(alive.isEmpty()||alive.get(alive.size()-1)<n)return new String[]{reply,raw,"放弃写入",label+"，新内容未留下，原记忆不动。"+why};
        if(drops.length()>0&&new HashSet<>(pool.subList(0,n)).size()!=n)info.put("_drops",drops);
        List<String> kept=new ArrayList<>();
        for(int idx:alive)kept.add(pool.get(idx));
        return new String[]{reply,String.join("\n",kept),"容量取舍",label+"，淘汰 "+(pool.size()-alive.size())+" 条候选。"+why};
    }
    private static Set<String> tokens(String pattern,String text){
        Set<String> out=new HashSet<>();
        Matcher m=Pattern.compile(pattern).matcher(text);
        while(m.find())out.add(m.group());
        return out;
    }
    boolean grounded(String old,String next)throws Exception{
        Pattern neg=Pattern.compile(rules.getString("negative"));
        if(neg.matcher(old).find()!=neg.matcher(next).find())return false;
        String nums="[0-9]+(?:[.][0-9]+)?|[零一二三四五六七八九十百两]+岁";
        if(!tokens(nums,old).containsAll(tokens(nums,next)))return false;
        Matcher quotes=Pattern.compile("[“「\"]([^”」\"]+)[”」\"]").matcher(next);
        while(quotes.find())if(!old.contains(quotes.group(1)))return false;
        Set<String> symbols=tokens("[\\p{L}\\p{N}_]",next.toLowerCase(Locale.ROOT));
        int required=Math.min(2,symbols.size());
        symbols.retainAll(tokens("[\\p{L}\\p{N}_]",old.toLowerCase(Locale.ROOT)));
        return required>0&&symbols.size()>=required;
    }
    String[] transform(JSONObject b,JSONObject slot,int idx)throws Exception{
        String raw=b.getString("memory");
        String[] rows=lines(raw);
        boolean abstracting=idx>=0;
        require(size(raw)<=b.getInt("cap"),"记忆超限。");
        String text=abstracting?rows[idx]:raw;
        String system=b.getString("persona")+"\n"+rules.getString(abstracting?"distill":"release")+"\n长期记忆：\n"+text;
        String instruction=abstracting?rules.getJSONArray("steps").getString(Math.min(2,b.getJSONObject("study").getJSONArray("tags").getJSONArray(idx).getInt(1))):"现在，选一条可以遗忘的记忆。";
        if(abstracting&&b.getJSONObject("study").getJSONArray("tags").getJSONArray(idx).getInt(1)>=2&&
           (Pattern.compile(rules.getString("negative")).matcher(text).find()||!Pattern.compile(rules.getString("value")).matcher(text).find()))
            instruction=rules.getString("neutral");
        String answer=lab.model.call(slot,system,instruction,2);
        String tick=String.valueOf((char)96),fence=tick+tick+tick;
        JSONObject result=new JSONObject(answer.replaceFirst("^"+fence+"(?:json)?\\s*","").replaceFirst("\\s*"+fence+"$",""));
        for(String key:new String[]{"action","reason","memory"})require(result.opt(key) instanceof String,"取舍结果无效。");
        String action=result.getString("action").trim(),why=result.getString("reason").trim(),next=result.getString("memory").trim();
        if(why.length()>180)why=why.substring(0,Character.isHighSurrogate(why.charAt(179))?179:180);
        require(!why.isEmpty()&&size(why)>0,"缺少取舍理由。");
        if(action.equals("keep"))return new String[]{raw,"决定保留",why};
        require(action.equals("rewrite")&&!next.isEmpty(),"未得到有效的取舍结果。");
        if(abstracting){
            if(size(next)>=size(text)||next.contains("\n")||next.contains("\r")||Arrays.asList(rows).contains(next))
                return new String[]{raw,"未能缩短","提炼未得到更短且独立的一条记忆。"+why};
            if(!grounded(text,next))return new String[]{raw,"来源存疑","提炼缺少原文依据，保留原记忆。"};
            rows[idx]=next;
            return new String[]{String.join("\n",rows),"逐层抽象",why};
        }
        List<String> rest=new ArrayList<>(Arrays.asList(rows));
        for(int i=0;i<rows.length;i++)if(rows[i].trim().equals(next)){
            b.getJSONObject("study").put("_drops",new JSONArray().put(i));
            rest.remove(i);
            return new String[]{String.join("\n",rest),"自主遗忘",why};
        }
        return new String[]{raw,"决定保留","没有精确选中一整行，保留原记忆。"};
    }
    void compress(JSONObject b,JSONObject slot,int idx,long t)throws Exception{
        String[] rows=lines(b.getString("memory"));
        require(idx>=0&&idx<rows.length&&!rows[idx].trim().isEmpty(),"请选择有效的记忆行。");
        require(b.getJSONObject("study").getJSONArray("tags").getJSONArray(idx).getInt(1)<3,"这条记忆已经完成三次提炼。");
        String[] r=transform(b,slot,idx);
        change(b,Inference.label(slot),"","",r[0],r[1],r[2],r[0].equals(b.getString("memory"))?-1:idx,false,t);
    }
    void forget(JSONObject b,JSONObject slot,JSONObject p,boolean direct,long t)throws Exception{
        JSONObject info=b.getJSONObject("study");
        int policy=info.getInt("policy"),idx;
        List<String> rows=new ArrayList<>(Arrays.asList(lines(b.getString("memory"))));
        List<Integer> choices=new ArrayList<>();
        for(int i=0;i<rows.size();i++)if(!rows.get(i).trim().isEmpty())choices.add(i);
        String why;
        if(direct){
            idx=integer(p,"index");
            require(Boolean.TRUE.equals(p.opt("confirm"))&&choices.contains(idx),"请确认要遗忘的记忆。");
            why=p.optString("reason","").trim();
            if(why.isEmpty())why="实验者选择移除这条记忆。";
            if(why.length()>180)why=why.substring(0,Character.isHighSurrogate(why.charAt(179))?179:180);
        }else{
            if(choices.isEmpty()){
                change(b,"实验条件","","",b.getString("memory"),"没有可遗忘的内容","当前没有有效记忆。",-1,false,t);
                return;
            }
            if(policy==3){
                String[] r=transform(b,slot,-1);
                change(b,Inference.label(slot),"","",r[0],r[1],r[2],-1,false,t);
                return;
            }
            why=policies.getString(policy)+(policy==4?" · 种子 "+info.getLong("seed"):"，同等条件下先放下较早写入的记忆")+"。";
            idx=pick(info,info.getJSONArray("tags"),choices);
        }
        info.put("_drops",new JSONArray().put(idx));
        rows.remove(idx);
        change(b,direct?"实验者":"实验条件","","",String.join("\n",rows),"主动遗忘",why,-1,direct,t);
    }
    void chat(JSONObject b,JSONObject slot,String input,JSONArray due,long t)throws Exception{
        String user=input.trim();
        require(!user.isEmpty()&&size(user)<=4096,"每次输入限 1 至 4096 字节。");
        String raw=b.getString("memory"),before=decay(b,t);
        JSONObject info=b.getJSONObject("study");
        if(!raw.equals(before))change(b,"实验时钟","","",before,"时间衰减","按行移除已到期记忆。",-1,true,t);
        String[] r=lab.model.turn(slot,b.getString("persona"),before,b.getInt("cap"),user,false,this,info.getInt("policy")==3?null:info);
        change(b,Inference.label(slot),user,r[0],r[1],r[2],r[3],-1,false,t);
        int turns=info.getInt("turns")+1,interval=info.getInt("interval"),auto=info.getInt("auto");
        info.put("turns",turns);
        if(auto>0&&turns%auto==0&&b.getInt("manual")==0){
            int best=-1,depth=Integer.MAX_VALUE,longest=0;
            String[] rows=lines(b.getString("memory"));
            for(int i=0;i<rows.length;i++){
                int length=size(rows[i].trim()),level=info.getJSONArray("tags").getJSONArray(i).getInt(1);
                if(length>=18&&level<3&&(level<depth||(level==depth&&length>longest))){best=i;depth=level;longest=length;}
            }
            if(best>=0){
                try{compress(b,slot,best,t);}
                catch(IllegalArgumentException|IllegalStateException|java.io.IOException|JSONException e){
                    change(b,"实验条件","","",b.getString("memory"),"抽象未完成","模型请求或输出无效，本轮对话仍保留。",-1,true,t);
                }
            }
        }
        if(interval>0&&turns%interval==0)due.put(obj("branch",b.getInt("id"),"rev",b.getInt("rev")+1));
    }
    JSONObject split(JSONObject b,JSONObject p)throws Exception{
        String name=p.getString("name").trim();
        require(!name.isEmpty()&&name.length()<=30,"实验组名称应为 1 至 30 字。");
        JSONArray ids=new JSONArray();
        int seed=1+new Random().nextInt(2147483646);
        for(int i=0;i<5;i++){
            String title=name+" · "+(char)('A'+i)+" "+policies.getString(i);
            int id=lab.create(b,"clone",obj("name",title)).getInt("branch");
            ids.put(id);
            JSONObject row=lab.get("branch",id);
            row.put("manual",0);
            row.getJSONObject("study").put("seed",seed).put("policy",i).put("groupId",ids.getInt(0));
            lab.save("branch",id,0,row);
        }
        return obj("ids",ids,"branch",ids.getInt(0));
    }
    int observe(JSONObject b,JSONObject slot,String batch,String suite)throws Exception{
        int id=b.getInt("id"),cap=b.getInt("cap");
        String memory=b.getString("memory"),persona=b.getString("persona");
        JSONArray questions=rules.getJSONArray(suite.equals("transfer")?"transfer":"questions"),answers=new JSONArray(),notes=new JSONArray();
        for(int i=0;i<questions.length();i++){
            if(progress!=null)progress.check();
            answers.put(lab.model.probe(slot,persona,memory,cap,questions.getString(i)));
            if(progress!=null)progress.done++;
            notes.put(JSONObject.NULL);
        }
        return lab.insert("observation",id,obj("branch",id,"stamp",now(),"model",Inference.label(slot),"rev",b.getInt("rev"),
                "memory",memory,"persona",persona,"cap",cap,"turns",b.getJSONObject("study").getInt("turns"),
                "batch",batch,"suite",suite,"questions",questions,"answers",answers,"notes",notes));
    }
    void annotate(JSONObject b,JSONObject p)throws Exception{
        int bid=b.getInt("id"),id=integer(p,"id"),idx=integer(p,"index");
        JSONObject row=lab.get("observation",id);
        JSONArray notes=row.getJSONArray("notes"),labels=p.getJSONArray("labels");
        String note=p.getString("note").trim();
        require(row.getInt("branch")==bid&&idx>=0&&idx<notes.length()&&labels.length()<=5&&size(note)<=1024,"请检查当前快照及标注内容。");
        require(notes.get(idx).toString().equals(p.get("previous").toString()),"这条标注已改变，请刷新。");
        TreeSet<Integer> tags=new TreeSet<>();
        for(int i=0;i<labels.length();i++){
            int n=labels.getInt(i);
            require(labels.get(i) instanceof Integer&&n>=0&&n<5,"未知观察项。");
            tags.add(n);
        }
        notes.put(idx,obj("labels",new JSONArray(tags),"note",note));
        lab.save("observation",id,bid,row);
    }
    JSONObject run(JSONObject b,String op,JSONObject p,long t)throws Exception{
        int bid=b.getInt("id");
        JSONObject info=b.getJSONObject("study");
        if(op.equals("split"))return split(b,p);
        if(op.equals("annotate")){annotate(b,p);return obj("branch",bid);}
        if(op.equals("schedule")||op.equals("tag")){
            String why,action;
            if(op.equals("schedule")){
                int auto=integer(p,"auto"),interval=integer(p,"interval");
                require(auto>=0&&auto<=1000&&interval>=0&&interval<=1000,"间隔需为 0 至 1000 的整数。");
                require((auto==0&&interval==0)||Boolean.TRUE.equals(p.opt("confirm")),"请先确认模型调用。");
                info.put("auto",auto).put("interval",interval);
                action="实验设置";
                why="行为观察"+(interval>0?"每 "+interval+" 轮":"关闭")+"，自动抽象"+(auto>0?"每 "+auto+" 轮":"关闭")+"。";
            }else{
                int idx=integer(p,"index"),value=integer(p,"kind");
                JSONArray tag=info.getJSONArray("tags").getJSONArray(idx),types=rules.getJSONArray("types");
                if(value==tag.getInt(0))return obj("branch",bid);
                why="第 "+(idx+1)+" 行从"+types.getString(tag.getInt(0))+"改为"+types.getString(value)+"。仅调整实验标签。";
                tag.put(0,value);
                action="分类校正";
            }
            lab.log(bid,"实验者","","",b.getString("memory"),b.getString("memory"),action,why,null);
            lab.update(b);
            return obj("branch",bid);
        }
        boolean group=Arrays.asList("groupChat","groupLoss","groupObserve").contains(op);
        boolean read=op.equals("groupObserve")||op.equals("observe");
        JSONArray targets=new JSONArray(),ids=new JSONArray(),due=new JSONArray();
        if(group){
            int groupId=info.getInt("groupId");
            JSONArray all=lab.all("branch",-1),rev=p.getJSONArray("revisions");
            require(groupId>0&&rev.length()==5&&Boolean.TRUE.equals(p.opt("confirm")),"请先确认实验分支与调用次数。");
            for(int i=0;i<all.length();i++){
                JSONObject row=all.getJSONObject(i);
                JSONObject m=row.getJSONObject("study");
                if(m.getInt("groupId")!=groupId)continue;
                require(row.getInt("rev")==rev.getInt(targets.length()),"分支已改变，请刷新。");
                require(read||row.getInt("manual")==0,"请先将五个分支都切回自主取舍。");
                require(read||m.getInt("turns")==info.getInt("turns"),"请先补齐各分支的对话轮数。");
                targets.put(row);
            }
            require(targets.length()==5,"实验组不完整。");
            if(op.equals("groupChat")){
                JSONArray texts=p.getJSONArray("texts");
                require(texts.length()==5,"需要五条输入。");
                for(int i=0;i<5;i++)require(texts.get(i) instanceof String&&!texts.getString(i).trim().isEmpty()&&size(texts.getString(i).trim())<=4096,"请检查各分支的输入。");
            }
        }else targets.put(b);
        String batch=UUID.randomUUID().toString(),suite=p.optString("suite","five");
        require(suite.equals("transfer")||suite.equals("five"),"请选择已有题组。");
        for(int i=0;i<targets.length();i++){
            JSONObject row=targets.getJSONObject(i),slot=lab.get("slot",row.getInt("slot"));
            if(read){ids.put(observe(row,slot,batch,suite));continue;}
            if(progress!=null)progress.check();
            switch(op){
                case "abstract":compress(row,slot,integer(p,"index"),t);break;
                case "forget":case "groupLoss":forget(row,slot,p,op.equals("forget"),t);break;
                case "chat":case "groupChat":chat(row,slot,group?p.getJSONArray("texts").getString(i):p.getString("text"),due,t);break;
                default:throw new IllegalArgumentException("未知操作。");
            }
            if(progress!=null)progress.done++;
            lab.update(row);
        }
        return read?obj("ids",ids):obj("branch",bid,"_due",due);
    }
}
