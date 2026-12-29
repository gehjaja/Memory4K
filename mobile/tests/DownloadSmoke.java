package cn.memory4k.lab;
import java.net.URL;
import java.util.Arrays;
public class DownloadSmoke {
    public static void main(String[] args)throws Exception{
        for(String address:new String[]{"http://huggingface.co/","https://example.com/","https://fakehuggingface.co/"})
            if(ModelDownload.allowed(new URL(address)))throw new AssertionError();
        ModelDownload.fetch(2497281120L,input->{
            if(!Arrays.equals(input.readNBytes(4),new byte[]{71,71,85,70}))throw new AssertionError("GGUF");
            System.out.println("PASS actual model source, TLS redirects, GGUF header");
        });
    }
}
