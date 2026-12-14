package com.ivandra.glasstv;
import org.junit.Test;import org.junit.runner.RunWith;import org.robolectric.*;import org.robolectric.annotation.Config;import static org.junit.Assert.*;
@RunWith(RobolectricTestRunner.class) @Config(sdk=25)
public class ActivityApi25Test {
 @Test public void inheritedActivityStartsAndHasControls(){try(org.robolectric.android.controller.ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup()){assertNotNull(c.get().getWindow().getDecorView());}}
 @Test public void pauseResumeDestroyDoNotCrash(){org.robolectric.android.controller.ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup();c.pause().stop().restart().start().resume().pause().stop().destroy();}
 @Test public void packageIsManualAppNotHome(){android.content.Intent q=new android.content.Intent(android.content.Intent.ACTION_MAIN).addCategory(android.content.Intent.CATEGORY_HOME).setPackage("com.ivandra.glasstv");assertTrue(RuntimeEnvironment.getApplication().getPackageManager().queryIntentActivities(q,0).isEmpty());}
 @Test public void noNetworkOrStoragePermissions(){try{android.content.pm.PackageInfo info=RuntimeEnvironment.getApplication().getPackageManager().getPackageInfo("com.ivandra.glasstv",android.content.pm.PackageManager.GET_PERMISSIONS);assertTrue(info.requestedPermissions==null||info.requestedPermissions.length==0);}catch(Exception e){throw new AssertionError(e);}}
 @Test public void dockEdgesDoNotEscape(){try(org.robolectric.android.controller.ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup()){try{java.lang.reflect.Field f=MainActivity.class.getDeclaredField("dock");f.setAccessible(true);android.widget.LinearLayout dock=(android.widget.LinearLayout)f.get(c.get());assertEquals(dock.getChildAt(0).getId(),dock.getChildAt(0).getNextFocusLeftId());int last=dock.getChildCount()-1;assertEquals(dock.getChildAt(last).getId(),dock.getChildAt(last).getNextFocusRightId());}catch(Exception e){throw new AssertionError(e);}}}
}

