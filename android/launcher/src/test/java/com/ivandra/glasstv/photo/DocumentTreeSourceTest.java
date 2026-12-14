package com.ivandra.glasstv.photo;
import org.junit.*;import org.junit.runner.RunWith;import org.robolectric.*;import org.robolectric.annotation.Config;import org.robolectric.shadows.ShadowContentResolver;import android.content.*;import android.database.*;import android.net.Uri;import android.provider.DocumentsContract;import java.io.*;import java.util.*;import static org.junit.Assert.*;
@RunWith(RobolectricTestRunner.class) @Config(sdk=25)
public class DocumentTreeSourceTest {
 static final String AUTH="ivandra.synthetic.provider";
 static class Provider extends ContentProvider {List<String> names=Arrays.asList("manifest.json","photo-1.jpg");boolean denied;File payload;
  public boolean onCreate(){return true;}
  public Cursor query(Uri u,String[] columns,String selection,String[] args,String order){if(denied)throw new SecurityException();MatrixCursor c=new MatrixCursor(columns);for(String name:names){Object[] row=new Object[columns.length];for(int i=0;i<columns.length;i++){if(columns[i].equals(DocumentsContract.Document.COLUMN_DOCUMENT_ID))row[i]=name;else if(columns[i].equals(DocumentsContract.Document.COLUMN_DISPLAY_NAME))row[i]=name;else row[i]="image/jpeg";}c.addRow(row);}return c;}
  @Override public android.os.ParcelFileDescriptor openFile(Uri u,String mode)throws FileNotFoundException{if(denied)throw new SecurityException();if(!"r".equals(mode)||payload==null)throw new FileNotFoundException();return android.os.ParcelFileDescriptor.open(payload,android.os.ParcelFileDescriptor.MODE_READ_ONLY);}
  public String getType(Uri u){return "application/json";}public Uri insert(Uri u,ContentValues v){throw new UnsupportedOperationException();}public int delete(Uri u,String s,String[] a){throw new UnsupportedOperationException();}public int update(Uri u,ContentValues v,String s,String[] a){throw new UnsupportedOperationException();}
 }
 Provider provider;DocumentTreeSource source;
 @Before public void setUp()throws Exception{provider=new Provider();android.content.pm.ProviderInfo info=new android.content.pm.ProviderInfo();info.authority=AUTH;info.exported=true;provider.attachInfo(RuntimeEnvironment.getApplication(),info);ShadowContentResolver.registerProviderInternal(AUTH,provider);source=new DocumentTreeSource(RuntimeEnvironment.getApplication().getContentResolver(),DocumentsContract.buildTreeDocumentUri(AUTH,"selected"));}
 @Test public void namesFromExplicitTree()throws Exception{assertEquals(new HashSet<>(Arrays.asList("manifest.json","photo-1.jpg")),source.names());}
 @Test public void duplicateDisplayNamesRejected()throws Exception{provider.names=Arrays.asList("photo-1.jpg","photo-1.jpg");try{source.names();fail();}catch(IOException e){assertEquals("BAD_MANIFEST",e.getMessage());}}
 @Test public void permissionLossFailsClosed()throws Exception{provider.denied=true;try{source.names();fail();}catch(IOException e){assertEquals("NO_PERMISSION",e.getMessage());}}
 @Test public void arbitraryUriRejected()throws Exception{try{new DocumentTreeSource(RuntimeEnvironment.getApplication().getContentResolver(),Uri.parse("file:///sdcard/IVANDRA"));fail();}catch(IOException e){assertEquals("NO_PERMISSION",e.getMessage());}}
 @Test public void arbitraryNameNeverQueries()throws Exception{try{source.open("../photo-1.jpg");fail();}catch(IOException e){assertEquals("FIXED_NAME_ONLY",e.getMessage());}}

 @Test public void actualContentResolverOpenReadsProviderBytes()throws Exception{provider.payload=File.createTempFile("ivandra-provider-",".bin");try(FileOutputStream out=new FileOutputStream(provider.payload)){out.write(new byte[]{10,20,30});}try(InputStream in=source.open("photo-1.jpg")){assertEquals(10,in.read());assertEquals(20,in.read());assertEquals(30,in.read());assertEquals(-1,in.read());}}
 @Test public void openStreamPermissionLossFailsClosed()throws Exception{provider.denied=true;try{source.open("photo-1.jpg");fail();}catch(IOException e){assertEquals("NO_PERMISSION",e.getMessage());}}
}
