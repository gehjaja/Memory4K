package cn.memory4k.lab;

import java.io.InputStream;
import java.io.IOException;
import java.net.URL;
import java.util.Locale;
import javax.net.ssl.HttpsURLConnection;

final class ModelDownload {
    private static final String SOURCE="https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf?download=true";
    interface Destination {void write(InputStream in)throws Exception;}
    static boolean allowed(URL url){
        String h=url.getHost().toLowerCase(Locale.ROOT);
        return "https".equals(url.getProtocol())&&url.getUserInfo()==null&&(url.getPort()==-1||url.getPort()==443)
          &&(h.equals("huggingface.co")||h.endsWith(".huggingface.co")||h.endsWith(".hf.co"));
    }
    static void fetch(long length,Destination dest)throws Exception{
        URL url=new URL(SOURCE);
        for(int i=0;i<6;i++){
            if(!allowed(url))throw new IOException("redirect");
            HttpsURLConnection c=(HttpsURLConnection)url.openConnection();
            try{
                c.setUseCaches(false);
                c.setInstanceFollowRedirects(false);
                c.setConnectTimeout(18000);
                c.setReadTimeout(45000);
                c.setRequestProperty("Accept-Encoding","identity");
                int status=c.getResponseCode();
                if(status==301||status==302||status==303||status==307||status==308){
                    String location=c.getHeaderField("Location");
                    if(location==null)throw new IOException("redirect");
                    url=new URL(url,location);
                    continue;
                }
                if(status!=200)throw new IllegalArgumentException("下载失败，HTTP "+status+"。可改用局域网直传。");
                long size=c.getContentLengthLong();
                if(size>=0&&size!=length)throw new IOException("size");
                try(InputStream in=c.getInputStream()){dest.write(in);}
                return;
            }finally{c.disconnect();}
        }
        throw new IOException("too many redirects");
    }
}
