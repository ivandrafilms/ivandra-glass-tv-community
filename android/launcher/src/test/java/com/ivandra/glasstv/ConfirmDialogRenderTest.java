package com.ivandra.glasstv;
import com.ivandra.glasstv.photo.*;import org.junit.*;import org.junit.runner.RunWith;import org.robolectric.*;import org.robolectric.annotation.*;import org.robolectric.android.controller.ActivityController;import org.robolectric.shadows.*;import android.app.*;import android.graphics.*;import android.os.*;import android.view.*;import android.widget.*;import java.io.*;import java.lang.reflect.*;import java.nio.file.*;import java.util.*;import java.util.concurrent.atomic.*;import static org.junit.Assert.*;
/** Pixel-rendered confirmation dialog at two TV viewports. Synthetic native render:
 * proves layout/draw completeness inside the viewport, not physical TV scaling or focus. */
@RunWith(RobolectricTestRunner.class) @Config(sdk=28) @GraphicsMode(GraphicsMode.Mode.NATIVE)
public class ConfirmDialogRenderTest {
 File fixture=new File("src/test/resources/shared/photo-exchange-fixtures-v0.2.0/exchange/valido-1");
 PhotoImportStore.Source source(){return n->new FileInputStream(new File(fixture,n));}
 boolean confirm(MainActivity a,File f)throws IOException{try{Method m=MainActivity.class.getDeclaredMethod("confirmImported",File.class);m.setAccessible(true);return (Boolean)m.invoke(a,f);}catch(InvocationTargetException e){if(e.getCause() instanceof IOException)throw (IOException)e.getCause();throw new IOException(e.getCause());}catch(Exception e){throw new IOException(e);}}
 int[] bounds(View v,View root){int l=0,t=0;View c=v;while(c!=null&&c!=root){l+=c.getLeft();t+=c.getTop();if(!(c.getParent() instanceof View))break;c=(View)c.getParent();}return new int[]{l,t,l+v.getWidth(),t+v.getHeight()};}
 void renderAt(int w,int h,String out)throws Exception{
  ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup().visible();MainActivity a=c.get();
  PhotoImportStore s=new PhotoImportStore(Files.createTempDirectory("ivandra-render-confirm-").toFile(),p->{},d->{});
  AtomicReference<Object> outcome=new AtomicReference<>();
  Thread t=new Thread(()->{try{outcome.set(s.importFrom(source(),f->{confirm(a,f);return true;},file->{}));}catch(Exception e){outcome.set(e);}});
  t.start();
  AlertDialog dialog=null;for(int i=0;i<300;i++){Shadows.shadowOf(Looper.getMainLooper()).idle();if(ShadowDialog.getLatestDialog()instanceof AlertDialog){dialog=(AlertDialog)ShadowDialog.getLatestDialog();break;}Thread.sleep(10);}
  assertNotNull("confirmation dialog shown",dialog);
  View decor=dialog.getWindow().getDecorView();
  decor.measure(View.MeasureSpec.makeMeasureSpec(w,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(h,View.MeasureSpec.EXACTLY));
  decor.layout(0,0,w,h);Shadows.shadowOf(Looper.getMainLooper()).idle();
  android.widget.Button accept=dialog.getButton(AlertDialog.BUTTON_POSITIVE),cancel=dialog.getButton(AlertDialog.BUTTON_NEGATIVE);
  int[] ab=bounds(accept,decor),cb=bounds(cancel,decor);
  assertTrue("accept complete inside viewport "+Arrays.toString(ab),ab[0]>=0&&ab[1]>=0&&ab[2]<=w&&ab[3]<=h);
  assertTrue("cancel complete inside viewport "+Arrays.toString(cb),cb[0]>=0&&cb[1]>=0&&cb[2]<=w&&cb[3]<=h);
  Bitmap bitmap=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);decor.draw(new Canvas(bitmap));
  for(int[] r:new int[][]{ab,cb}){HashSet<Integer> colors=new HashSet<>();for(int x=r[0];x<r[2];x+=3)for(int y=r[1];y<r[3];y+=2)colors.add(bitmap.getPixel(x,y));assertTrue("button region actually rendered, colors="+colors.size(),colors.size()>4);}
  HashSet<Integer> previewColors=new HashSet<>();for(int x=w/4;x<w*3/4;x+=7)for(int y=h/4;y<h/2;y+=7)previewColors.add(bitmap.getPixel(x,y));
  assertTrue("preview photo region rendered, colors="+previewColors.size(),previewColors.size()>16);
  try(FileOutputStream fos=new FileOutputStream(out)){bitmap.compress(Bitmap.CompressFormat.PNG,100,fos);}bitmap.recycle();
  dialog.getButton(AlertDialog.BUTTON_NEGATIVE).performClick();Shadows.shadowOf(Looper.getMainLooper()).idle();
  for(int i=0;i<300&&t.isAlive();i++){Shadows.shadowOf(Looper.getMainLooper()).idle();Thread.sleep(10);}t.join(100);
  c.pause().stop().destroy();
 }
 @Test @Config(sdk=28,qualifiers="w1280dp-h720dp-land-mdpi") public void confirmDialogRendersCompleteAt720p()throws Exception{renderAt(1280,720,"/tmp/glass-confirm-1280x720.png");}
 @Test @Config(sdk=28,qualifiers="w1920dp-h1080dp-land-mdpi") public void confirmDialogRendersCompleteAt1080p()throws Exception{renderAt(1920,1080,"/tmp/glass-confirm-1920x1080.png");}
}
