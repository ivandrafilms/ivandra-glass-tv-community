package com.ivandra.glasstv;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.os.*;
import android.view.*;
import android.widget.*;

import java.text.SimpleDateFormat;
import java.util.*;
import java.io.*;
import java.util.concurrent.*;
import android.net.Uri;
import com.ivandra.glasstv.photo.*;


public final class MainActivity extends Activity {
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final ArrayList<App> apps=new ArrayList<>();
    private final ArrayList<String> favorites=new ArrayList<>();
    // Bounded references, icons loaded only for dock/visible grid rather than every app.
    private final LinkedHashMap<String,Drawable> iconCache=new LinkedHashMap<String,Drawable>(24,.75f,true){protected boolean removeEldestEntry(Map.Entry<String,Drawable> e){return size()>24;}};
    private android.content.SharedPreferences prefs;
    private final ExecutorService photoWorker=Executors.newSingleThreadExecutor();
    private volatile boolean photoCancelled;
    private volatile CountDownLatch photoDecision;
    private PhotoImportStore photoStore;
    private boolean importing;
    private static final int PICK_PHOTO_TREE=701,EXPORT_PHOTO_RECEIPT=702;
    private final IdleGate idleGate=new IdleGate();
    private final Runnable contemplate=()->{ if(this.visible&&this.panel==null&&hasWindowFocus()){idleGate.sleep();this.dock.setVisibility(View.INVISIBLE);this.hint.setVisibility(View.INVISIBLE);} };
    private FrameLayout root;
    private ImageView background;
    private LinearLayout dock;
    private TextView clock,date,hint;
    private Bitmap bitmap;
    private volatile String displayedPhotoPath="";
    private volatile boolean visible;
    private int width,height;
    private float unit=1;
    private AlertDialog panel;
    private static final String[] PREFERRED={"com.netflix.ninja","com.amazon.avod","com.amazon.firebat","com.amazon.firetv.youtube","com.google.android.youtube.tv","es.plus.yomvi","com.disney.disneyplus","com.liskovsoft.smarttubetv.beta","com.liskovsoft.smarttubetv"};
    private static final class App {
        String pkg,label;ResolveInfo source;Intent intent;
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs=getSharedPreferences("visual",MODE_PRIVATE);
        try{photoStore=new PhotoImportStore(new File(getFilesDir(),"photo-store-v020"));}catch(IOException e){toast("Almacenamiento de fotos no disponible");}
        android.util.DisplayMetrics metrics=new android.util.DisplayMetrics();getWindowManager().getDefaultDisplay().getMetrics(metrics);
        width=metrics.widthPixels;height=metrics.heightPixels;unit=Math.min(width/1920f,height/1080f);
        getWindow().setFlags(android.view.WindowManager.LayoutParams.FLAG_FULLSCREEN,android.view.WindowManager.LayoutParams.FLAG_FULLSCREEN);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN|View.SYSTEM_UI_FLAG_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
        discoverApps();build();
    }
    private int px(float value){return Math.max(1,Math.round(value*unit));}
    private TextView text(String value,float size) {
        TextView t=new TextView(this);t.setText(value);t.setTextColor(Color.WHITE);t.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,px(size));t.setFontFeatureSettings("tnum");return t;
    }
    private GradientDrawable glass(boolean focused,int alpha) {
        GradientDrawable g=new GradientDrawable(GradientDrawable.Orientation.TL_BR,new int[]{Color.argb(alpha,53,68,80),Color.argb(alpha,13,23,34)});
        g.setCornerRadius(px(26));g.setStroke(px(focused?3:1),focused?0xffd7edf5:0x55c0d8df);return g;
    }
    private void discoverApps() {
        apps.clear();PackageManager pm=getPackageManager();HashSet<String> seen=new HashSet<>();
        for(String category:new String[]{Intent.CATEGORY_LEANBACK_LAUNCHER,Intent.CATEGORY_LAUNCHER}) {
            Intent query=new Intent(Intent.ACTION_MAIN).addCategory(category);
            for(ResolveInfo ri:pm.queryIntentActivities(query,0)){
                String pkg=ri.activityInfo.packageName;
                if(pkg.equals(getPackageName())||seen.contains(pkg)||!ri.activityInfo.enabled||!ri.activityInfo.applicationInfo.enabled)continue;
                seen.add(pkg);App a=new App();a.pkg=pkg;a.label=ri.loadLabel(pm).toString();
                a.source=ri;a.intent=new Intent(Intent.ACTION_MAIN).addCategory(category).setComponent(new ComponentName(pkg,ri.activityInfo.name)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);apps.add(a);
            }
        }
        Collections.sort(apps,(a,b)->a.label.compareToIgnoreCase(b.label));
        favorites.clear();String saved=prefs.getString("favorites",null);
        if(saved!=null){for(String pkg:saved.split(","))if(find(pkg)!=null&&!favorites.contains(pkg)&&favorites.size()<6)favorites.add(pkg);}
        else {for(String pkg:PREFERRED)if(find(pkg)!=null&&!favorites.contains(pkg)&&favorites.size()<6)favorites.add(pkg);for(App a:apps)if(favorites.size()<4&&!favorites.contains(a.pkg))favorites.add(a.pkg);saveFavorites();}
    }
    private Drawable iconFor(App app){Drawable cached=iconCache.get(app.pkg);if(cached!=null)return cached;try{Drawable icon=app.source.loadIcon(getPackageManager());if(icon!=null)iconCache.put(app.pkg,icon);return icon;}catch(RuntimeException unavailable){return null;}}
    private App find(String pkg){for(App a:apps)if(a.pkg.equals(pkg))return a;return null;}
    private void saveFavorites(){prefs.edit().putString("favorites",android.text.TextUtils.join(",",favorites)).apply();}
    private void build() {
        root=new FrameLayout(this);root.setBackground(new GradientDrawable(GradientDrawable.Orientation.TL_BR,new int[]{0xff354958,0xff142937,0xff0b1320}));
        background=new ImageView(this);background.setScaleType(ImageView.ScaleType.MATRIX);background.setBackground(new SyntheticBackdrop());root.addView(background,new FrameLayout.LayoutParams(-1,-1));
        View shade=new View(this);shade.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,new int[]{0x50000000,0x00000000,0x55000000}));root.addView(shade,new FrameLayout.LayoutParams(-1,-1));
        LinearLayout info=new LinearLayout(this);info.setOrientation(LinearLayout.VERTICAL);
        
        clock=text("",100);clock.setTypeface(Typeface.create("sans-serif-light",Typeface.NORMAL));info.addView(clock);
        date=text("",28);date.setTextColor(0xffd0dae0);info.addView(date);
        FrameLayout.LayoutParams ip=new FrameLayout.LayoutParams(-2,-2,Gravity.TOP|Gravity.START);ip.leftMargin=px(95);ip.topMargin=px(66);root.addView(info,ip);
        dock=new LinearLayout(this);dock.setGravity(Gravity.CENTER);dock.setPadding(px(20),px(18),px(20),px(18));
        FrameLayout.LayoutParams dp=new FrameLayout.LayoutParams(-2,px(180),Gravity.TOP|Gravity.CENTER_HORIZONTAL);root.addView(dock,dp);
        hint=text("Photo Exchange 0.2.0 · Mantén OK para ordenar · SAF pendiente en Fire OS",20);hint.setGravity(Gravity.CENTER);hint.setTextColor(0xffbdc9d1);
        FrameLayout.LayoutParams hp=new FrameLayout.LayoutParams(-1,px(45),Gravity.BOTTOM);hp.bottomMargin=px(34);root.addView(hint,hp);
        setContentView(root);refreshDock();updateClock();applyGeometry();
        root.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->{int nw=r-l,nh=b-t;if(nw>0&&nh>0&&(nw!=width||nh!=height)){width=nw;height=nh;unit=Math.min(width/1920f,height/1080f);applyGeometry();}});
    }
    private void applyGeometry() {
        FrameLayout.LayoutParams p=(FrameLayout.LayoutParams)dock.getLayoutParams();p.topMargin=Math.round((height-p.height)*prefs.getInt("dockY",86)/100f);dock.setLayoutParams(p);
        dock.setBackground(glass(false,prefs.getInt("opacity",180)));updateImageMatrix();
    }
    private void updateImageMatrix() {
        if(bitmap==null)return;
        float scale=Math.max(width/(float)bitmap.getWidth(),height/(float)bitmap.getHeight())*(1+prefs.getInt("zoom",0)/100f);
        float left=(width-bitmap.getWidth()*scale)*prefs.getInt("panX",50)/100f;
        float top=(height-bitmap.getHeight()*scale)*prefs.getInt("panY",50)/100f;
        Matrix m=new Matrix();m.setScale(scale,scale);m.postTranslate(left,top);background.setImageMatrix(m);
    }
    private LinearLayout tile(String label,Drawable icon,Runnable click,Runnable longClick) {
        LinearLayout card=new LinearLayout(this);card.setOrientation(LinearLayout.VERTICAL);card.setGravity(Gravity.CENTER);card.setFocusable(true);card.setClickable(true);card.setPadding(px(8),px(9),px(8),px(9));
        if(icon!=null){ImageView image=new ImageView(this);image.setImageDrawable(icon);image.setScaleType(ImageView.ScaleType.FIT_CENTER);card.addView(image,new LinearLayout.LayoutParams(px(70),px(70)));}
        else {TextView symbol=text(label.equals("Ajustes")?"⚙":"▦",50);symbol.setGravity(Gravity.CENTER);card.addView(symbol,new LinearLayout.LayoutParams(px(70),px(70)));}
        TextView caption=text(label,17);caption.setSingleLine();caption.setEllipsize(android.text.TextUtils.TruncateAt.END);caption.setGravity(Gravity.CENTER);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,px(33));lp.topMargin=px(7);card.addView(caption,lp);
        card.setContentDescription(label);card.setOnClickListener(v->click.run());
        if(longClick!=null)card.setOnLongClickListener(v->{longClick.run();return true;});
        card.setOnFocusChangeListener((v,focused)->{
            v.setBackground(focused?glass(true,210):null);
            float scale=focused?1.035f:1f;
            if(prefs.getBoolean("reduced",false)){v.animate().cancel();v.setScaleX(1f);v.setScaleY(1f);}else v.animate().scaleX(scale).scaleY(scale).setDuration(100).start();
        });return card;
    }
    private void refreshDock() {
        dock.removeAllViews();for(String pkg:new ArrayList<>(favorites)){
            App app=find(pkg);if(app==null)continue;
            addDock(tile(app.label,iconFor(app),()->launch(app),()->appOptions(app)));
        }
        addDock(tile("Todas las apps",null,this::showGrid,null));addDock(tile("Ajustes",null,this::settings,null));
        for(int i=0;i<dock.getChildCount();i++){View v=dock.getChildAt(i);if(v.getId()==View.NO_ID)v.setId(View.generateViewId());}
        for(int i=0;i<dock.getChildCount();i++){View v=dock.getChildAt(i);v.setNextFocusLeftId(dock.getChildAt(Math.max(0,i-1)).getId());v.setNextFocusRightId(dock.getChildAt(Math.min(dock.getChildCount()-1,i+1)).getId());}
        if(dock.getChildCount()>0)dock.getChildAt(0).requestFocus();
    }
    private void addDock(View view){LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(px(145),-1);p.setMargins(px(5),0,px(5),0);dock.addView(view,p);}
    private void launch(App app){try{startActivity(app.intent);}catch(ActivityNotFoundException|SecurityException e){toast("Esta aplicación ya no está disponible");discoverApps();refreshDock();}}
    private void toast(String value){Toast.makeText(this,value,Toast.LENGTH_LONG).show();}
    private void appOptions(App app) {
        int index=favorites.indexOf(app.pkg);
        String[] options=index<0?new String[]{"Añadir a favoritas"}:new String[]{"Mover a la izquierda","Mover a la derecha","Quitar de favoritas"};
        new AlertDialog.Builder(this).setTitle(app.label).setItems(options,(d,n)->{
            if(index<0){if(favorites.size()>=6){toast("Máximo seis favoritas. Quita una antes.");return;}favorites.add(app.pkg);}
            else if(n==2){if(favorites.size()<=Math.min(4,apps.size())){toast("Conserva al menos cuatro favoritas si están disponibles");return;}favorites.remove(index);}
            else {int to=index+(n==0?-1:1);if(to>=0&&to<favorites.size())Collections.swap(favorites,index,to);}
            saveFavorites();refreshDock();
        }).setNegativeButton("Cerrar",null).show();
    }
    private void showGrid() {
        final View returnFocus=dock.findFocus();
        GridView grid=new GridView(this);grid.setNumColumns(5);grid.setColumnWidth(px(170));grid.setVerticalSpacing(px(16));grid.setHorizontalSpacing(px(16));grid.setPadding(px(24),px(24),px(24),px(24));grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);grid.setDescendantFocusability(ViewGroup.FOCUS_BLOCK_DESCENDANTS);grid.setSelector(glass(true,210));grid.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){public void onItemSelected(AdapterView<?> parent,View selected,int position,long id){for(int i=0;i<grid.getChildCount();i++)grid.getChildAt(i).setBackground(null);if(selected!=null)selected.setBackground(glass(true,210));}public void onNothingSelected(AdapterView<?> parent){}});grid.setOnItemClickListener((parent,view,position,id)->launch(apps.get(position)));grid.setOnItemLongClickListener((parent,view,position,id)->{appOptions(apps.get(position));return true;});
        grid.setAdapter(new BaseAdapter(){public int getCount(){return apps.size();}public Object getItem(int position){return apps.get(position);}public long getItemId(int position){return position;}
            public View getView(int position,View recycled,ViewGroup parent){App app=apps.get(position);View card=tile(app.label,iconFor(app),()->launch(app),()->appOptions(app));card.setFocusable(false);card.setClickable(false);card.setLongClickable(false);card.setLayoutParams(new android.widget.AbsListView.LayoutParams(-1,px(145)));return card;}
        });
        panel=new AlertDialog.Builder(this).setTitle("Tus aplicaciones · Mantén OK para elegir favoritas").setView(grid).setNegativeButton("Volver al dock",null).create();
        panel.setOnDismissListener(d->{panel=null;if(returnFocus!=null&&returnFocus.isAttachedToWindow())returnFocus.requestFocus();else if(dock.getChildCount()>0)dock.getChildAt(0).requestFocus();});panel.show();
        if(panel.getWindow()!=null)panel.getWindow().setLayout(Math.min(width,px(1500)),Math.min(height-px(96),px(850)));grid.requestFocus();if(!apps.isEmpty())grid.setSelection(0);
    }
    private void settings() {
        String[] labels={"Posición vertical del dock","Opacidad del cristal","Encuadre: horizontal (pendiente)","Encuadre: vertical (pendiente)","Encuadre: ampliar (pendiente)","Movimiento reducido: "+(prefs.getBoolean("reduced",false)?"sí":"no"),"Previsualizar composición","Importar foto Photo Exchange 0.2.0","Exportar recibo guardado","Acerca de esta compilación"};
        new AlertDialog.Builder(this).setTitle("Personaliza tu pantalla").setItems(labels,(d,n)->{
            switch(n){
                case 0:adjust("dockY","Posición vertical del dock",0,100,86);break;
                case 1:adjust("opacity","Opacidad del cristal",40,240,180);break;
                case 2:case 3:case 4:toast("Encuadre disponible cuando se integre una fotografía. Fondo sintético sin recorte.");break;
                case 5:prefs.edit().putBoolean("reduced",!prefs.getBoolean("reduced",false)).apply();settings();break;
                case 6:preview();break;
                case 7:choosePhotoTree();break;
                case 8:exportReceipt();break;
                default:new AlertDialog.Builder(this).setTitle("IVANDRA GLASS · 0.1.0-alpha").setMessage("Aplicación manual sin anuncios ni conexión de red.\n\nCompilación de desarrollo heredada de Work. Importación offline 0.2.0 con selección y confirmación explícita. SAF y recibo no probados en Fire OS.\n\nAmazon Home permanece intacto. Las pruebas físicas sobre AFTMM siguen pendientes.").setPositiveButton("Entendido",null).show();
            }
        }).setNegativeButton("Cerrar",null).show();
    }
    private void adjust(String key,String title,int min,int max,int initial) {
        LinearLayout box=new LinearLayout(this);box.setOrientation(LinearLayout.VERTICAL);box.setPadding(px(32),px(16),px(32),px(16));
        TextView label=text("Usa ← y → para ajustar; OK en Guardar",20);box.addView(label);
        SeekBar slider=new SeekBar(this);slider.setMax(max-min);int original=prefs.getInt(key,initial);slider.setProgress(original-min);slider.setKeyProgressIncrement(2);box.addView(slider,new LinearLayout.LayoutParams(px(700),px(70)));
        slider.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){public void onStartTrackingTouch(SeekBar s){}public void onStopTrackingTouch(SeekBar s){}public void onProgressChanged(SeekBar s,int value,boolean user){prefs.edit().putInt(key,value+min).apply();applyGeometry();}});
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle(title).setView(box).setPositiveButton("Guardar",null).setNegativeButton("Cancelar",(d,n)->{prefs.edit().putInt(key,original).apply();applyGeometry();}).create();
        dialog.setOnCancelListener(d->{prefs.edit().putInt(key,original).apply();applyGeometry();});dialog.show();slider.requestFocus();
    }
    private void preview() {
        final View returnFocus=dock.findFocus();
        final View overlay=new View(this){final Paint paint=new Paint();@Override protected void onDraw(Canvas c){paint.setColor(0x88c7e8f5);paint.setStrokeWidth(px(2));paint.setStyle(Paint.Style.STROKE);c.drawRect(px(48),px(48),getWidth()-px(48),getHeight()-px(48),paint);c.drawLine(0,getHeight()/3f,getWidth(),getHeight()/3f,paint);c.drawLine(0,getHeight()*2/3f,getWidth(),getHeight()*2/3f,paint);}};
        overlay.setFocusable(true);overlay.setClickable(true);overlay.setContentDescription("Previsualización. Pulsa OK o Atrás para cerrar");root.addView(overlay,new FrameLayout.LayoutParams(-1,-1));hint.setText("PREVISUALIZACIÓN · Fondo sintético · OK o Atrás para cerrar");
        Runnable close=()->{root.removeView(overlay);hint.setText("Photo Exchange 0.2.0 · Mantén OK para ordenar · SAF pendiente en Fire OS");resetIdle();if(returnFocus!=null&&returnFocus.isAttachedToWindow())returnFocus.requestFocus();else if(dock.getChildCount()>0)dock.getChildAt(0).requestFocus();};
        overlay.setOnClickListener(v->close.run());overlay.setOnKeyListener((v,key,event)->{if(key==KeyEvent.KEYCODE_BACK){if(event.getAction()==KeyEvent.ACTION_UP)close.run();return true;}return false;});overlay.requestFocus();
    }
    private void choosePhotoTree(){
        if(importing||photoStore==null){toast("Importación ocupada o almacenamiento no disponible");return;}
        new AlertDialog.Builder(this).setTitle("Importar una fotografía").setMessage("Selecciona explícitamente el árbol que contiene manifest.json y photo-1.jpg. La imagen se valida y se muestra antes de sustituir el fondo. No se presupone que este selector funcione en Fire OS. No se toca Amazon Home ni el staging.").setPositiveButton("Elegir carpeta",(d,n)->{
            Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
            try{startActivityForResult(intent,PICK_PHOTO_TREE);}catch(ActivityNotFoundException|SecurityException e){toast("No hay selector de carpetas disponible. No se ha importado nada.");}
        }).setNegativeButton("Cancelar",null).show();
    }
    private Bitmap decodePreview(File file)throws IOException{
        BitmapFactory.Options o=new BitmapFactory.Options();o.inJustDecodeBounds=true;BitmapFactory.decodeFile(file.getAbsolutePath(),o);
        if(o.outWidth!=1920||o.outHeight!=1080)throw new IOException("BAD_DIMENSIONS");o.inJustDecodeBounds=false;o.inSampleSize=2;o.inPreferredConfig=Bitmap.Config.ARGB_8888;
        Bitmap b=BitmapFactory.decodeFile(file.getAbsolutePath(),o);if(b==null)throw new IOException("BAD_IMAGE");return b;
    }
    private boolean confirmImported(File image)throws IOException{
        if(photoCancelled)throw new IOException("USER_CANCELLED");final Bitmap preview=decodePreview(image);final CountDownLatch decision=new CountDownLatch(1);photoDecision=decision;final boolean[] yes={false};
        runOnUiThread(()->{
            if(isDestroyed()||isFinishing()||photoCancelled||!visible){preview.recycle();decision.countDown();return;}
            ImageView view=new ImageView(this);view.setImageBitmap(preview);view.setScaleType(ImageView.ScaleType.FIT_CENTER);view.setAdjustViewBounds(true);view.setMaxWidth(Math.max(px(320),width/2));view.setMaxHeight(Math.max(px(180),height/2));
            AlertDialog dialog=new AlertDialog.Builder(this).setTitle("¿Usar esta fotografía como único fondo?").setMessage("El fondo anterior se conserva hasta completar el nuevo guardado. Cancelar no lo cambia.").setView(view).setPositiveButton("Usar fotografía",(d,n)->yes[0]=true).setNegativeButton("Cancelar",null).create();
            panel=dialog;dialog.setOnDismissListener(d->{view.setImageDrawable(null);preview.recycle();panel=null;decision.countDown();resetIdle();});dialog.show();dialog.getButton(AlertDialog.BUTTON_NEGATIVE).requestFocus();
        });
        try{decision.await();}catch(InterruptedException e){Thread.currentThread().interrupt();throw new IOException("USER_CANCELLED",e);}finally{photoDecision=null;}
        return yes[0]&&!photoCancelled;
    }
    private void importSelectedTree(Uri tree){
        if(importing||photoStore==null)return;importing=true;photoCancelled=false;
        photoWorker.execute(()->{String result;
            try{DocumentTreeSource source=new DocumentTreeSource(getContentResolver(),tree);photoStore.importFrom(source,this::confirmImported,this::activateImported);result="Fotografía guardada. Exporta el recibo para que Windows pueda verificarlo.";}
            catch(IOException|SecurityException e){result="Importación no confirmada: "+e.getMessage()+". No se declara éxito.";}
            final String notice=result;runOnUiThread(()->{importing=false;if(!isDestroyed()&&!isFinishing()){loadCommittedPhoto();toast(notice);}});
        });
    }
    /** A live Activity must accept the new bitmap before an accepted receipt is issued.
     * This checks UI assignment, not physical panel visibility or TV frame timing. */
    private void activateImported(File file)throws IOException{
        if(photoCancelled||Thread.currentThread().isInterrupted())throw new IOException("ACTIVATION_PENDING");
        final Bitmap image=file==null?null:decodePreview(file);final CountDownLatch done=new CountDownLatch(1);final boolean[] activated={false};photoDecision=done;
        runOnUiThread(()->{try{if(isDestroyed()||isFinishing()||photoCancelled||!visible){if(image!=null)image.recycle();return;}Bitmap old=bitmap;bitmap=image;displayedPhotoPath=file==null?"":file.getAbsolutePath();background.setImageBitmap(image);updateImageMatrix();if(old!=null)old.recycle();activated[0]=true;}finally{done.countDown();}});
        try{done.await();}catch(InterruptedException e){Thread.currentThread().interrupt();throw new IOException("ACTIVATION_PENDING",e);}finally{photoDecision=null;}
        if(!activated[0]||photoCancelled)throw new IOException("ACTIVATION_PENDING");
    }
    private void loadCommittedPhoto(){
        if(photoStore==null)return;
        photoWorker.execute(()->{Bitmap next=null;try{photoStore.recoverActivation(this::activateImported);File f=photoStore.checkedActiveImage();if(f!=null&&!f.getAbsolutePath().equals(displayedPhotoPath))next=decodePreview(f);}catch(IOException ignored){}
            final Bitmap image=next;final String selectedPath;try{File selected=photoStore.activeImage();selectedPath=selected==null?"":selected.getAbsolutePath();}catch(IOException unavailable){if(image!=null)image.recycle();return;}runOnUiThread(()->{if(isDestroyed()||isFinishing()){if(image!=null)image.recycle();return;}if(image!=null){Bitmap old=bitmap;bitmap=image;displayedPhotoPath=selectedPath;background.setImageBitmap(image);updateImageMatrix();if(old!=null)old.recycle();hint.setText("Foto privada activa · Recibo exportable en Ajustes · Mantén OK para ordenar");}});
        });
    }
    private void exportReceipt(){
        if(photoStore==null||importing){toast("Espera a terminar la importación");return;}
        new AlertDialog.Builder(this).setTitle("Exportar recibo guardado").setMessage("El recibo se regenera desde el guardado privado y se escribe en la ubicación que elijas. Comprobaremos sus bytes tras escribir. Windows aún tendrá que leer y validar ese archivo: exportarlo aquí no acredita su recepción allí.").setPositiveButton("Elegir destino",(d,n)->{
            Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/json").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE,"receipt.json").addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_READ_URI_PERMISSION);
            try{startActivityForResult(i,EXPORT_PHOTO_RECEIPT);}catch(ActivityNotFoundException|SecurityException e){toast("No hay exportación disponible. El recibo permanece regenerable en privado.");}
        }).setNegativeButton("Cancelar",null).show();
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);if(result!=RESULT_OK||data==null||data.getData()==null)return;Uri uri=data.getData();
        if(request==PICK_PHOTO_TREE){importSelectedTree(uri);return;}
        if(request==EXPORT_PHOTO_RECEIPT&&photoStore!=null){photoWorker.execute(()->{String notice;try{byte[] receipt=photoStore.committedReceipt().getBytes(java.nio.charset.StandardCharsets.UTF_8);ReceiptExport.verifiedWrite(receipt,new ReceiptExport.Destination(){public OutputStream write()throws IOException{return getContentResolver().openOutputStream(uri,"wt");}public InputStream read()throws IOException{return getContentResolver().openInputStream(uri);}});notice="Recibo exportado. Windows aún debe leerlo y validarlo: esto no prueba recepción allí.";}catch(IOException|SecurityException e){notice="No se confirmó la exportación del recibo. Fondo guardado no revertido.";}final String message=notice;runOnUiThread(()->{if(!isDestroyed())toast(message);});});}
    }
    private void updateClock(){Date now=new Date();clock.setText(new SimpleDateFormat("HH:mm",new Locale("es","ES")).format(now));date.setText(new SimpleDateFormat("EEEE, d 'de' MMMM",new Locale("es","ES")).format(now));}
    private final Runnable tick=new Runnable(){public void run(){if(!visible)return;updateClock();handler.postDelayed(this,60000-System.currentTimeMillis()%60000);}};
    private void resetIdle(){handler.removeCallbacks(contemplate);if(visible&&panel==null)handler.postDelayed(contemplate,45000);}
    @Override public boolean dispatchKeyEvent(KeyEvent event){
        if(event.getKeyCode()==KeyEvent.KEYCODE_HOME)return super.dispatchKeyEvent(event);
        boolean consumed=idleGate.consume(event.getKeyCode(),event.getAction()==KeyEvent.ACTION_DOWN);
        if(consumed){dock.setVisibility(View.VISIBLE);hint.setVisibility(View.VISIBLE);resetIdle();return true;}
        resetIdle();return super.dispatchKeyEvent(event);
    }
    @Override protected void onResume(){super.onResume();idleGate.reset();visible=true;if(dock!=null){dock.setVisibility(View.VISIBLE);hint.setVisibility(View.VISIBLE);}discoverApps();if(dock!=null)refreshDock();handler.removeCallbacks(tick);handler.post(tick);resetIdle();if(!importing)loadCommittedPhoto();}
    @Override protected void onPause(){visible=false;if(importing){photoCancelled=true;if(panel!=null)panel.dismiss();}handler.removeCallbacks(tick);handler.removeCallbacks(contemplate);super.onPause();}
    @Override public void onBackPressed(){if(panel!=null){panel.dismiss();return;}super.onBackPressed();}
    @Override protected void onDestroy(){visible=false;photoCancelled=true;CountDownLatch pending=photoDecision;if(pending!=null)pending.countDown();if(panel!=null)panel.dismiss();photoWorker.shutdownNow();iconCache.clear();handler.removeCallbacks(tick);handler.removeCallbacks(contemplate);if(bitmap!=null){background.setImageDrawable(null);bitmap.recycle();bitmap=null;}super.onDestroy();}
}
