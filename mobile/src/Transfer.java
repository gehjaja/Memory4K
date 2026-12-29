package cn.memory4k.lab;

import java.security.MessageDigest;
import java.security.cert.*;
import java.net.*;
import javax.net.ssl.*;
import java.io.*;
import org.json.*;
import static cn.memory4k.lab.Lab.*;
import static java.nio.charset.StandardCharsets.UTF_8;

/** Single-use LAN transfer. Only the certificate bound by the displayed QR is accepted.
 * HttpsURLConnection still checks the literal IPv4 host against the certificate SAN. */
final class Transfer {
    interface Importer { void receive(InputStream input)throws Exception; }
    static JSONObject exchange(JSONObject request,Importer importer)throws Exception{
        String[] fields=request.getString("code").trim().split("\\|",-1);
        require(fields.length==6&&fields[0].equals("M4K1"),"配对串格式无效。");
        String ip=fields[2],mode=fields[1],pin=fields[4],token=fields[5];
        require(mode.equals("model")||mode.equals("send")||mode.equals("receive"),"未知方向。");
        require(ip.matches("(10\\.|172\\.(1[6-9]|2\\d|3[01])\\.|192\\.168\\.)[0-9.]+")&&ip.split("\\.",-1).length==4,"需要同一局域网中的 IPv4 地址。");
        for(String octet:ip.split("\\."))require(octet.matches("0|[1-9][0-9]{0,2}")&&Integer.parseInt(octet)<=255,"地址无效。");
        require(fields[3].matches("[1-9]\\d{3,4}")&&pin.matches("[a-f0-9]{64}")&&token.matches("[a-zA-Z0-9_-]{43}"),"配对信息不完整。");
        int port=Integer.parseInt(fields[3]);
        require(port>=1024&&port<=65535,"端口无效。");
        final byte[] expected=new byte[32];
        for(int i=0;i<32;i++)expected[i]=(byte)Integer.parseInt(pin.substring(i*2,i*2+2),16);
        X509TrustManager pinned=new X509TrustManager(){
            public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
            public void checkClientTrusted(X509Certificate[] cert,String type)throws CertificateException{throw new CertificateException();}
            public void checkServerTrusted(X509Certificate[] chain,String type)throws CertificateException{
                if(chain==null||chain.length==0)throw new CertificateException();
                chain[0].checkValidity();
                try{
                    byte[] actual=MessageDigest.getInstance("SHA-256").digest(chain[0].getEncoded());
                    if(!MessageDigest.isEqual(actual,expected))throw new CertificateException("certificate mismatch");
                }catch(java.security.NoSuchAlgorithmException e){throw new CertificateException(e);}
            }
        };
        SSLContext tls=SSLContext.getInstance("TLS");
        tls.init(null,new TrustManager[]{pinned},null);
        HttpsURLConnection h=(HttpsURLConnection)new URL("https://"+ip+":"+port+"/v1").openConnection(Proxy.NO_PROXY);
        try{
            h.setSSLSocketFactory(tls.getSocketFactory());
            h.setConnectTimeout(10000);h.setReadTimeout(30000);h.setUseCaches(false);
            h.setInstanceFollowRedirects(false);
            h.setRequestProperty("Authorization","Bearer "+token);
            h.setRequestProperty("Accept-Encoding","identity");
            if(mode.equals("receive")){
                JSONObject m=request.getJSONObject("payload");
                int cap=m.getInt("cap");
                String memory=m.getString("memory"),persona=m.getString("persona");
                require((cap==1024||cap==4096||cap==16384)&&size(memory)<=cap&&size(persona)<=2048,"记忆超出容量。");
                byte[] raw=obj("format","memory4k-1","cap",cap,"persona",persona,"memory",memory).toString().getBytes(UTF_8);
                h.setDoOutput(true);h.setRequestMethod("POST");h.setFixedLengthStreamingMode(raw.length);
                h.setRequestProperty("Content-Type","application/json; charset=utf-8");
                try(OutputStream out=h.getOutputStream()){out.write(raw);}
            }
            require(h.getResponseCode()==200,"配对失败，请在电脑重新生成二维码。");
            if(mode.equals("model")){
                require(h.getContentLengthLong()==Inference.LENGTH,"模型文件不匹配。");
                try(InputStream in=h.getInputStream()){importer.receive(in);}
                return obj("ok",true);
            }
            String text=read(h.getInputStream(),128000);
            if(mode.equals("receive"))require(text.equals("OK"),"电脑未确认收到。");
            return obj("text",text);
        }catch(SSLException e){throw new IllegalArgumentException("无法核验电脑身份，请检查时间并重新扫码。");}
        catch(IOException e){throw new IllegalArgumentException("连接中断或超时，请检查 Wi-Fi、电脑防火墙与配对有效期。");}
        finally{h.disconnect();}
    }
}
