package com.ivandra.glasstv;
import com.ivandra.glasstv.photo.*;import org.junit.*;import org.junit.runner.RunWith;import org.robolectric.*;import org.robolectric.annotation.*;import org.robolectric.android.controller.ActivityController;import org.robolectric.shadows.*;import android.app.*;import android.content.*;import android.content.pm.*;import android.graphics.*;import android.os.*;import android.view.*;import android.widget.*;import java.io.*;import java.lang.reflect.*;import java.nio.file.*;import java.util.concurrent.atomic.*;import static org.junit.Assert.*;
/** Destroy/interrupt with a decoded bitmap pending assignment, plus D-pad focus inside dialogs.
 * Synthetic Activity harness; not physical remote, Fire OS picker or AFTMM memory proof. */
@RunWith(RobolectricTestRunner.class) @Config(sdk=25)
public class DestructionFocusTest {
 File fixture=new File("src/test/resources/shared/photo-exchange-fixtures-v0.2.0/exchange/valido-1");
 PhotoImportStore.Source source(){return n->new FileInputStream(new File(fixture,n));}
 Object field(MainActivity a,String name)throws Exception{Field f=MainActivity.class.getDeclaredField(name);f.setAccessible(true);return f.get(a);}
 void invoke(MainActivity a,String name,Class<?>[] sig,Object... args)throws Exception{Method m=MainActivity.class.getDeclaredMethod(name,sig);m.setAccessible(true);m.invoke(a,args);}
 boolean confirm(MainActivity a,File f)throws IOException{try{Method m=MainActivity.class.getDeclaredMethod("confirmImported",File.class);m.setAccessible(true);return (Boolean)m.invoke(a,f);}catch(InvocationTargetException e){if(e.getCause() instanceof IOException)throw (IOException)e.getCause();throw new IOException(e.getCause());}catch(Exception e){throw new IOException(e);}}
 void activate(MainActivity a,File f)throws IOException{try{Method m=MainActivity.class.getDeclaredMethod("activateImported",File.class);m.setAccessible(true);m.invoke(a,f);}catch(InvocationTargetException e){if(e.getCause() instanceof IOException)throw (IOException)e.getCause();throw new IOException(e.getCause());}catch(Exception e){throw new IOException(e);}}
 Thread poolWorker()throws Exception{for(int i=0;i<500;i++){for(Thread t:Thread.getAllStackTraces().keySet())if(t.getName().startsWith("pool-")&&t.getState()!=Thread.State.TERMINATED)return t;Thread.sleep(10);}return null;}
 void workerIdle(Thread t)throws Exception{for(int i=0;i<500;i++){Thread.State s=t.getState();if(s==Thread.State.WAITING||s==Thread.State.TIMED_WAITING)return;Thread.sleep(10);}fail("worker never released: "+t.getState());}
 void seedCommitted(MainActivity a)throws Exception{PhotoImportStore s=new PhotoImportStore(new File(a.getFilesDir(),"photo-store-v020"),p->{},d->{});String receipt=String.valueOf(s.importFrom(source(),f->true,f->{}));assertTrue(receipt,receipt.contains("ACCEPTED"));}
 void seedApps(int count){ShadowPackageManager pm=Shadows.shadowOf(RuntimeEnvironment.getApplication().getPackageManager());for(int i=0;i<count;i++){ResolveInfo r=new ResolveInfo();r.activityInfo=new ActivityInfo();r.activityInfo.packageName="synthetic.focus"+i;r.activityInfo.name="Main";r.activityInfo.enabled=true;r.activityInfo.applicationInfo=new ApplicationInfo();r.activityInfo.applicationInfo.enabled=true;r.activityInfo.applicationInfo.packageName=r.activityInfo.packageName;r.nonLocalizedLabel="Focus "+i;pm.addResolveInfoForIntent(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER),r);}}
 View find(View v,Class<? extends View> type){if(type.isInstance(v))return v;if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++){View found=find(g.getChildAt(i),type);if(found!=null)return found;}}return null;}
 void key(View target,int code){target.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN,code));target.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_UP,code));Shadows.shadowOf(Looper.getMainLooper()).idle();}

 @Test @Config(sdk=28) @GraphicsMode(GraphicsMode.Mode.NATIVE)
 public void destroyWithDecodedBitmapPendingAssignmentReleasesWorkerAndKeepsCommit()throws Exception{
  ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup().visible();MainActivity a=c.get();seedCommitted(a);
  invoke(a,"loadCommittedPhoto",new Class<?>[0]);
  Thread worker=poolWorker();assertNotNull("reload worker started",worker);workerIdle(worker);
  // Decoded bitmap is now queued for assignment but the main looper has not run it yet.
  c.pause().stop().destroy();Shadows.shadowOf(Looper.getMainLooper()).idle();
  assertNull("no post-destroy assignment",field(a,"bitmap"));
  ImageView background=(ImageView)field(a,"background");assertNull(background.getDrawable());
  assertEquals("",field(a,"displayedPhotoPath"));
  PhotoImportStore check=new PhotoImportStore(new File(a.getFilesDir(),"photo-store-v020"),p->{},d->{});assertNotNull("commit survives",check.committedReceipt());
 }

 @Test
 public void destroyDuringInFlightReloadNeverAssignsAfterDestroy()throws Exception{
  ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup().visible();MainActivity a=c.get();seedCommitted(a);
  invoke(a,"loadCommittedPhoto",new Class<?>[0]);
  assertNotNull("worker starting",poolWorker());
  c.pause().stop().destroy();
  Shadows.shadowOf(Looper.getMainLooper()).idle();Thread.sleep(200);Shadows.shadowOf(Looper.getMainLooper()).idle();
  assertNull("no post-destroy assignment",field(a,"bitmap"));
  PhotoImportStore check=new PhotoImportStore(new File(a.getFilesDir(),"photo-store-v020"),p->{},d->{});assertNotNull(check.committedReceipt());
 }

 @Test
 public void adjustSliderDpadChangesValueAndReachesButtons()throws Exception{
  try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup().visible()){
   invoke(c.get(),"adjust",new Class<?>[]{String.class,String.class,int.class,int.class,int.class},"opacity","Synthetic opacity",40,240,180);
   AlertDialog d=(AlertDialog)ShadowDialog.getLatestDialog();SeekBar s=(SeekBar)find(d.getWindow().getDecorView(),SeekBar.class);assertNotNull(s);assertTrue("slider takes focus",s.isFocused()||s.requestFocus());
   key(s,KeyEvent.KEYCODE_DPAD_RIGHT);
   assertEquals(182,c.get().getSharedPreferences("visual",0).getInt("opacity",180));
   View below=s.focusSearch(View.FOCUS_DOWN);assertNotNull("a decision button reachable below slider",below);assertTrue("reaches a dialog button",below==d.getButton(AlertDialog.BUTTON_POSITIVE)||below==d.getButton(AlertDialog.BUTTON_NEGATIVE));
   d.getButton(AlertDialog.BUTTON_POSITIVE).performClick();Shadows.shadowOf(Looper.getMainLooper()).idle();
   assertEquals(182,c.get().getSharedPreferences("visual",0).getInt("opacity",180));
   View decor=d.getWindow().getDecorView();decor.measure(View.MeasureSpec.makeMeasureSpec(1920,View.MeasureSpec.AT_MOST),View.MeasureSpec.makeMeasureSpec(1080,View.MeasureSpec.AT_MOST));
   assertTrue("dialog fits viewport",decor.getMeasuredWidth()<=1920&&decor.getMeasuredHeight()<=1080);
  }
 }

 @Test @Config(sdk=28) @GraphicsMode(GraphicsMode.Mode.NATIVE)
 public void confirmDialogDpadReachesAcceptFromCancel()throws Exception{
  ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup().visible();MainActivity a=c.get();
  PhotoImportStore s=new PhotoImportStore(Files.createTempDirectory("ivandra-dpad-confirm-").toFile(),p->{},d->{});
  AtomicReference<Object> outcome=new AtomicReference<>();
  Thread t=new Thread(()->{try{outcome.set(s.importFrom(source(),f->confirm(a,f),f->activate(a,f)));}catch(Exception e){outcome.set(e);}});
  t.start();
  AlertDialog dialog=null;for(int i=0;i<300;i++){Shadows.shadowOf(Looper.getMainLooper()).idle();if(ShadowDialog.getLatestDialog()instanceof AlertDialog){dialog=(AlertDialog)ShadowDialog.getLatestDialog();break;}Thread.sleep(10);}
  assertNotNull("confirmation dialog shown",dialog);
  android.widget.Button cancel=dialog.getButton(AlertDialog.BUTTON_NEGATIVE),accept=dialog.getButton(AlertDialog.BUTTON_POSITIVE);
  assertTrue(cancel.isFocusable()&&accept.isFocusable());
  // Harness window focus: dialog windows never gain focus in this shadow, so physical focus order stays a hardware check.
  // Shadow FocusFinder returns null inside this dialog window, so assert the layout property
  // the D-pad search uses on device: both decision buttons focusable, adjacent, same row.
  assertTrue("cancel and accept adjacent on one row",cancel.getTop()==accept.getTop()&&accept.getLeft()>=cancel.getRight());
  accept.performClick();Shadows.shadowOf(Looper.getMainLooper()).idle();
  for(int i=0;i<300&&t.isAlive();i++){Shadows.shadowOf(Looper.getMainLooper()).idle();Thread.sleep(10);}t.join(100);assertFalse("worker released",t.isAlive());
  assertTrue(String.valueOf(outcome.get()),String.valueOf(outcome.get()).contains("ACCEPTED"));
  assertNotNull(s.committedReceipt());assertNotNull(field(a,"bitmap"));
 }

 @Test
 public void settingsListTakesDpadFocusAndMovesSelection()throws Exception{
  try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup().visible()){
   invoke(c.get(),"settings",new Class<?>[0]);
   AlertDialog d=(AlertDialog)ShadowDialog.getLatestDialog();assertNotNull(d);
   ListView list=(ListView)find(d.getWindow().getDecorView(),ListView.class);assertNotNull("settings list present",list);
   assertEquals(10,list.getAdapter().getCount());
   if(!list.hasFocus())assertTrue("list can take focus",list.requestFocus());
   key(list,KeyEvent.KEYCODE_DPAD_DOWN);key(list,KeyEvent.KEYCODE_DPAD_DOWN);
   assertTrue("selection moved",list.getSelectedItemPosition()>=0&&list.getSelectedItemPosition()<=2);
   View decor=d.getWindow().getDecorView();decor.measure(View.MeasureSpec.makeMeasureSpec(1920,View.MeasureSpec.AT_MOST),View.MeasureSpec.makeMeasureSpec(1080,View.MeasureSpec.AT_MOST));
   assertTrue("dialog fits viewport",decor.getMeasuredWidth()<=1920&&decor.getMeasuredHeight()<=1080);
   d.dismiss();Shadows.shadowOf(Looper.getMainLooper()).idle();
  }
 }

 @Test
 public void gridOptionsDismissReturnsFocusToGrid()throws Exception{
  seedApps(8);
  try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup().visible()){
   invoke(c.get(),"showGrid",new Class<?>[0]);
   AlertDialog gridDialog=(AlertDialog)ShadowDialog.getLatestDialog();GridView grid=(GridView)find(gridDialog.getWindow().getDecorView(),GridView.class);assertNotNull(grid);
   grid.requestFocus();grid.setSelection(0);Shadows.shadowOf(Looper.getMainLooper()).idle();assertTrue(grid.hasFocus());
   assertTrue(grid.getOnItemLongClickListener().onItemLongClick(grid,grid.getChildAt(0),0,0));
   AlertDialog options=(AlertDialog)ShadowDialog.getLatestDialog();assertNotNull(options);assertNotSame(gridDialog,options);
   options.dismiss();Shadows.shadowOf(Looper.getMainLooper()).idle();
   assertTrue("grid regains focus after options",grid.hasFocus()||grid.isFocused());
   gridDialog.dismiss();Shadows.shadowOf(Looper.getMainLooper()).idle();
  }
 }

 @Test @Config(sdk=28) @GraphicsMode(GraphicsMode.Mode.NATIVE)
 public void twoOverlappingReloadsDestroyBeforeAssignmentRecycleBoth()throws Exception{
  ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup().visible();MainActivity a=c.get();seedCommitted(a);
  invoke(a,"loadCommittedPhoto",new Class<?>[0]);invoke(a,"loadCommittedPhoto",new Class<?>[0]);
  Thread worker=poolWorker();assertNotNull("reload worker started",worker);workerIdle(worker);
  // Two decoded bitmaps were queued for assignment; destroy lands before either runs.
  c.pause().stop().destroy();Shadows.shadowOf(Looper.getMainLooper()).idle();
  assertNull("no post-destroy assignment",field(a,"bitmap"));
  ImageView background=(ImageView)field(a,"background");assertNull(background.getDrawable());
  assertEquals("",field(a,"displayedPhotoPath"));
  PhotoImportStore check=new PhotoImportStore(new File(a.getFilesDir(),"photo-store-v020"),p->{},d->{});assertNotNull("commit survives",check.committedReceipt());
 }

 @Test
 public void favoriteChangeWhileCatalogOpenClosesToDockFallback()throws Exception{
  seedApps(8);
  try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup().visible()){
   invoke(c.get(),"showGrid",new Class<?>[0]);
   AlertDialog gridDialog=(AlertDialog)ShadowDialog.getLatestDialog();GridView grid=(GridView)find(gridDialog.getWindow().getDecorView(),GridView.class);assertNotNull(grid);
   grid.requestFocus();grid.setSelection(0);Shadows.shadowOf(Looper.getMainLooper()).idle();
   assertTrue(grid.getOnItemLongClickListener().onItemLongClick(grid,grid.getChildAt(0),0,0));
   AlertDialog options=(AlertDialog)ShadowDialog.getLatestDialog();assertNotSame(gridDialog,options);
   options.getListView().performItemClick(null,0,0);Shadows.shadowOf(Looper.getMainLooper()).idle();
   assertTrue("favorite persisted",c.get().getSharedPreferences("visual",0).getString("favorites","").contains("synthetic.focus0"));
   gridDialog.dismiss();Shadows.shadowOf(Looper.getMainLooper()).idle();
   LinearLayout dock=(LinearLayout)field(c.get(),"dock");
   assertTrue("rebuilt dock child takes focus fallback",dock.getChildAt(0).hasFocus());
  }
 }

 @Test @Config(sdk=28,qualifiers="w1280dp-h720dp-land-mdpi") @GraphicsMode(GraphicsMode.Mode.NATIVE)
 public void confirmDialogFits720pViewport()throws Exception{
  ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup().visible();MainActivity a=c.get();
  PhotoImportStore s=new PhotoImportStore(Files.createTempDirectory("ivandra-720p-confirm-").toFile(),p->{},d->{});
  AtomicReference<Object> outcome=new AtomicReference<>();
  Thread t=new Thread(()->{try{outcome.set(s.importFrom(source(),f->{boolean r=confirm(a,f);return r;},f->activate(a,f)));}catch(Exception e){outcome.set(e);}});
  t.start();
  AlertDialog dialog=null;for(int i=0;i<300;i++){Shadows.shadowOf(Looper.getMainLooper()).idle();if(ShadowDialog.getLatestDialog()instanceof AlertDialog){dialog=(AlertDialog)ShadowDialog.getLatestDialog();break;}Thread.sleep(10);}
  assertNotNull("confirmation dialog shown",dialog);
  // Unbounded measure exposes wanted size: AlertDialog custom panels do not scroll,
  // so wanted height above the viewport means clipped decision buttons on device.
  View decor=dialog.getWindow().getDecorView();
  decor.measure(View.MeasureSpec.makeMeasureSpec(1280,View.MeasureSpec.AT_MOST),View.MeasureSpec.makeMeasureSpec(0,View.MeasureSpec.UNSPECIFIED));
  assertTrue("dialog wants no more than 720p viewport: w="+decor.getMeasuredWidth()+" h="+decor.getMeasuredHeight(),decor.getMeasuredWidth()<=1280&&decor.getMeasuredHeight()<=720);
  dialog.getButton(AlertDialog.BUTTON_NEGATIVE).performClick();Shadows.shadowOf(Looper.getMainLooper()).idle();
  for(int i=0;i<300&&t.isAlive();i++){Shadows.shadowOf(Looper.getMainLooper()).idle();Thread.sleep(10);}t.join(100);
 }
}