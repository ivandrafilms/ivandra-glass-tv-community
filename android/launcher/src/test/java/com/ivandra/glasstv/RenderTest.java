package com.ivandra.glasstv;
import org.junit.Test;import org.junit.runner.RunWith;import org.robolectric.*;import org.robolectric.annotation.*;import android.graphics.*;import android.view.*;import java.io.*;import static org.junit.Assert.*;import android.content.*;import android.content.pm.*;import org.robolectric.shadows.ShadowPackageManager;
@RunWith(RobolectricTestRunner.class) @Config(sdk=28,qualifiers="w1920dp-h1080dp-land-mdpi") @GraphicsMode(GraphicsMode.Mode.NATIVE)
public class RenderTest {
 @Test public void renderActualAndroidViewTree() throws Exception {
  ShadowPackageManager pm=Shadows.shadowOf(RuntimeEnvironment.getApplication().getPackageManager());
  for(int i=0;i<6;i++){ResolveInfo r=new ResolveInfo();r.activityInfo=new ActivityInfo();r.activityInfo.packageName="synthetic.app"+i;r.activityInfo.name="Main";r.activityInfo.enabled=true;r.activityInfo.applicationInfo=new ApplicationInfo();r.activityInfo.applicationInfo.enabled=true;r.activityInfo.applicationInfo.packageName=r.activityInfo.packageName;r.nonLocalizedLabel="Demo "+(i+1);pm.addResolveInfoForIntent(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER),r);}
  RuntimeEnvironment.getApplication().getSharedPreferences("visual",0).edit().putString("favorites","synthetic.app0,synthetic.app1,synthetic.app2,synthetic.app3,synthetic.app4,synthetic.app5").commit();
  try(org.robolectric.android.controller.ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup().visible()){
  View v=c.get().getWindow().getDecorView();v.measure(View.MeasureSpec.makeMeasureSpec(1920,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(1080,View.MeasureSpec.EXACTLY));v.layout(0,0,1920,1080);c.windowFocusChanged(true);java.lang.reflect.Field df=MainActivity.class.getDeclaredField("dock");df.setAccessible(true);((android.widget.LinearLayout)df.get(c.get())).getChildAt(0).requestFocusFromTouch();Bitmap b=Bitmap.createBitmap(1920,1080,Bitmap.Config.ARGB_8888);v.draw(new Canvas(b));try(FileOutputStream out=new FileOutputStream("/tmp/glass-alpha-view-api28.png")){assertTrue(b.compress(Bitmap.CompressFormat.PNG,100,out));}b.recycle();
 }}
}
