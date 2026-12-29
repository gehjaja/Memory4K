package cn.memory4k.lab;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.webkit.*;
import android.widget.Toast;
import android.util.Base64;
import java.util.*;
import java.io.*;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;
import org.json.*;

public final class Main extends Activity {
    private static final String BASE="https://offline.memory4k.invalid/";
    private static final String[] ASSETS={"index.html","style.css","phone.css","ui.js","study.js","study.css","review.js","phone.js","transfer.js","icon.svg"};
    private static final ExecutorService queue=Executors.newSingleThreadExecutor();
    private static volatile Lab lab;
    private WebView web;
    private String pendingExport;
    private int pendingId=-1;
    private boolean active;
    private volatile boolean cancelImport;
    private static final int IMPORT=120,EXPORT=121,READ_MEMORY=122,SCAN=123,PHOTO=124;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        web=new WebView(this);
        setContentView(web);
        web.setBackgroundColor(0xfff4f5ef);
        WebSettings opts=web.getSettings();
        opts.setJavaScriptEnabled(true);opts.setDomStorageEnabled(true);
        opts.setAllowContentAccess(false);opts.setAllowFileAccess(false);
        opts.setJavaScriptCanOpenWindowsAutomatically(false);
        opts.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        opts.setBlockNetworkLoads(true);
        opts.setSaveFormData(false);
        web.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest req){return true;}
            @Override public WebResourceResponse shouldInterceptRequest(WebView view,WebResourceRequest req){
                String url=req.getUrl().toString();
                if(url.startsWith(BASE)){
                    String asset=url.substring(BASE.length());
                    if(Arrays.asList(ASSETS).contains(asset))try{
                        String type=asset.endsWith(".css")?"text/css":asset.endsWith(".js")?"text/javascript":asset.endsWith(".svg")?"image/svg+xml":"text/html";
                        return new WebResourceResponse(type,"UTF-8",getAssets().open(asset));
                    }catch(IOException ignored){}
                }
                return new WebResourceResponse("text/plain","utf-8",new ByteArrayInputStream(new byte[0]));
            }
        });
        web.addJavascriptInterface(new Bridge(),"Phone");
        active=true;
        web.loadUrl(BASE+"index.html");
    }
    @Override public void onBackPressed(){
        if(web==null){super.onBackPressed();return;}
        web.evaluateJavascript("typeof phoneBack==='function'&&phoneBack()",r->{
            if(!"true".equals(r)&&active)moveTaskToBack(true);
        });
    }
    @Override public void onDestroy(){
        active=false;
        if(web!=null){web.removeJavascriptInterface("Phone");web.destroy();web=null;}
        super.onDestroy();
    }
    private void awake(boolean on){
        if(on)getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }
    private void complete(int id,JSONObject data,String error){
        String value=Base64.encodeToString((error==null?data.toString():JSONObject.quote(error)).getBytes(StandardCharsets.UTF_8),Base64.NO_WRAP);
        runOnUiThread(()->{
            if(!active)return;
            awake(false);
            web.evaluateJavascript("window.phoneResult("+id+",'"+value+"',"+(error!=null)+")",null);
        });
    }
    private void progress(int value){
        runOnUiThread(()->{if(active)web.evaluateJavascript("window.phoneProgress("+value+")",null);});
    }
    private final class Bridge {
        @JavascriptInterface public int studyProgress(String ticket,boolean cancel){return lab==null?-1:lab.study.status(ticket,cancel);}
        @JavascriptInterface public void cancelModelImport(){cancelImport=true;}
        @JavascriptInterface public void send(int id,String op,String payload){
            if(id<0||op==null||payload==null)return;
            runOnUiThread(()->{
                if(!active)return;
                if(!op.equals("state"))awake(true);
                if(op.equals("lan")||op.equals("import")||op.equals("download"))cancelImport=false;
                if(op.equals("import")||op.equals("export")||op.equals("readMemory")||op.equals("scan")||op.equals("photo")){
                    if(pendingId!=-1){complete(id,null,"文件选择器已打开。");return;}
                    try{
                        pendingId=id;
                        if(op.equals("scan")){startActivityForResult(new Intent(Main.this,Scanner.class),SCAN);return;}
                        if(op.equals("photo")){
                            startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*"),PHOTO);
                            return;
                        }
                        if(!op.equals("export")){
                            Intent pick=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                            startActivityForResult(pick,op.equals("import")?IMPORT:READ_MEMORY);
                        }else{
                            JSONObject obj=new JSONObject(payload);
                            pendingExport=obj.getString("text");
                            Intent save=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                               .setType("text/plain").putExtra(Intent.EXTRA_TITLE,obj.getString("name").replaceAll("[/\\\\:*?\"<>|]","_"));
                            startActivityForResult(save,EXPORT);
                        }
                    }catch(Exception e){pendingId=-1;pendingExport=null;complete(id,null,"无法打开系统文件选择器。");}
                    return;
                }
                queue.execute(()->{
                    try{
                        Lab.require(payload.length()<180000,"请求过长。");
                        if(op.equals("download")){
                            Lab.require(new JSONObject(payload).optBoolean("confirm"),"需确认下载模型。");
                            Lab.require(getFilesDir().getUsableSpace()>Inference.LENGTH+64000000L,"请预留至少 2.6 GB 内部空间。");
                            progress(0);
                            try{ModelDownload.fetch(Inference.LENGTH,Main.this::importModel);}
                            catch(IOException e){throw new IllegalArgumentException(cancelImport?"已取消下载。":"下载中断或文件大小不符，请检查网络和存储空间，或改用局域网直传。");}
                            complete(id,new JSONObject(),null);
                            return;
                        }
                        if(op.equals("lan")){
                            complete(id,Transfer.exchange(new JSONObject(payload),Main.this::importModel),null);
                            return;
                        }
                        if(op.equals("license")){
                            complete(id,Lab.obj("text",Lab.read(getAssets().open("notices.txt"),900000)),null);
                            return;
                        }
                        if(lab==null)lab=new Lab(getApplicationContext());
                        JSONObject result=lab.dispatch(op,new JSONObject(payload));
                        complete(id,result,null);
                    }catch(IllegalArgumentException|IllegalStateException e){
                        complete(id,null,e.getMessage()==null?"当前操作失败。":e.getMessage());
                    }catch(JSONException e){complete(id,null,"数据格式不兼容，请检查模型能否返回 JSON，原档案已保留。");}
                    catch(java.security.GeneralSecurityException e){complete(id,null,"系统密钥不可用，请重新输入 API Key。");}
                    catch(Exception e){complete(id,null,"无法完成操作，请检查可用空间、模型与配置。");}
                });
            });
        }
    }
    @Override protected void onActivityResult(int request,int result,Intent intent){
        super.onActivityResult(request,result,intent);
        int id=pendingId;pendingId=-1;
        String content=pendingExport;pendingExport=null;
        if(id==-1)return;
        if(request==SCAN){
            if(result==RESULT_OK&&intent!=null){
                try{complete(id,Lab.obj("code",intent.getStringExtra("code")),null);}
                catch(Exception e){complete(id,null,"无法读取二维码。");}
            }else complete(id,null,"未扫码，可选择图片或粘贴配对串。");
            return;
        }
        if(result!=RESULT_OK||intent==null||intent.getData()==null){complete(id,null,"已取消文件选择。");return;}
        Uri uri=intent.getData();
        if(!"content".equals(uri.getScheme())){complete(id,null,"仅支持系统文件选择器提供的文件。");return;}
        queue.execute(()->{
            try{
                if(request==PHOTO){
                    try{complete(id,Lab.obj("code",Scanner.decodeImage(this,uri)),null);}
                    catch(Exception e){complete(id,null,"未识别二维码，请选取清晰的配对图片。");}
                    return;
                }
                if(request==READ_MEMORY){
                    String raw=Lab.read(getContentResolver().openInputStream(uri),128000);
                    complete(id,Lab.obj("text",raw),null);
                    return;
                }
                if(request==IMPORT){
                    try(InputStream in=getContentResolver().openInputStream(uri)){importModel(in);}
                }else if(request==EXPORT){
                    try(OutputStream out=getContentResolver().openOutputStream(uri,"wt")){
                        out.write(content.getBytes(StandardCharsets.UTF_8));
                    }
                }
                complete(id,new JSONObject(),null);
            }catch(IllegalArgumentException e){complete(id,null,e.getMessage());}
            catch(Exception e){complete(id,null,"文件读写失败。请检查剩余空间和文件权限。");}
        });
    }
    private void importModel(InputStream in)throws Exception{
        File target=Inference.modelFile(this);
        File tmp=new File(getFilesDir(),"incoming.tmp");
        if(tmp.exists())tmp.delete();
        Lab.require(getFilesDir().getUsableSpace()>Inference.LENGTH+64000000L,"内部剩余空间不足，请至少预留 2.6 GB。");
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        long total=0;int last=-1;
        try{
            try(FileOutputStream out=new FileOutputStream(tmp)){
                byte[] block=new byte[1024*1024];int n;
                progress(0);
                while((n=in.read(block))!=-1){
                    Lab.require(!cancelImport,"已取消导入，原模型未改变。");
                    total+=n;
                    Lab.require(total<=Inference.LENGTH,"文件过大，请选择电脑端的 qwen3.gguf。");
                    digest.update(block,0,n);out.write(block,0,n);
                    int pct=(int)(100*total/Inference.LENGTH);
                    if(pct>=last+2){progress(pct);last=pct;}
                }
                out.getFD().sync();
            }
            StringBuilder hash=new StringBuilder();
            for(byte v:digest.digest())hash.append(String.format(Locale.ROOT,"%02x",v&255));
            Lab.require(total==Inference.LENGTH&&Inference.HASH.equals(hash.toString()),"文件校验未通过，请选择完整的 Qwen3-4B-Instruct-2507-Q4_K_M.gguf。");
            Lab.require(!cancelImport,"已取消导入，原模型未改变。");
            if(!tmp.renameTo(target))throw new IOException("rename");
        }finally{if(tmp.exists())tmp.delete();}
    }
}
