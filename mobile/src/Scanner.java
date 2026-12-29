package cn.memory4k.lab;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.hardware.Camera;
import android.net.Uri;
import android.os.Bundle;
import android.view.*;
import android.widget.*;
import java.io.InputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import com.google.zxing.*;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeReader;

@SuppressWarnings("deprecation")
public final class Scanner extends Activity implements SurfaceHolder.Callback {
    private Camera camera;
    private SurfaceHolder holder;
    private boolean resumed,reading;
    private final ExecutorService decoder=Executors.newSingleThreadExecutor();
    @Override protected void onCreate(Bundle state){
        super.onCreate(state);
        FrameLayout layout=new FrameLayout(this);
        SurfaceView view=new SurfaceView(this);
        view.getHolder().addCallback(this);
        layout.addView(view);
        TextView info=new TextView(this);
        info.setText("请对准电脑上的一次性二维码\n图片只在手机本地识别");
        info.setGravity(Gravity.CENTER);info.setPadding(24,32,24,32);
        info.setTextColor(0xffffffff);info.setTextSize(17);info.setBackgroundColor(0xbf103e31);
        layout.addView(info,new FrameLayout.LayoutParams(-1,-2,Gravity.TOP));
        Button cancel=new Button(this);cancel.setText("取消扫描");cancel.setOnClickListener(v->finish());
        layout.addView(cancel,new FrameLayout.LayoutParams(-2,-2,Gravity.CENTER_HORIZONTAL|Gravity.BOTTOM));
        setContentView(layout);
        if(checkSelfPermission(android.Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{android.Manifest.permission.CAMERA},8);
    }
    private static String decode(LuminanceSource source)throws Exception{
        String code=new QRCodeReader().decode(new BinaryBitmap(new HybridBinarizer(source))).getText();
        if(!code.startsWith("M4K1|")||code.length()>240)throw new IllegalArgumentException("请使用电脑端生成的配对二维码。");
        return code;
    }
    static String decodeImage(android.content.Context ctx,Uri uri)throws Exception{
        BitmapFactory.Options opt=new BitmapFactory.Options();
        opt.inJustDecodeBounds=true;
        try(InputStream in=ctx.getContentResolver().openInputStream(uri)){BitmapFactory.decodeStream(in,null,opt);}
        if(opt.outWidth<=0||opt.outHeight<=0)throw new IllegalArgumentException("请选择二维码图片。");
        opt.inSampleSize=1;
        while(Math.max(opt.outWidth,opt.outHeight)/opt.inSampleSize>2048)opt.inSampleSize*=2;
        opt.inJustDecodeBounds=false;
        Bitmap b;
        try(InputStream in=ctx.getContentResolver().openInputStream(uri)){b=BitmapFactory.decodeStream(in,null,opt);}
        if(b==null)throw new IllegalArgumentException("图片解析失败。");
        int w=b.getWidth(),h=b.getHeight();
        int[] rgb=new int[w*h];b.getPixels(rgb,0,w,0,0,w,h);b.recycle();
        return decode(new RGBLuminanceSource(w,h,rgb));
    }
    @Override public void onRequestPermissionsResult(int req,String[] names,int[] results){
        super.onRequestPermissionsResult(req,names,results);
        if(results.length==0||results[0]!=PackageManager.PERMISSION_GRANTED){finish();return;}
        open();
    }
    @Override public void surfaceCreated(SurfaceHolder h){holder=h;open();}
    @Override public void surfaceChanged(SurfaceHolder h,int fmt,int w,int height){}
    @Override public void surfaceDestroyed(SurfaceHolder h){holder=null;stopCamera();}
    @Override public void onResume(){super.onResume();resumed=true;open();}
    @Override public void onPause(){resumed=false;stopCamera();super.onPause();}
    @Override public void onDestroy(){decoder.shutdownNow();super.onDestroy();}
    private void stopCamera(){
        if(camera!=null){
            camera.setPreviewCallback(null);
            camera.release();camera=null;
        }
    }
    private void open(){
        if(camera!=null||!resumed||holder==null||checkSelfPermission(android.Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED)return;
        try{
            camera=Camera.open();
            Camera.Parameters p=camera.getParameters();
            if(p.getSupportedFocusModes()!=null&&p.getSupportedFocusModes().contains(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE))
                p.setFocusMode(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE);
            for(Camera.Size sz:p.getSupportedPreviewSizes())if(sz.width==1280&&sz.height==720)p.setPreviewSize(sz.width,sz.height);
            p.setPreviewFormat(android.graphics.ImageFormat.NV21);
            camera.setParameters(p);camera.setDisplayOrientation(90);
            camera.setPreviewDisplay(holder);
            Camera.Size size=camera.getParameters().getPreviewSize();
            camera.setPreviewCallback((image,c)->{
                if(reading||image==null||!resumed)return;
                reading=true;
                decoder.execute(()->{
                    try{
                        String s=decode(new PlanarYUVLuminanceSource(image,size.width,size.height,0,0,size.width,size.height,false));
                        runOnUiThread(()->{if(resumed){setResult(RESULT_OK,new Intent().putExtra("code",s));finish();}});
                    }catch(Exception ignored){runOnUiThread(()->reading=false);}
                });
            });
            camera.startPreview();
        }catch(Exception e){Toast.makeText(this,"相机不可用，可使用配对串。",Toast.LENGTH_SHORT).show();finish();}
    }
}
